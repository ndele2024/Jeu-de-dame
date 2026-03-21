export type GameMode = 'AGENT_VS_AGENT' | 'HUMAN_VS_AGENT';
export type MatchStatus = 'PENDING' | 'RUNNING' | 'WAITING_FOR_PLAYER' | 'FINISHED' | 'FAILED';
export type MatchResult = 'WHITE_WIN' | 'BLACK_WIN' | 'DRAW' | 'IN_PROGRESS';
export type Player = 'WHITE' | 'BLACK';

export interface AgentDescriptor {
  id: string;
  name: string;
  description: string;
}

export interface MatchRequest {
  mode: GameMode;
  whiteAgent?: string | null;
  blackAgent?: string | null;
  turnTimeSeconds: number;
  maxTurns: number;
  humanPlayer?: Player | null;
}

export interface PlayerMoveRequest {
  moveId: string;
}

export interface MatchSummary {
  id: string;
  mode: GameMode;
  status: MatchStatus;
  result: MatchResult;
  progress: number;
  currentTurn: number;
  totalTurns: number;
  currentPlayer: Player;
  humanPlayer: Player | null;
  winner: string | null;
  durationMs: number;
  stats: Record<string, unknown>;
  board: (string | null)[][] | null;
  timeline: TimelineEntry[];
  availableMoves: MoveDto[];
  error: string | null;
}

export interface TimelineEntry {
  turn: number;
  player: Player;
  agentName: string;
  move: MoveDto;
  decisionTimeMs: number;
  board: (string | null)[][];
  stats: Record<string, unknown>;
}

export interface MoveDto {
  moveId: string | null;
  start: Position;
  path: Position[];
  captures: Position[];
  is_capture: boolean;
}

export interface Position {
  row: number;
  col: number;
}
