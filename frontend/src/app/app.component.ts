import { CommonModule } from '@angular/common';
import { Component, DestroyRef, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, interval, startWith, switchMap, takeUntil } from 'rxjs';
import { GameApiService } from './game-api.service';
import { AgentDescriptor, GameMode, MatchSummary, MoveDto, Player, TimelineEntry } from './models';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent {
  private readonly api = inject(GameApiService);
  private readonly fb = inject(FormBuilder);
  private readonly destroyRef = inject(DestroyRef);
  private readonly pollStop$ = new Subject<void>();

  readonly form = this.fb.nonNullable.group({
    mode: ['AGENT_VS_AGENT' as GameMode, Validators.required],
    whiteAgent: [''],
    blackAgent: [''],
    humanPlayer: ['WHITE' as Player, Validators.required],
    turnTimeSeconds: [2, [Validators.required, Validators.min(1), Validators.max(5)]],
    maxTurns: [120, [Validators.required, Validators.min(20), Validators.max(400)]],
  });

  readonly modeCards: { mode: GameMode; title: string; description: string }[] = [
    {
      mode: 'AGENT_VS_AGENT',
      title: 'Agent vs agent',
      description: 'Deux IA s affrontent automatiquement, avec relecture complete de la partie.',
    },
    {
      mode: 'HUMAN_VS_AGENT',
      title: 'Utilisateur vs agent',
      description: 'Vous jouez coup par coup contre l agent de votre choix sur le plateau.',
    },
  ];

  agents: AgentDescriptor[] = [];
  selectedMode: GameMode | null = null;
  match: MatchSummary | null = null;
  loadingAgents = true;
  generating = false;
  submittingMove = false;
  playing = false;
  playbackSpeed = 1;
  currentIndex = 0;
  progressLabel = 'Choisissez un mode de jeu';
  selectedStartKey: string | null = null;
  private playbackHandle: ReturnType<typeof setInterval> | null = null;
  private pollingMatchId: string | null = null;

  constructor() {
    this.api
      .listAgents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (agents) => {
          this.agents = agents;
          if (agents.length >= 2) {
            this.form.patchValue({ whiteAgent: agents[0].id, blackAgent: agents[1].id });
          }
          this.loadingAgents = false;
        },
        error: () => {
          this.loadingAgents = false;
          this.progressLabel = 'Impossible de charger les agents';
        },
      });
  }

  selectMode(mode: GameMode): void {
    this.selectedMode = mode;
    this.form.patchValue({ mode });

    if (mode === 'AGENT_VS_AGENT') {
      this.form.patchValue({
        whiteAgent: this.agents[0]?.id ?? '',
        blackAgent: this.agents[1]?.id ?? this.agents[0]?.id ?? '',
      });
      this.progressLabel = 'Configurez le duel entre agents';
      return;
    }

    this.form.patchValue({
      humanPlayer: 'WHITE',
      whiteAgent: '',
      blackAgent: this.agents[0]?.id ?? '',
    });
    this.progressLabel = 'Configurez votre partie contre l agent';
  }

  backToModeSelection(): void {
    this.stopPolling();
    this.stopPlayback();
    this.selectedMode = null;
    this.match = null;
    this.currentIndex = 0;
    this.selectedStartKey = null;
    this.progressLabel = 'Choisissez un mode de jeu';
  }

  startMatch(): void {
    if (!this.selectedMode) {
      this.form.markAllAsTouched();
      return;
    }

    const payload = this.buildPayload();
    if (!payload) {
      this.progressLabel = 'Configuration incomplete pour ce mode de jeu';
      return;
    }

    this.stopPolling();
    this.stopPlayback();
    this.selectedStartKey = null;
    this.currentIndex = 0;
    this.match = null;
    this.generating = true;
    this.progressLabel = this.selectedMode === 'AGENT_VS_AGENT' ? 'Initialisation de la simulation' : 'Preparation de la partie interactive';

    this.api
      .createMatch(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (match) => this.handleMatchUpdate(match),
        error: () => {
          this.generating = false;
          this.progressLabel = 'Echec au lancement de la partie';
        },
      });
  }

  trackMatch(matchId: string): void {
    this.pollingMatchId = matchId;
    interval(800)
      .pipe(
        startWith(0),
        takeUntil(this.pollStop$),
        takeUntilDestroyed(this.destroyRef),
        switchMap(() => this.api.getMatch(matchId))
      )
      .subscribe({
        next: (match) => this.handleMatchUpdate(match),
      });
  }

  play(): void {
    if (!this.showReplayControls || !this.match || this.match.timeline.length === 0 || this.playing) {
      return;
    }
    this.playing = true;
    this.playbackHandle = setInterval(() => {
      if (!this.match) {
        return;
      }
      if (this.currentIndex >= this.match.timeline.length - 1) {
        this.pause();
        return;
      }
      this.currentIndex += 1;
    }, Math.max(150, 900 / this.playbackSpeed));
  }

  pause(): void {
    this.playing = false;
    this.stopPlayback();
  }

  next(): void {
    if (this.showReplayControls && this.match && this.currentIndex < this.match.timeline.length - 1) {
      this.currentIndex += 1;
    }
  }

  previous(): void {
    if (this.showReplayControls && this.currentIndex > 0) {
      this.currentIndex -= 1;
    }
  }

  replay(): void {
    this.currentIndex = 0;
    this.play();
  }

  stop(): void {
    this.pause();
    this.currentIndex = 0;
  }

  updateSpeed(speed: number): void {
    this.playbackSpeed = speed;
    if (this.playing) {
      this.pause();
      this.play();
    }
  }

  onHumanPlayerChange(player: Player): void {
    this.form.patchValue({ humanPlayer: player });
    if (player === 'WHITE') {
      this.form.patchValue({ whiteAgent: '', blackAgent: this.agents[0]?.id ?? '' });
    } else {
      this.form.patchValue({ whiteAgent: this.agents[0]?.id ?? '', blackAgent: '' });
    }
  }

  onSquareClick(row: number, col: number): void {
    if (!this.isHumanTurn) {
      return;
    }

    const key = this.squareKey(row, col);
    const moveFromSquare = this.filteredMoves.find((move) => this.squareKey(move.endRow, move.endCol) === key);
    if (moveFromSquare && moveFromSquare.moveId) {
      this.submitHumanMove(moveFromSquare.moveId);
      return;
    }

    const hasStartingMove = this.availableMoves.some((move) => this.squareKey(move.start.row, move.start.col) === key);
    this.selectedStartKey = hasStartingMove ? key : null;
  }

  submitHumanMove(moveId: string): void {
    if (!this.match) {
      return;
    }
    this.submittingMove = true;
    this.progressLabel = 'Validation de votre coup';
    this.api
      .submitPlayerMove(this.match.id, { moveId })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (match) => {
          this.submittingMove = false;
          this.selectedStartKey = null;
          this.handleMatchUpdate(match);
        },
        error: () => {
          this.submittingMove = false;
          this.progressLabel = 'Le coup n a pas pu etre joue';
        },
      });
  }

  selectMove(move: MoveDto): void {
    if (move.moveId) {
      this.submitHumanMove(move.moveId);
    }
  }

  clearSelection(): void {
    this.selectedStartKey = null;
  }

  asArray(value: unknown): { key: string; value: unknown }[] {
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
      return [];
    }
    return Object.entries(value).map(([key, current]) => ({ key, value: current }));
  }

  get displayedBoard(): (string | null)[][] {
    if (!this.match) {
      return Array.from({ length: 8 }, () => Array.from({ length: 8 }, () => null));
    }
    if (this.selectedMode === 'HUMAN_VS_AGENT') {
      return this.match.board ?? [];
    }
    if (this.match.timeline.length === 0) {
      return this.match.board ?? [];
    }
    return this.match.timeline[Math.min(this.currentIndex, this.match.timeline.length - 1)].board;
  }

  get currentTurn(): TimelineEntry | null {
    if (!this.match || this.match.timeline.length === 0) {
      return null;
    }
    if (this.selectedMode === 'HUMAN_VS_AGENT') {
      return this.match.timeline[this.match.timeline.length - 1];
    }
    return this.match.timeline[Math.min(this.currentIndex, this.match.timeline.length - 1)];
  }

  get showReplayControls(): boolean {
    return this.selectedMode === 'AGENT_VS_AGENT';
  }

  get isHumanTurn(): boolean {
    return !!this.match && this.match.status === 'WAITING_FOR_PLAYER' && this.match.currentPlayer === this.match.humanPlayer;
  }

  get availableMoves(): MoveDto[] {
    return this.match?.availableMoves ?? [];
  }

  get filteredMoves(): Array<MoveDto & { endRow: number; endCol: number }> {
    const moves = this.availableMoves.map((move) => ({
      ...move,
      endRow: move.path[move.path.length - 1]?.row ?? move.start.row,
      endCol: move.path[move.path.length - 1]?.col ?? move.start.col,
    }));

    if (!this.selectedStartKey) {
      return moves;
    }
    return moves.filter((move) => this.squareKey(move.start.row, move.start.col) === this.selectedStartKey);
  }

  get humanInstructions(): string {
    if (!this.match || this.selectedMode !== 'HUMAN_VS_AGENT') {
      return 'Le plateau devient interactif quand c est a votre tour.';
    }
    if (this.match.status === 'RUNNING') {
      return 'L agent reflechit et prepare son coup.';
    }
    if (this.match.status === 'WAITING_FOR_PLAYER') {
      return this.selectedStartKey
        ? 'Choisissez maintenant une destination ou un coup propose.'
        : 'Cliquez sur un de vos pions pour voir les coups disponibles.';
    }
    return 'La partie est terminee.';
  }

  isStartSquare(row: number, col: number): boolean {
    return this.availableMoves.some((move) => move.start.row === row && move.start.col === col);
  }

  isSelectedSquare(row: number, col: number): boolean {
    return this.selectedStartKey === this.squareKey(row, col);
  }

  isTargetSquare(row: number, col: number): boolean {
    return this.filteredMoves.some((move) => move.endRow === row && move.endCol === col);
  }

  private buildPayload() {
    const value = this.form.getRawValue();
    if (value.mode === 'AGENT_VS_AGENT') {
      return {
        mode: value.mode,
        whiteAgent: value.whiteAgent,
        blackAgent: value.blackAgent,
        turnTimeSeconds: value.turnTimeSeconds,
        maxTurns: value.maxTurns,
      };
    }

    if (value.humanPlayer === 'WHITE') {
      return {
        mode: value.mode,
        humanPlayer: value.humanPlayer,
        blackAgent: value.blackAgent,
        turnTimeSeconds: value.turnTimeSeconds,
        maxTurns: value.maxTurns,
      };
    }

    return {
      mode: value.mode,
      humanPlayer: value.humanPlayer,
      whiteAgent: value.whiteAgent,
      turnTimeSeconds: value.turnTimeSeconds,
      maxTurns: value.maxTurns,
    };
  }

  private handleMatchUpdate(match: MatchSummary): void {
    this.match = match;
    this.generating = false;

    if (this.selectedMode === 'AGENT_VS_AGENT') {
      this.progressLabel =
        match.status === 'FAILED'
          ? 'La simulation a echoue'
          : match.status === 'FINISHED'
            ? 'Partie terminee'
            : `Generation de la partie (${match.progress}%)`;
      if (match.status === 'RUNNING' || match.status === 'PENDING') {
        this.trackIfNeeded(match);
      } else {
        this.stopPolling();
      }
      return;
    }

    if (match.status === 'WAITING_FOR_PLAYER') {
      this.stopPolling();
      this.progressLabel = 'A vous de jouer';
    } else if (match.status === 'RUNNING' || match.status === 'PENDING') {
      this.progressLabel = 'L agent joue son tour';
      this.trackIfNeeded(match);
    } else if (match.status === 'FINISHED') {
      this.stopPolling();
      this.progressLabel = 'Partie terminee';
    } else {
      this.stopPolling();
      this.progressLabel = 'La partie a echoue';
    }
  }

  private trackIfNeeded(match: MatchSummary): void {
    if (this.pollingMatchId === match.id) {
      return;
    }
    this.stopPolling();
    this.trackMatch(match.id);
  }

  private squareKey(row: number, col: number): string {
    return `${row}-${col}`;
  }

  private stopPolling(): void {
    this.pollStop$.next();
    this.pollingMatchId = null;
  }

  private stopPlayback(): void {
    if (this.playbackHandle) {
      clearInterval(this.playbackHandle);
      this.playbackHandle = null;
    }
    this.playing = false;
  }
}
