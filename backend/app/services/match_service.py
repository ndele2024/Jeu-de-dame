from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field

from app.models.enums import GameMode, MatchResult, MatchStatus, Player
from app.models.game import GameState, Move, TurnRecord
from app.models.schemas import AgentDescriptor, MatchSummary, MoveDto, TimelineEntry
from app.services.agents import Agent, build_agent_registry
from app.services.engine import CheckersEngine


@dataclass
class MatchRuntime:
    id: str
    mode: GameMode
    turn_time_seconds: int
    max_turns: int
    white_agent: Agent | None = None
    black_agent: Agent | None = None
    human_player: Player | None = None
    state: GameState = field(default_factory=GameState.initial)
    status: MatchStatus = MatchStatus.PENDING
    result: MatchResult = MatchResult.IN_PROGRESS
    progress: int = 0
    timeline: list[TurnRecord] = field(default_factory=list)
    created_at: float = field(default_factory=time.perf_counter)
    started_at: float | None = None
    finished_at: float | None = None
    error: str | None = None


class MatchService:
    def __init__(self) -> None:
        self.engine = CheckersEngine()
        self.agents = build_agent_registry()
        self.matches: dict[str, MatchRuntime] = {}
        self.lock = threading.Lock()

    def list_agents(self) -> list[AgentDescriptor]:
        return [
            AgentDescriptor(id=agent.id, name=agent.name, description=agent.description)
            for agent in self.agents.values()
        ]

    def create_match(
        self,
        turn_time_seconds: int,
        max_turns: int,
        mode: GameMode,
        white_agent_id: str | None = None,
        black_agent_id: str | None = None,
        human_player: Player | None = None,
    ) -> str:
        white_agent = self.agents.get(white_agent_id) if white_agent_id else None
        black_agent = self.agents.get(black_agent_id) if black_agent_id else None
        match_id = str(uuid.uuid4())
        runtime = MatchRuntime(
            id=match_id,
            mode=mode,
            white_agent=white_agent,
            black_agent=black_agent,
            human_player=human_player,
            turn_time_seconds=turn_time_seconds,
            max_turns=max_turns,
        )
        runtime.started_at = time.perf_counter()

        with self.lock:
            self.matches[match_id] = runtime

        if mode == GameMode.AGENT_VS_AGENT:
            with self.lock:
                self.matches[match_id].status = MatchStatus.RUNNING
            worker = threading.Thread(target=self._run_agent_vs_agent_match, args=(match_id,), daemon=True)
            worker.start()
        else:
            self._resume_interactive_match(match_id)
        return match_id

    def get_match(self, match_id: str) -> MatchSummary:
        with self.lock:
            match = self.matches[match_id]
            timeline = [
                TimelineEntry(
                    turn=entry.number,
                    player=entry.player,
                    agentName=entry.agent_name,
                    move=self._to_move_dto(entry.move),
                    decisionTimeMs=entry.decision_time_ms,
                    board=entry.board,
                    stats=entry.stats,
                )
                for entry in match.timeline
            ]
            available_moves = [
                self._to_move_dto(move, move_id)
                for move_id, move in self._list_available_moves(match)
            ]
            return MatchSummary(
                id=match.id,
                mode=match.mode,
                status=match.status,
                result=match.result,
                progress=match.progress,
                currentTurn=match.state.move_count,
                totalTurns=match.max_turns,
                currentPlayer=match.state.current_player,
                humanPlayer=match.human_player,
                winner=self._winner_label(match),
                durationMs=self._duration_ms(match),
                stats=self._build_stats(match),
                board=match.state.serialize_board(),
                timeline=timeline,
                availableMoves=available_moves,
                error=match.error,
            )

    def submit_player_move(self, match_id: str, move_id: str) -> MatchSummary:
        with self.lock:
            match = self.matches[match_id]
            if match.mode != GameMode.HUMAN_VS_AGENT:
                raise ValueError('Interactive moves are only available in HUMAN_VS_AGENT mode')
            if match.status != MatchStatus.WAITING_FOR_PLAYER:
                raise ValueError('Match is not waiting for a player move')
            if match.human_player is None or match.state.current_player != match.human_player:
                raise ValueError('It is not the human player turn')

            available_moves = dict(self._list_available_moves(match))
            if move_id not in available_moves:
                raise ValueError('Unknown move')

            move = available_moves[move_id]
            started = time.perf_counter()
            applied = self.engine.apply_move(match.state, move)
            elapsed_ms = (time.perf_counter() - started) * 1000
            self._append_turn(match, match.human_player, 'Utilisateur', move, elapsed_ms, applied.state)

            if self._finalize_match_locked(match):
                return self._build_match_summary_locked(match)

            match.status = MatchStatus.RUNNING

        self._resume_interactive_match(match_id)
        return self.get_match(match_id)

    def _run_agent_vs_agent_match(self, match_id: str) -> None:
        try:
            while True:
                with self.lock:
                    match = self.matches[match_id]
                    if self._finalize_match_locked(match):
                        return
                    player = match.state.current_player
                    agent = self._agent_for_player(match, player)
                    state = match.state

                if agent is None:
                    raise ValueError('Missing agent for automatic match')

                legal_moves = self.engine.get_legal_moves(state, player)
                if not legal_moves:
                    with self.lock:
                        match = self.matches[match_id]
                        match.state.winner = MatchResult.BLACK_WIN if player == Player.WHITE else MatchResult.WHITE_WIN
                        if self._finalize_match_locked(match):
                            return
                    continue

                started = time.perf_counter()
                move = agent.choose_move(state.clone(), self.engine, player, match.turn_time_seconds)
                elapsed_ms = (time.perf_counter() - started) * 1000
                applied = self.engine.apply_move(state, move)

                with self.lock:
                    match = self.matches[match_id]
                    self._append_turn(match, player, agent.name, move, elapsed_ms, applied.state)
                    if self._finalize_match_locked(match):
                        return
        except Exception as exc:
            with self.lock:
                match = self.matches[match_id]
                match.status = MatchStatus.FAILED
                match.finished_at = time.perf_counter()
                match.error = str(exc)

    def _resume_interactive_match(self, match_id: str) -> None:
        try:
            while True:
                with self.lock:
                    match = self.matches[match_id]
                    if self._finalize_match_locked(match):
                        return
                    if match.human_player is not None and match.state.current_player == match.human_player:
                        match.status = MatchStatus.WAITING_FOR_PLAYER
                        return

                    player = match.state.current_player
                    agent = self._agent_for_player(match, player)
                    state = match.state
                    match.status = MatchStatus.RUNNING

                if agent is None:
                    raise ValueError('Missing agent for interactive match')

                legal_moves = self.engine.get_legal_moves(state, player)
                if not legal_moves:
                    with self.lock:
                        match = self.matches[match_id]
                        match.state.winner = MatchResult.BLACK_WIN if player == Player.WHITE else MatchResult.WHITE_WIN
                        if self._finalize_match_locked(match):
                            return
                    continue

                started = time.perf_counter()
                move = agent.choose_move(state.clone(), self.engine, player, match.turn_time_seconds)
                elapsed_ms = (time.perf_counter() - started) * 1000
                applied = self.engine.apply_move(state, move)

                with self.lock:
                    match = self.matches[match_id]
                    self._append_turn(match, player, agent.name, move, elapsed_ms, applied.state)
                    if self._finalize_match_locked(match):
                        return
        except Exception as exc:
            with self.lock:
                match = self.matches[match_id]
                match.status = MatchStatus.FAILED
                match.finished_at = time.perf_counter()
                match.error = str(exc)

    def _append_turn(
        self,
        match: MatchRuntime,
        player: Player,
        agent_name: str,
        move: Move,
        decision_time_ms: float,
        state: GameState,
    ) -> None:
        match.state = state
        match.result = state.winner
        match.progress = min(99, int((match.state.move_count / match.max_turns) * 100))
        record = TurnRecord(
            number=match.state.move_count,
            player=player,
            agent_name=agent_name,
            move=move,
            decision_time_ms=decision_time_ms,
            board=match.state.serialize_board(),
            stats={},
        )
        match.timeline.append(record)
        match.timeline[-1].stats = self._build_stats(match)

    def _build_match_summary_locked(self, match: MatchRuntime) -> MatchSummary:
        timeline = [
            TimelineEntry(
                turn=entry.number,
                player=entry.player,
                agentName=entry.agent_name,
                move=self._to_move_dto(entry.move),
                decisionTimeMs=entry.decision_time_ms,
                board=entry.board,
                stats=entry.stats,
            )
            for entry in match.timeline
        ]
        available_moves = [self._to_move_dto(move, move_id) for move_id, move in self._list_available_moves(match)]
        return MatchSummary(
            id=match.id,
            mode=match.mode,
            status=match.status,
            result=match.result,
            progress=match.progress,
            currentTurn=match.state.move_count,
            totalTurns=match.max_turns,
            currentPlayer=match.state.current_player,
            humanPlayer=match.human_player,
            winner=self._winner_label(match),
            durationMs=self._duration_ms(match),
            stats=self._build_stats(match),
            board=match.state.serialize_board(),
            timeline=timeline,
            availableMoves=available_moves,
            error=match.error,
        )

    def _finalize_match_locked(self, match: MatchRuntime) -> bool:
        if match.state.winner == MatchResult.IN_PROGRESS and match.state.move_count >= match.max_turns:
            match.state.winner = MatchResult.DRAW
            match.result = MatchResult.DRAW

        if match.state.winner == MatchResult.IN_PROGRESS:
            return False

        match.result = match.state.winner
        match.progress = 100
        match.status = MatchStatus.FINISHED
        if match.finished_at is None:
            match.finished_at = time.perf_counter()
        return True

    def _list_available_moves(self, match: MatchRuntime) -> list[tuple[str, Move]]:
        if (
            match.mode != GameMode.HUMAN_VS_AGENT
            or match.human_player is None
            or match.status != MatchStatus.WAITING_FOR_PLAYER
            or match.state.current_player != match.human_player
        ):
            return []
        return [(f'move-{index}', move) for index, move in enumerate(self.engine.get_legal_moves(match.state, match.human_player))]

    def _agent_for_player(self, match: MatchRuntime, player: Player) -> Agent | None:
        return match.white_agent if player == Player.WHITE else match.black_agent

    def _build_stats(self, match: MatchRuntime) -> dict:
        counts = match.state.piece_counts()
        white_times = [entry.decision_time_ms for entry in match.timeline if entry.player == Player.WHITE]
        black_times = [entry.decision_time_ms for entry in match.timeline if entry.player == Player.BLACK]
        captures = sum(len(entry.move.captures) for entry in match.timeline)
        return {
            'pieceCounts': counts,
            'captures': captures,
            'turnsPlayed': match.state.move_count,
            'turnTimeSeconds': match.turn_time_seconds,
            'mode': match.mode.value,
            'averageDecisionMs': {
                'white': round(sum(white_times) / len(white_times), 2) if white_times else 0,
                'black': round(sum(black_times) / len(black_times), 2) if black_times else 0,
            },
            'agents': {
                'white': match.white_agent.name if match.white_agent else 'Utilisateur',
                'black': match.black_agent.name if match.black_agent else 'Utilisateur',
            },
        }

    def _duration_ms(self, match: MatchRuntime) -> float:
        if match.started_at is None:
            return 0
        end_time = match.finished_at or time.perf_counter()
        return round((end_time - match.started_at) * 1000, 2)

    def _winner_label(self, match: MatchRuntime) -> str | None:
        if match.result == MatchResult.WHITE_WIN:
            if match.mode == GameMode.HUMAN_VS_AGENT and match.human_player == Player.WHITE:
                return 'Utilisateur'
            return 'Blanc'
        if match.result == MatchResult.BLACK_WIN:
            if match.mode == GameMode.HUMAN_VS_AGENT and match.human_player == Player.BLACK:
                return 'Utilisateur'
            return 'Noir'
        if match.result == MatchResult.DRAW:
            return 'Match nul'
        return None

    def _to_move_dto(self, move: Move, move_id: str | None = None) -> MoveDto:
        return MoveDto(
            moveId=move_id,
            start={'row': move.start.row, 'col': move.start.col},
            path=[{'row': step.row, 'col': step.col} for step in move.path],
            captures=[{'row': pos.row, 'col': pos.col} for pos in move.captures],
            is_capture=move.is_capture,
        )
