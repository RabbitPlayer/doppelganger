"""The small web server the website talks to.

Run it from the api/ folder:   .venv\\Scripts\\python -m uvicorn app.main:app --port 8000
Then open http://localhost:8000/docs to try it in the browser.
"""

import hmac
import os
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .importers import USERNAME_RE, PlayerNotFound, SiteError, load_games
from .lang import language, t
from .report import build_report
from .twin.judge import shared_judge
from .twin.maia import shared_maia
from .twin.service import MAX_MOVES, BadMove, NoEngine, TwinService
from .twin.signing import GameKey, GameSigner
from .twin.training import NotFromHere, TrainingService

judge = shared_judge()
signer = GameSigner.from_env()  # stamps every game played here (fair play: see twin/signing.py)
NOT_SIGNED = (  # (English, Russian)
    "This game wasn't played against your twin here, so it can't go on or be reviewed. Start a new game.",
    "Эта партия сыграна не здесь против твоего двойника, поэтому её нельзя продолжить или разобрать. Начни новую.",
)
NOT_REVIEWED = ("This position isn't from one of your reviewed games.", "Эта позиция не из твоих разобранных партий.")
NOT_YOUR_MISTAKE = (
    "This mistake can't be opened any more. Reload the page to get a fresh list.",
    "Эту ошибку больше нельзя открыть. Обнови страницу, чтобы получить свежий список.",
)
API_KEY = os.environ.get("API_KEY") or None  # the live server's lock (see check_key below); unset on your PC
LOCKED = "This server only answers the Doppelganger website."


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


@app.middleware("http")
async def check_key(request: Request, call_next):
    """The lock. With API_KEY set (the live server), every call except /health must carry it in the X-Api-Key
    header. Only the website's server knows it, so nobody can use the backend directly."""
    if API_KEY and request.url.path != "/health":
        given = request.headers.get("x-api-key", "")
        if not hmac.compare_digest(given.encode(), API_KEY.encode()):
            return JSONResponse({"detail": LOCKED}, status_code=401)
    return await call_next(request)


@app.middleware("http")
async def set_language(request: Request, call_next):
    """?lang=ru: everything this answer says is in Russian (default: English)."""
    with language(request.query_params.get("lang")):
        return await call_next(request)


# One import at a time, so we never hit Lichess or Chess.com with parallel requests.
_import_lock = threading.Lock()


def _load_games(platform: str, username: str):
    with _import_lock:
        return load_games(platform, username)


twin_service = TwinService(load_games=_load_games, maia=shared_maia(), judge=judge if judge.available else None)
training = TrainingService(load_games=_load_games, maia=shared_maia(), judge=twin_service.judge, signer=signer)


def _check_platform(platform: str) -> None:
    if platform not in ("lichess", "chesscom"):
        raise HTTPException(404, "Platform must be 'lichess' or 'chesscom'.")


def _check_username(username: str) -> None:
    """For answers that come from a saved file without importing games (the import checks the name itself)."""
    if not USERNAME_RE.match(username):
        raise HTTPException(404, t("Unknown player.", "Неизвестный игрок."))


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


@app.get("/report/{platform}/{username}/brilliant")
def report_brilliant(platform: str, username: str):
    """Brilliant moves (!!) in the player's newest games; looked for in the background, saved for a day."""
    _check_platform(platform)
    _check_username(username)
    return twin_service.brilliant(platform, username)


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
    _check_username(username)
    return twin_service.quality(platform, username)


class MoveRequest(BaseModel):
    speed: str
    level: str = "twin"
    moves: list[str] = Field(default_factory=list, description="The game so far, in UCI (e.g. e2e4)")
    token: str | None = Field(None, description="The token from the twin's last move (none at the start)")


def _game_for_move(platform: str, username: str, body: MoveRequest) -> GameKey:
    """The game this move belongs to. The moves before your last one must carry the server's token;
    at the start (no moves, or only your first) a token is optional: without a fitting one, a new game begins."""
    game = signer.check(body.token, platform, username, body.speed, body.moves[:-1])
    if game is not None and game.level == body.level:
        return game
    if len(body.moves) <= 1:
        return GameKey(signer.new_game_id(), platform, username, body.speed, body.level)
    raise HTTPException(403, t(*NOT_SIGNED))


@app.post("/twin/{platform}/{username}/move")
def twin_move(platform: str, username: str, body: MoveRequest):
    """The twin's next move, with a token for the game so far. The browser sends the whole game and the
    last token; nothing is stored here. Asking again in the same game gives the same move."""
    _check_platform(platform)
    game = _game_for_move(platform, username, body)
    try:
        choice = twin_service.move(
            platform, username, body.speed, body.level, body.moves, rng=signer.rng(game, body.moves)
        )
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {**asdict(choice), "token": signer.sign(game, [*body.moves, choice.uci])}


class ReviewRequest(BaseModel):
    speed: str
    you: Literal["white", "black"]  # the human's side
    moves: list[str] = Field(default_factory=list, description="The finished game, in UCI")
    from_ply: int = Field(0, ge=0, description="Review only your moves from this half-move on (after 'play on')")
    token: str | None = Field(None, description="The token from the twin's last move")


def _game_for_review(platform: str, username: str, body: ReviewRequest) -> GameKey:
    """The game must have been played here: the token fits the whole game, or the game before your last
    move (you gave mate, or resigned while your twin was thinking). A game of one move needs no token."""
    for moves in (body.moves, body.moves[:-1]):
        game = signer.check(body.token, platform, username, body.speed, moves)
        if game is not None:
            return game
    if len(body.moves) <= 1:
        return GameKey(signer.new_game_id(), platform, username, body.speed, "twin")
    raise HTTPException(403, t(*NOT_SIGNED))


@app.post("/twin/{platform}/{username}/review")
def twin_review(platform: str, username: str, body: ReviewRequest):
    """After the game: the 3 moments where Twin +200 would have played differently. Nothing is stored.
    Each moment carries tokens for "Play on from here" and "Try again"."""
    _check_platform(platform)
    game = _game_for_review(platform, username, body)
    try:
        review = twin_service.review(platform, username, body.speed, body.you, body.moves, body.from_ply)
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    data = asdict(review)
    for moment in data["moments"]:
        moment["play_on_token"] = signer.sign(game, body.moves[: moment["ply"]])
        moment["try_token"] = signer.sign_position(moment["fen"])
    return data


class RateRequest(BaseModel):
    speed: str
    moves: list[str] = Field(default_factory=list, description="The game so far, in UCI")
    plies: list[int] | None = Field(None, description="Which moves to rate (half-move index from 0); default all")
    token: str | None = Field(None, description="The token from the twin's last move")


@app.post("/twin/{platform}/{username}/rate")
def twin_rate(platform: str, username: str, body: RateRequest):
    """Live move ratings for a game played here: Brilliant / Great / Best / Good / Inaccuracy / Mistake / Blunder
    for each move asked for, yours and the twin's. Labels only, never a better move (fair play)."""
    _check_platform(platform)
    _game_for_review(platform, username, ReviewRequest(speed=body.speed, you="white", moves=body.moves,
                                                       token=body.token))
    try:
        ratings = twin_service.rate(platform, username, body.speed, body.moves, body.plies)
    except NoEngine:
        return {"status": "no_engine", "ratings": []}
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    if ratings is None:
        return {"status": "engine_failed", "ratings": []}
    return {"status": "ok",
            "ratings": [{"ply": ply, "label": r.label, "symbol": r.symbol} for ply, r in sorted(ratings.items())]}


class TryRequest(BaseModel):
    fen: str = Field(description="The moment's position (before your move)")
    move: str = Field(description="The move you're trying, in UCI")
    played: str = Field(description="The move you played in the game, in UCI")
    token: str | None = Field(None, description="The moment's try_token from the review")
    speed: str | None = Field(None, description="The game's time control (your rating in it sets the winning chances)")


@app.post("/twin/{platform}/{username}/review/try")
def twin_review_try(platform: str, username: str, body: TryRequest):
    """'Try again' on a review moment: is this move good, better than the game move, or still a mistake?"""
    _check_platform(platform)
    if not signer.check_position(body.token, body.fen):
        raise HTTPException(403, t(*NOT_REVIEWED))
    try:
        result = twin_service.try_move(platform, username, body.speed, body.fen, body.move, body.played)
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except NoEngine as exc:
        raise HTTPException(503, str(exc)) from exc
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return asdict(result)


@app.get("/train/{platform}/{username}")
def train_mistakes(platform: str, username: str):
    """Mistakes from the player's newest games, to train on. Looked for in the background: ask again while the status
    is "scanning" (the mistakes found so far are already in the answer)."""
    _check_platform(platform)
    _check_username(username)
    try:
        return training.mistakes(platform, username)
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc


class TrainMistake(BaseModel):
    """What the server needs to know again about a mistake it sent (the browser sends the rest too; it's ignored)."""

    speed: str
    my_rating: int
    opp_rating: int
    moves: list[str] = Field(max_length=MAX_MOVES, description="The game before the mistake, in UCI")
    uci: str = Field(description="The mistake")
    token: str


class TrainTry(BaseModel):
    mistake: TrainMistake
    move: str = Field(description="The better move you're trying, in UCI")


class TrainShow(BaseModel):
    mistake: TrainMistake


class TrainMove(BaseModel):
    mistake: TrainMistake
    moves: list[str] = Field(max_length=MAX_MOVES, description="The whole game with your new move, in UCI")
    token: str | None = Field(None, description="The token from the bot's last move")


def _train(platform: str, username: str, mistake: TrainMistake, answer):
    """Checks the mistake is one the server found for this player, then answers."""
    _check_platform(platform)
    _check_username(username)
    try:
        return answer(training.known(platform, username, mistake.model_dump()))
    except NotFromHere as exc:
        raise HTTPException(403, t(*NOT_YOUR_MISTAKE)) from exc
    except BadMove as exc:
        raise HTTPException(400, str(exc)) from exc
    except NoEngine as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/train/{platform}/{username}/try")
def train_try(platform: str, username: str, body: TrainTry):
    """Step 1, find a better move. A good one also starts step 2: the bot's answer and a token come with it."""
    return _train(platform, username, body.mistake, lambda m: training.try_move(m, body.move))


@app.post("/train/{platform}/{username}/show")
def train_show(platform: str, username: str, body: TrainShow):
    """"Show me a move": the good move Twin +200 would most likely play."""
    return _train(platform, username, body.mistake, training.show)


@app.post("/train/{platform}/{username}/move")
def train_move(platform: str, username: str, body: TrainMove):
    """Step 2, prove it: your next move after the fix is graded, then the bot answers."""
    return _train(platform, username, body.mistake, lambda m: training.move(m, body.moves, body.token))
