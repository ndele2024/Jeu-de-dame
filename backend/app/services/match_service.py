from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field

from app.models.enums import MatchResult, MatchStatus, Player
from app.models.game import GameState, Move, TurnRecord
from app.models.schemas import AgentDescriptor, MatchSummary, MoveDto, TimelineEntry
from app.services.agents import Agent, build_agent_registry
from app.services.engine import CheckersEngine


@dataclass
class MatchRuntime:
    id: str
    white_agent: Agent
    black_agent: Agent
    turn_time_seconds: int
    max_turns: int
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

    def create_match(self, white_agent_id: str, black_agent_id: str, turn_time_seconds: int, max_turns: int) -> str:
        white_agent = self.agents[white_agent_id]
        black_agent = self.agents[black_agent_id]
        match_id = str(uuid.uuid4())
        runtime = MatchRuntime(
            id=match_id,
            white_agent=white_agent,
            black_agent=black_agent,
            turn_time_seconds=turn_time_seconds,
            max_turns=max_turns,
        )
        with self.lock:
            self.matches[match_id] = runtime

        worker = threading.Thread(target=self._run_match, args=(match_id,), daemon=True)
        worker.start()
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
            return MatchSummary(
                id=match.id,
                status=match.status,
                result=match.result,
                progress=match.progress,
                currentTurn=match.state.move_count,
                totalTurns=match.max_turns,
                winner=self._winner_label(match.result),
                durationMs=self._duration_ms(match),
                stats=self._build_stats(match),
                board=match.state.serialize_board(),
                timeline=timeline,
                error=match.error,
            )

    def _run_match(self, match_id: str) -> None:
        with self.lock:
            match = self.matches[match_id]
            match.status = MatchStatus.RUNNING
            match.started_at = time.perf_counter()

        try:
            while True:
                with self.lock:
                    match = self.matches[match_id]
                    state = match.state
                    if state.winner != MatchResult.IN_PROGRESS or state.move_count >= match.max_turns:
                        if state.winner == MatchResult.IN_PROGRESS and state.move_count >= match.max_turns:
                            match.result = MatchResult.DRAW
                            match.state.winner = MatchResult.DRAW
                        else:
                            match.result = match.state.winner
                        match.progress = 100
                        match.status = MatchStatus.FINISHED
                        match.finished_at = time.perf_counter()
                        return

                    player = state.current_player
                    agent = match.white_agent if player == Player.WHITE else match.black_agent

                legal_moves = self.engine.get_legal_moves(state, player)
                if not legal_moves:
                    with self.lock:
                        match = self.matches[match_id]
                        match.state.winner = MatchResult.BLACK_WIN if player == Player.WHITE else MatchResult.WHITE_WIN
                    continue

                started = time.perf_counter()
                move = agent.choose_move(state.clone(), self.engine, player, match.turn_time_seconds)
                elapsed_ms = (time.perf_counter() - started) * 1000
                applied = self.engine.apply_move(state, move)

                with self.lock:
                    match = self.matches[match_id]
                    match.state = applied.state
                    match.result = applied.state.winner
                    match.progress = min(99, int((match.state.move_count / match.max_turns) * 100))
                    match.timeline.append(
                        TurnRecord(
                            number=match.state.move_count,
                            player=player,
                            agent_name=agent.name,
                            move=move,
                            decision_time_ms=elapsed_ms,
                            board=applied.state.serialize_board(),
                            stats=self._build_stats(match),
                        )
                    )
        except Exception as exc:
            with self.lock:
                match = self.matches[match_id]
                match.status = MatchStatus.FAILED
                match.finished_at = time.perf_counter()
                match.error = str(exc)

    def _build_stats(self, match: MatchRuntime) -> dict:
        counts = match.state.piece_counts()
        white_times = [entry.decision_time_ms for entry in match.timeline if entry.player == Player.WHITE]
        black_times = [entry.decision_time_ms for entry in match.timeline if entry.player == Player.BLACK]
        captures = sum(len(entry.move.captures) for entry in match.timeline)
        return {
            "pieceCounts": counts,
            "captures": captures,
            "turnsPlayed": match.state.move_count,
            "turnTimeSeconds": match.turn_time_seconds,
            "averageDecisionMs": {
                "white": round(sum(white_times) / len(white_times), 2) if white_times else 0,
                "black": round(sum(black_times) / len(black_times), 2) if black_times else 0,
            },
            "agents": {
                "white": match.white_agent.name,
                "black": match.black_agent.name,
            },
        }

    def _duration_ms(self, match: MatchRuntime) -> float:
        if match.started_at is None:
            return 0
        end_time = match.finished_at or time.perf_counter()
        return round((end_time - match.started_at) * 1000, 2)

    def _winner_label(self, result: MatchResult) -> str | None:
        if result == MatchResult.WHITE_WIN:
            return "Blanc"
        if result == MatchResult.BLACK_WIN:
            return "Noir"
        if result == MatchResult.DRAW:
            return "Match nul"
        return None

    def _to_move_dto(self, move: Move) -> MoveDto:
        return MoveDto(
            start={"row": move.start.row, "col": move.start.col},
            path=[{"row": step.row, "col": step.col} for step in move.path],
            captures=[{"row": pos.row, "col": pos.col} for pos in move.captures],
            is_capture=move.is_capture,
        )