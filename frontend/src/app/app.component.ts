import { CommonModule } from '@angular/common';
import { Component, DestroyRef, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, interval, startWith, switchMap, takeUntil } from 'rxjs';
import { GameApiService } from './game-api.service';
import { AgentDescriptor, MatchSummary, TimelineEntry } from './models';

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
    whiteAgent: ['', Validators.required],
    blackAgent: ['', Validators.required],
    turnTimeSeconds: [2, [Validators.required, Validators.min(1), Validators.max(5)]],
    maxTurns: [120, [Validators.required, Validators.min(20), Validators.max(400)]],
  });

  agents: AgentDescriptor[] = [];
  match: MatchSummary | null = null;
  loadingAgents = true;
  generating = false;
  playing = false;
  playbackSpeed = 1;
  currentIndex = 0;
  progressLabel = 'En attente';
  private playbackHandle: ReturnType<typeof setInterval> | null = null;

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
          this.progressLabel = "Impossible de charger les agents";
        },
      });
  }

  startMatch(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.pollStop$.next();
    this.stopPlayback();
    this.currentIndex = 0;
    this.match = null;
    this.generating = true;
    this.progressLabel = 'Initialisation de la partie';

    this.api
      .createMatch(this.form.getRawValue())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (match) => {
          this.match = match;
          this.trackMatch(match.id);
        },
        error: () => {
          this.generating = false;
          this.progressLabel = 'Echec au lancement de la partie';
        },
      });
  }

  trackMatch(matchId: string): void {
    interval(800)
      .pipe(
        startWith(0),
        takeUntil(this.pollStop$),
        takeUntilDestroyed(this.destroyRef),
        switchMap(() => this.api.getMatch(matchId))
      )
      .subscribe({
        next: (match) => {
          this.match = match;
          this.progressLabel = `Generation de la partie (${match.progress}%)`;
          if (match.status === 'FINISHED' || match.status === 'FAILED') {
            this.generating = false;
            this.pollStop$.next();
            this.progressLabel =
              match.status === 'FAILED' ? 'La simulation a echoue' : 'Partie terminee';
            if (match.timeline.length > 0) {
              this.currentIndex = 0;
            }
          }
        },
      });
  }

  get displayedBoard(): (string | null)[][] {
    if (!this.match) {
      return Array.from({ length: 8 }, () => Array.from({ length: 8 }, () => null));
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
    return this.match.timeline[Math.min(this.currentIndex, this.match.timeline.length - 1)];
  }

  play(): void {
    if (!this.match || this.match.timeline.length === 0 || this.playing) {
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
    if (this.match && this.currentIndex < this.match.timeline.length - 1) {
      this.currentIndex += 1;
    }
  }

  previous(): void {
    if (this.currentIndex > 0) {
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

  asArray(value: unknown): { key: string; value: unknown }[] {
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
      return [];
    }
    return Object.entries(value).map(([key, current]) => ({ key, value: current }));
  }

  private stopPlayback(): void {
    if (this.playbackHandle) {
      clearInterval(this.playbackHandle);
      this.playbackHandle = null;
    }
  }
}