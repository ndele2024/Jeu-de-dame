from __future__ import annotations

import random
import time
from abc import ABC, abstractmethod

from app.models.enums import MatchResult, Player
from app.models.game import GameState, Move
from app.services.engine import CheckersEngine


class Agent(ABC):
    id: str
    name: str
    description: str

    @abstractmethod
    def choose_move(
        self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int
    ) -> Move:
        raise NotImplementedError


class RandomAgent(Agent):
    id = "naive"
    name = "Naif Aleatoire"
    description = "Choisit un coup legal au hasard sans evaluation."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        return random.choice(engine.get_legal_moves(state, player))


class AggressiveAgent(Agent):
    id = "aggressive"
    name = "Chasseur"
    description = "Favorise les prises longues et la pression materielle."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        moves = engine.get_legal_moves(state, player)
        scored = []
        for move in moves:
            applied = engine.apply_move(state, move)
            score = len(move.captures) * 10 + engine.evaluate_state(applied.state, player)
            scored.append((score, move))
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[0][1]


class DefensiveAgent(Agent):
    id = "defensive"
    name = "Gardien"
    description = "Reduit les contre-prises adverses et privilegie la stabilite."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        best_move = None
        best_score = float("-inf")
        for move in engine.get_legal_moves(state, player):
            applied = engine.apply_move(state, move)
            opponent_moves = engine.get_legal_moves(applied.state, player.opponent)
            danger = max((len(candidate.captures) for candidate in opponent_moves), default=0)
            score = engine.evaluate_state(applied.state, player) - danger * 6
            if score > best_score:
                best_score = score
                best_move = move
        return best_move


class PromotionAgent(Agent):
    id = "promotion"
    name = "Couronnement"
    description = "Cherche a transformer ses pions en dames des que possible."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        best_move = None
        best_score = float("-inf")
        for move in engine.get_legal_moves(state, player):
            applied = engine.apply_move(state, move)
            piece = applied.state.board[move.end.row][move.end.col]
            promotion_bonus = 12 if piece and piece.king and move.end.row in (0, 7) else 0
            advancement = -move.end.row if player == Player.WHITE else move.end.row
            score = promotion_bonus + advancement + engine.evaluate_state(applied.state, player)
            if score > best_score:
                best_score = score
                best_move = move
        return best_move


class MobilityAgent(Agent):
    id = "mobility"
    name = "Mobilite"
    description = "Maximise ses options futures et limite celles de l'adversaire."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        best_move = None
        best_score = float("-inf")
        for move in engine.get_legal_moves(state, player):
            applied = engine.apply_move(state, move)
            own_mobility = len(engine.get_legal_moves(applied.state, player))
            opp_mobility = len(engine.get_legal_moves(applied.state, player.opponent))
            score = own_mobility - opp_mobility + engine.evaluate_state(applied.state, player)
            if score > best_score:
                best_score = score
                best_move = move
        return best_move


class MinimaxAgent(Agent):
    id = "minimax"
    name = "MiniMax"
    description = "Recherche bornee en profondeur avec evaluation heuristique."

    def choose_move(self, state: GameState, engine: CheckersEngine, player: Player, time_limit_seconds: int) -> Move:
        deadline = time.perf_counter() + time_limit_seconds
        candidate_moves = engine.get_legal_moves(state, player)
        best_move = candidate_moves[0]
        best_score = float("-inf")
        depth = 3 if time_limit_seconds <= 2 else 4

        for move in candidate_moves:
            applied = engine.apply_move(state, move)
            score = self._search(
                applied.state,
                engine,
                root_player=player,
                depth=depth - 1,
                alpha=float("-inf"),
                beta=float("inf"),
                deadline=deadline,
            )
            if score > best_score:
                best_score = score
                best_move = move
            if time.perf_counter() >= deadline:
                break
        return best_move

    def _search(
        self,
        state: GameState,
        engine: CheckersEngine,
        root_player: Player,
        depth: int,
        alpha: float,
        beta: float,
        deadline: float,
    ) -> float:
        if depth == 0 or state.winner != MatchResult.IN_PROGRESS or time.perf_counter() >= deadline:
            return engine.evaluate_state(state, root_player)

        maximizing = state.current_player == root_player
        moves = engine.get_legal_moves(state, state.current_player)
        if not moves:
            return engine.evaluate_state(state, root_player)

        if maximizing:
            value = float("-inf")
            for move in moves:
                value = max(
                    value,
                    self._search(
                        engine.apply_move(state, move).state,
                        engine,
                        root_player,
                        depth - 1,
                        alpha,
                        beta,
                        deadline,
                    ),
                )
                alpha = max(alpha, value)
                if beta <= alpha or time.perf_counter() >= deadline:
                    break
            return value

        value = float("inf")
        for move in moves:
            value = min(
                value,
                self._search(
                    engine.apply_move(state, move).state,
                    engine,
                    root_player,
                    depth - 1,
                    alpha,
                    beta,
                    deadline,
                ),
            )
            beta = min(beta, value)
            if beta <= alpha or time.perf_counter() >= deadline:
                break
        return value


def build_agent_registry() -> dict[str, Agent]:
    agents: list[Agent] = [
        RandomAgent(),
        AggressiveAgent(),
        DefensiveAgent(),
        PromotionAgent(),
        MobilityAgent(),
        MinimaxAgent(),
    ]
    return {agent.id: agent for agent in agents}