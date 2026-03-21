from fastapi import APIRouter, HTTPException

from app.models.enums import GameMode, Player
from app.models.schemas import CreateMatchRequest, CreatePlayerMoveRequest, MatchSummary
from app.services.match_service import MatchService


router = APIRouter(tags=['games'])
service = MatchService()


@router.get('/agents')
def list_agents():
    return service.list_agents()


@router.post('/matches', response_model=MatchSummary)
def create_match(request: CreateMatchRequest):
    if request.mode == GameMode.AGENT_VS_AGENT:
        if not request.white_agent or not request.black_agent:
            raise HTTPException(status_code=400, detail='Both agents are required in AGENT_VS_AGENT mode')
        if request.white_agent not in service.agents or request.black_agent not in service.agents:
            raise HTTPException(status_code=400, detail='Unknown agent')
    else:
        if request.human_player is None:
            raise HTTPException(status_code=400, detail='humanPlayer is required in HUMAN_VS_AGENT mode')
        if request.human_player == Player.WHITE:
            if not request.black_agent or request.black_agent not in service.agents:
                raise HTTPException(status_code=400, detail='A valid black agent is required when the human plays white')
            if request.white_agent:
                raise HTTPException(status_code=400, detail='whiteAgent must be empty when the human plays white')
        else:
            if not request.white_agent or request.white_agent not in service.agents:
                raise HTTPException(status_code=400, detail='A valid white agent is required when the human plays black')
            if request.black_agent:
                raise HTTPException(status_code=400, detail='blackAgent must be empty when the human plays black')

    match_id = service.create_match(
        white_agent_id=request.white_agent,
        black_agent_id=request.black_agent,
        turn_time_seconds=request.turn_time_seconds,
        max_turns=request.max_turns,
        mode=request.mode,
        human_player=request.human_player,
    )
    return service.get_match(match_id)


@router.post('/matches/{match_id}/moves', response_model=MatchSummary)
def submit_player_move(match_id: str, request: CreatePlayerMoveRequest):
    try:
        return service.submit_player_move(match_id, request.move_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Match not found') from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get('/matches/{match_id}', response_model=MatchSummary)
def get_match(match_id: str):
    try:
        return service.get_match(match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Match not found') from exc
