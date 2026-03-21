from enum import Enum


class Player(str, Enum):
    WHITE = "WHITE"
    BLACK = "BLACK"

    @property
    def direction(self) -> int:
        return -1 if self == Player.WHITE else 1

    @property
    def opponent(self) -> "Player":
        return Player.BLACK if self == Player.WHITE else Player.WHITE


class MatchStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_FOR_PLAYER = "WAITING_FOR_PLAYER"
    FINISHED = "FINISHED"
    FAILED = "FAILED"


class MatchResult(str, Enum):
    WHITE_WIN = "WHITE_WIN"
    BLACK_WIN = "BLACK_WIN"
    DRAW = "DRAW"
    IN_PROGRESS = "IN_PROGRESS"


class GameMode(str, Enum):
    AGENT_VS_AGENT = "AGENT_VS_AGENT"
    HUMAN_VS_AGENT = "HUMAN_VS_AGENT"
