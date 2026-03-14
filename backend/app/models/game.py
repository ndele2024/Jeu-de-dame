from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.models.enums import MatchResult, Player


BOARD_SIZE = 8


@dataclass(frozen=True)
class Piece:
    player: Player
    king: bool = False


@dataclass(frozen=True)
class Position:
    row: int
    col: int

    def in_bounds(self) -> bool:
        return 0 <= self.row < BOARD_SIZE and 0 <= self.col < BOARD_SIZE


@dataclass(frozen=True)
class Move:
    start: Position
    path: tuple[Position, ...]
    captures: tuple[Position, ...] = ()

    @property
    def end(self) -> Position:
        return self.path[-1]

    @property
    def is_capture(self) -> bool:
        return len(self.captures) > 0


@dataclass
class TurnRecord:
    number: int
    player: Player
    agent_name: str
    move: Move
    decision_time_ms: float
    board: list[list[str | None]]
    stats: dict


@dataclass
class GameState:
    board: list[list[Piece | None]]
    current_player: Player = Player.WHITE
    move_count: int = 0
    no_capture_turns: int = 0
    winner: MatchResult = MatchResult.IN_PROGRESS

    def clone(self) -> "GameState":
        copied_board = [[cell for cell in row] for row in self.board]
        return GameState(
            board=copied_board,
            current_player=self.current_player,
            move_count=self.move_count,
            no_capture_turns=self.no_capture_turns,
            winner=self.winner,
        )

    @staticmethod
    def initial() -> "GameState":
        board: list[list[Piece | None]] = [[None for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
        for row in range(3):
            for col in range(BOARD_SIZE):
                if (row + col) % 2 == 1:
                    board[row][col] = Piece(player=Player.BLACK)
        for row in range(5, BOARD_SIZE):
            for col in range(BOARD_SIZE):
                if (row + col) % 2 == 1:
                    board[row][col] = Piece(player=Player.WHITE)
        return GameState(board=board)

    def serialize_board(self) -> list[list[str | None]]:
        return [
            [
                None
                if piece is None
                else f"{piece.player.value[0]}{'K' if piece.king else 'P'}"
                for piece in row
            ]
            for row in self.board
        ]

    def piece_counts(self) -> dict[str, int]:
        white_pawns = white_kings = black_pawns = black_kings = 0
        for row in self.board:
            for piece in row:
                if piece is None:
                    continue
                if piece.player == Player.WHITE:
                    if piece.king:
                        white_kings += 1
                    else:
                        white_pawns += 1
                else:
                    if piece.king:
                        black_kings += 1
                    else:
                        black_pawns += 1
        return {
            "whitePawns": white_pawns,
            "whiteKings": white_kings,
            "blackPawns": black_pawns,
            "blackKings": black_kings,
        }


def iter_move_diagonals(piece: Piece) -> Iterable[tuple[int, int]]:
    if piece.king:
        return ((-1, -1), (-1, 1), (1, -1), (1, 1))
    return ((piece.player.direction, -1), (piece.player.direction, 1))


def iter_capture_diagonals(piece: Piece) -> Iterable[tuple[int, int]]:
    return ((-1, -1), (-1, 1), (1, -1), (1, 1))
