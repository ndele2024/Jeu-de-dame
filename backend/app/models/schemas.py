from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.enums import MatchResult, MatchStatus, Player


class CreateMatchRequest(BaseModel):
    white_agent: str = Field(..., alias="whiteAgent")
    black_agent: str = Field(..., alias="blackAgent")
    turn_time_seconds: int = Field(..., alias="turnTimeSeconds", ge=1, le=5)
    max_turns: int = Field(default=200, alias="maxTurns", ge=20, le=400)

    model_config = {"populate_by_name": True}


class AgentDescriptor(BaseModel):
    id: str
    name: str
    description: str


class MoveDto(BaseModel):
    start: dict[str, int]
    path: list[dict[str, int]]
    captures: list[dict[str, int]]
    is_capture: bool


class TimelineEntry(BaseModel):
    turn: int
    player: Player
    agent_name: str = Field(..., alias="agentName")
    move: MoveDto
    decision_time_ms: float = Field(..., alias="decisionTimeMs")
    board: list[list[str | None]]
    stats: dict

    model_config = {"populate_by_name": True}


class MatchSummary(BaseModel):
    id: str
    status: MatchStatus
    result: MatchResult
    progress: int
    current_turn: int = Field(..., alias="currentTurn")
    total_turns: int = Field(..., alias="totalTurns")
    winner: str | None
    duration_ms: float = Field(..., alias="durationMs")
    stats: dict
    board: list[list[str | None]] | None = None
    timeline: list[TimelineEntry] = Field(default_factory=list)
    error: str | None = None

    model_config = {"populate_by_name": True}