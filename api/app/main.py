"""The small web server the website talks to.

Run it from the api/ folder:   .venv\\Scripts\\python -m uvicorn app.main:app --port 8000
Then open http://localhost:8000/docs to try it in the browser.
"""

import os
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .importers import PlayerNotFound, SiteError, load_games
from .report import build_report
from .twin.judge import shared_judge
from .twin.maia import shared_maia
from .twin.service import BadMove, NoEngine, TwinService

judge = shared_judge()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    judge.close()  # stop Stockfish when the server stops


app = FastAPI(title="Doppelganger API", lifespan=lifespan)

# Allow the website (running on another address) to call this server.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("WEB_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# One import at a time, so we never hit Lichess or Chess.com with parallel requests.
_import_lock = threading.Lock()


def _load_games(platform: str, username: str):
    with _import_lock:
        return load_games(platform, username)


twin_service = TwinService(load_games=_load_games, maia=shared_maia(), judge=judge if judge.available else None)


def _check_platform(platform: str) -> None:
    if platform not in ("lichess", "chesscom"):
        raise HTTPException(404, "Platform must be 'lichess' or 'chesscom'.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/report/{platform}/{username}")
def report(platform: str, username: str):
    _check_platform(platform)
    try:
        games = _load_games(platform, username)
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return build_report(platform, username, games)


@app.get("/twin/{platform}/{username}")
def twin_info(platform: str, username: str):
    """Set-up info for playing this player's twin: time controls, ratings and levels."""
    _check_platform(platform)
    try:
        return twin_service.info(platform, username)
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/twin/{platform}/{username}/quality")
def twin_quality(platform: str, username: str):
    """Move-match %: how often the twin picks the move this player actually played."""
    _check_platform(platform)
    return twin_service.quality(platform, username)


class MoveRequest(BaseModel):
    speed: str
    level: str = "twin"
    moves: list[str] = Field(default_factory=list, description="The game so far, in UCI (e.g. e2e4)")


@app.post("/twin/{platform}/{username}/move")
def twin_move(platform: str, username: str, body: MoveRequest):
    """The twin's next move. The browser sends the whole game so far; nothing is stored here."""
    _check_platform(platform)
    try:
        choice = twin_service.move(platform, username, body.speed, body.level, body.moves)
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return asdict(choice)


class ReviewRequest(BaseModel):
    speed: str
    you: Literal["white", "black"]  # the human's side
    moves: list[str] = Field(default_factory=list, description="The finished game, in UCI")
    from_ply: int = Field(0, ge=0, description="Review only your moves from this half-move on (after 'play on')")


@app.post("/twin/{platform}/{username}/review")
def twin_review(platform: str, username: str, body: ReviewRequest):
    """After the game: the 3 moments where Twin +200 would have played differently. Nothing is stored."""
    _check_platform(platform)
    try:
        review = twin_service.review(platform, username, body.speed, body.you, body.moves, body.from_ply)
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return asdict(review)


class TryRequest(BaseModel):
    fen: str = Field(description="The moment's position (before your move)")
    move: str = Field(description="The move you're trying, in UCI")
    played: str = Field(description="The move you played in the game, in UCI")


@app.post("/twin/{platform}/{username}/review/try")
def twin_review_try(platform: str, username: str, body: TryRequest):
    """'Try again' on a review moment: is this move good, better than the game move, or still a mistake?"""
    _check_platform(platform)
    try:
        result = twin_service.try_move(body.fen, body.move, body.played)
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except NoEngine as exc:
        raise HTTPException(503, str(exc)) from exc
    return asdict(result)
