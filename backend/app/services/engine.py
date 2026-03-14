from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.models.enums import MatchResult, Player
from app.models.game import (
    BOARD_SIZE,
    GameState,
    Move,
    Piece,
    Position,
    iter_capture_diagonals,
    iter_move_diagonals,
)


@dataclass
class AppliedMove:
    state: GameState
    promoted: bool
    captured_count: int


class CheckersEngine:
    def get_legal_moves(self, state: GameState, player: Player | None = None) -> list[Move]:
        current = player or state.current_player
        all_capture_moves: list[Move] = []
        simple_moves: list[Move] = []

        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                piece = state.board[row][col]
                if piece is None or piece.player != current:
                    continue
                origin = Position(row, col)
                capture_moves = self._capture_sequences(state, origin, piece)
                if capture_moves:
                    all_capture_moves.extend(capture_moves)
                else:
                    simple_moves.extend(self._simple_moves(state, origin, piece))

        return all_capture_moves if all_capture_moves else simple_moves

    def apply_move(self, state: GameState, move: Move) -> AppliedMove:
        next_state = state.clone()
        piece = next_state.board[move.start.row][move.start.col]
        if piece is None:
            raise ValueError("No piece at start position")

        next_state.board[move.start.row][move.start.col] = None
        for captured in move.captures:
            next_state.board[captured.row][captured.col] = None

        promoted = False
        if not piece.king:
            if piece.player == Player.WHITE and move.end.row == 0:
                piece = Piece(player=piece.player, king=True)
                promoted = True
            elif piece.player == Player.BLACK and move.end.row == BOARD_SIZE - 1:
                piece = Piece(player=piece.player, king=True)
                promoted = True

        next_state.board[move.end.row][move.end.col] = piece
        next_state.current_player = state.current_player.opponent
        next_state.move_count += 1
        next_state.no_capture_turns = 0 if move.is_capture else state.no_capture_turns + 1
        next_state.winner = self._resolve_result(next_state)
        return AppliedMove(state=next_state, promoted=promoted, captured_count=len(move.captures))

    def evaluate_state(self, state: GameState, player: Player) -> float:
        counts = state.piece_counts()
        material = (
            counts["whitePawns"]
            + counts["whiteKings"] * 1.75
            - counts["blackPawns"]
            - counts["blackKings"] * 1.75
        )
        mobility = len(self.get_legal_moves(state, player)) - len(self.get_legal_moves(state, player.opponent))
        score = material + 0.08 * mobility
        return score if player == Player.WHITE else -score

    def _simple_moves(self, state: GameState, start: Position, piece: Piece) -> Iterable[Move]:
        for dr, dc in iter_move_diagonals(piece):
            destination = Position(start.row + dr, start.col + dc)
            if destination.in_bounds() and state.board[destination.row][destination.col] is None:
                yield Move(start=start, path=(destination,))

    def _capture_sequences(self, state: GameState, start: Position, piece: Piece) -> list[Move]:
        results: list[Move] = []
        self._dfs_captures(
            board=state.board,
            origin=start,
            current=start,
            piece=piece,
            path=[],
            captures=[],
            results=results,
        )
        return results

    def _dfs_captures(
        self,
        board: list[list[Piece | None]],
        origin: Position,
        current: Position,
        piece: Piece,
        path: list[Position],
        captures: list[Position],
        results: list[Move],
    ) -> None:
        found_capture = False
        for dr, dc in iter_capture_diagonals(piece):
            middle = Position(current.row + dr, current.col + dc)
            landing = Position(current.row + 2 * dr, current.col + 2 * dc)
            if not middle.in_bounds() or not landing.in_bounds():
                continue
            middle_piece = board[middle.row][middle.col]
            if (
                middle_piece is None
                or middle_piece.player == piece.player
                or board[landing.row][landing.col] is not None
            ):
                continue

            found_capture = True
            next_board = [[cell for cell in row] for row in board]
            next_board[current.row][current.col] = None
            next_board[middle.row][middle.col] = None
            next_piece = piece
            if not piece.king:
                if piece.player == Player.WHITE and landing.row == 0:
                    next_piece = Piece(player=piece.player, king=True)
                elif piece.player == Player.BLACK and landing.row == BOARD_SIZE - 1:
                    next_piece = Piece(player=piece.player, king=True)
            next_board[landing.row][landing.col] = next_piece
            self._dfs_captures(
                board=next_board,
                origin=origin,
                current=landing,
                piece=next_piece,
                path=[*path, landing],
                captures=[*captures, middle],
                results=results,
            )

        if not found_capture and captures:
            results.append(Move(start=origin, path=tuple(path), captures=tuple(captures)))

    def _resolve_result(self, state: GameState) -> MatchResult:
        counts = state.piece_counts()
        if counts["whitePawns"] + counts["whiteKings"] == 0:
            return MatchResult.BLACK_WIN
        if counts["blackPawns"] + counts["blackKings"] == 0:
            return MatchResult.WHITE_WIN
        if state.no_capture_turns >= 40:
            return MatchResult.DRAW
        next_moves = self.get_legal_moves(state, state.current_player)
        if next_moves:
            return MatchResult.IN_PROGRESS
        return MatchResult.WHITE_WIN if state.current_player == Player.BLACK else MatchResult.BLACK_WIN
