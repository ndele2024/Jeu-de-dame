from fastapi import APIRouter, HTTPException

from app.models.schemas import CreateMatchRequest, MatchSummary
from app.services.match_service import MatchService


router = APIRouter(tags=["games"])
service = MatchService()


@router.get("/agents")
def list_agents():
    return service.list_agents()


@router.post("/matches", response_model=MatchSummary)
def create_match(request: CreateMatchRequest):
    if request.white_agent not in service.agents or request.black_agent not in service.agents:
        raise HTTPException(status_code=400, detail="Unknown agent")
    match_id = service.create_match(
        white_agent_id=request.white_agent,
        black_agent_id=request.black_agent,
        turn_time_seconds=request.turn_time_seconds,
        max_turns=request.max_turns,
    )
    return service.get_match(match_id)


@router.get("/matches/{match_id}", response_model=MatchSummary)
def get_match(match_id: str):
    try:
        return service.get_match(match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Match not found") from exc