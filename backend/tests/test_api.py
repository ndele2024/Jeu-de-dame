from fastapi.testclient import TestClient

from app.main import app
from app.models.enums import MatchResult, MatchStatus, Player
from app.models.schemas import AgentDescriptor, MatchSummary, MoveDto, TimelineEntry
from app.controllers import game_controller


client = TestClient(app)


def sample_match(match_id: str = 'match-123') -> MatchSummary:
    return MatchSummary(
        id=match_id,
        status=MatchStatus.FINISHED,
        result=MatchResult.WHITE_WIN,
        progress=100,
        currentTurn=12,
        totalTurns=120,
        winner='Blanc',
        durationMs=532.4,
        stats={
            'captures': 4,
            'turnsPlayed': 12,
            'agents': {'white': 'MiniMax', 'black': 'Naif Aleatoire'},
        },
        board=[[None for _ in range(8)] for _ in range(8)],
        timeline=[
            TimelineEntry(
                turn=1,
                player=Player.WHITE,
                agentName='MiniMax',
                move=MoveDto(
                    start={'row': 5, 'col': 0},
                    path=[{'row': 4, 'col': 1}],
                    captures=[],
                    is_capture=False,
                ),
                decisionTimeMs=12.7,
                board=[[None for _ in range(8)] for _ in range(8)],
                stats={'captures': 0},
            )
        ],
        error=None,
    )


def test_list_agents_returns_available_agents(monkeypatch) -> None:
    monkeypatch.setattr(
        game_controller.service,
        'list_agents',
        lambda: [
            AgentDescriptor(id='naive', name='Naif Aleatoire', description='Choisit un coup au hasard'),
            AgentDescriptor(id='minimax', name='MiniMax', description='Recherche heuristique'),
        ],
    )

    response = client.get('/api/agents')

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    assert payload[0]['id'] == 'naive'
    assert payload[1]['id'] == 'minimax'


def test_create_match_returns_created_summary(monkeypatch) -> None:
    monkeypatch.setattr(game_controller.service, 'agents', {'naive': object(), 'minimax': object()})
    monkeypatch.setattr(game_controller.service, 'create_match', lambda **_: 'match-123')
    monkeypatch.setattr(game_controller.service, 'get_match', lambda match_id: sample_match(match_id))

    response = client.post(
        '/api/matches',
        json={
            'whiteAgent': 'minimax',
            'blackAgent': 'naive',
            'turnTimeSeconds': 2,
            'maxTurns': 120,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload['id'] == 'match-123'
    assert payload['status'] == 'FINISHED'
    assert payload['winner'] == 'Blanc'
    assert payload['currentTurn'] == 12


def test_create_match_rejects_unknown_agent(monkeypatch) -> None:
    monkeypatch.setattr(game_controller.service, 'agents', {'naive': object()})

    response = client.post(
        '/api/matches',
        json={
            'whiteAgent': 'minimax',
            'blackAgent': 'naive',
            'turnTimeSeconds': 2,
            'maxTurns': 120,
        },
    )

    assert response.status_code == 400
    assert response.json()['detail'] == 'Unknown agent'


def test_get_match_returns_404_when_match_does_not_exist(monkeypatch) -> None:
    def missing_match(_: str):
        raise KeyError('missing')

    monkeypatch.setattr(game_controller.service, 'get_match', missing_match)

    response = client.get('/api/matches/unknown-id')

    assert response.status_code == 404
    assert response.json()['detail'] == 'Match not found'


def test_get_match_returns_summary(monkeypatch) -> None:
    monkeypatch.setattr(game_controller.service, 'get_match', lambda match_id: sample_match(match_id))

    response = client.get('/api/matches/match-999')

    assert response.status_code == 200
    payload = response.json()
    assert payload['id'] == 'match-999'
    assert payload['result'] == 'WHITE_WIN'
    assert payload['timeline'][0]['agentName'] == 'MiniMax'
