from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.controllers.game_controller import router as game_router


app = FastAPI(
    title="Jeu de Dames IA",
    version="1.0.0",
    description="API REST pour simuler et rejouer des parties de dames entre agents IA ; ou pour jouer de façon interactive contre un agent IA.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(game_router, prefix="/api")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}