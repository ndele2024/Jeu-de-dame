import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AgentDescriptor, MatchRequest, MatchSummary, PlayerMoveRequest } from './models';

@Injectable({ providedIn: 'root' })
export class GameApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'http://localhost:8000/api';

  listAgents(): Observable<AgentDescriptor[]> {
    return this.http.get<AgentDescriptor[]>(`${this.baseUrl}/agents`);
  }

  createMatch(payload: MatchRequest): Observable<MatchSummary> {
    return this.http.post<MatchSummary>(`${this.baseUrl}/matches`, payload);
  }

  getMatch(matchId: string): Observable<MatchSummary> {
    return this.http.get<MatchSummary>(`${this.baseUrl}/matches/${matchId}`);
  }

  submitPlayerMove(matchId: string, payload: PlayerMoveRequest): Observable<MatchSummary> {
    return this.http.post<MatchSummary>(`${this.baseUrl}/matches/${matchId}/moves`, payload);
  }
}
