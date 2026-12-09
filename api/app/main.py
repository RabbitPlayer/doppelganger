"""The small web server the website talks to.

Run it from the api/ folder:   .venv\\Scripts\\python -m uvicorn app.main:app --reload
Then open http://localhost:8000/docs to try it in the browser.
"""

import os
import threading

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .importers import PlayerNotFound, SiteError, load_games
from .report import build_report

app = FastAPI(title="Doppelganger API")

# Allow the website (running on another address) to call this server.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("WEB_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["GET"],
    allow_headers=["*"],
)

# One import at a time, so we never hit Lichess or Chess.com with parallel requests.
_import_lock = threading.Lock()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/report/{platform}/{username}")
def report(platform: str, username: str):
    if platform not in ("lichess", "chesscom"):
        raise HTTPException(404, "Platform must be 'lichess' or 'chesscom'.")
    try:
        with _import_lock:
            games = load_games(platform, username)
    except PlayerNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except SiteError as exc:
        raise HTTPException(502, str(exc)) from exc
    return build_report(platform, username, games)
