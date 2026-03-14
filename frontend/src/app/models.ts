export interface AgentDescriptor {
  id: string;
  name: string;
  description: string;
}

export interface MatchRequest {
  whiteAgent: string;
  blackAgent: string;
  turnTimeSeconds: number;
  maxTurns: number;
}

export interface MatchSummary {
  id: string;
  status: 'PENDING' | 'RUNNING' | 'FINISHED' | 'FAILED';
  result: 'WHITE_WIN' | 'BLACK_WIN' | 'DRAW' | 'IN_PROGRESS';
  progress: number;
  currentTurn: number;
  totalTurns: number;
  winner: string | null;
  durationMs: number;
  stats: Record<string, unknown>;
  board: (string | null)[][] | null;
  timeline: TimelineEntry[];
  error: string | null;
}

export interface TimelineEntry {
  turn: number;
  player: 'WHITE' | 'BLACK';
  agentName: string;
  move: MoveDto;
  decisionTimeMs: number;
  board: (string | null)[][];
  stats: Record<string, unknown>;
}

export interface MoveDto {
  start: Position;
  path: Position[];
  captures: Position[];
  is_capture: boolean;
}

export interface Position {
  row: number;
  col: number;
}