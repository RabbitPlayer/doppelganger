"""Plays full games against a twin through the running API, with random moves for the human side.
Checks that every twin move is legal and labelled, and that games run to the end.

Usage (from api/, with the backend running):  .venv\\Scripts\\python scripts/play_check.py chesscom Gamersweez
Add --live to play against the live server (settings from live.env, see live.py).
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from collections import Counter

import chess
import httpx

import live

API = "http://127.0.0.1:8000"


def play(client: httpx.Client, platform: str, username: str, speed: str, level: str, bot_color: bool, seed: int):
    rng = random.Random(seed)
    board, moves, sources, slowest = chess.Board(), [], Counter(), 0.0
    token = None  # the server's stamp from the twin's last move (fair play: see app/twin/signing.py)
    while not board.is_game_over(claim_draw=True) and len(moves) < 400:
        if board.turn == bot_color:
            start = time.perf_counter()
            body = {"speed": speed, "level": level, "moves": moves, "token": token}
            reply = client.post(f"{API}/twin/{platform}/{username}/move", json=body)
            slowest = max(slowest, time.perf_counter() - start)
            reply.raise_for_status()
            data = reply.json()
            token = data["token"]
            move = chess.Move.from_uci(data["uci"])
            assert move in board.legal_moves, f"illegal twin move {data}"
            assert data["source"] in ("book", "maia") and data["detail"], data
            assert data["san"] == board.san(move), data
            sources[data["source"]] += 1
            sources["on purpose"] += bool(data.get("on_purpose"))  # low ratings: a weaker Maia-2 idea on purpose
        else:
            move = rng.choice(list(board.legal_moves))
        board.push(move)
        moves.append(move.uci())
    outcome = board.outcome(claim_draw=True)
    return len(moves), outcome.termination.name if outcome else "move limit", sources, slowest


def main(platform: str, username: str) -> None:
    with httpx.Client(timeout=120, headers=live.headers()) as client:
        info = client.get(f"{API}/twin/{platform}/{username}").raise_for_status().json()
        print(f"{username}: {info['games']} games, time controls:",
              ", ".join(f"{s['label']} {s['rating']}" for s in info["speeds"]))
        for i, speed in enumerate(s["speed"] for s in info["speeds"]):
            for level in ("twin", "plus100", "plus200"):
                for bot_color in (chess.WHITE, chess.BLACK):
                    plies, end, sources, slowest = play(client, platform, username, speed, level, bot_color, seed=i)
                    side = "White" if bot_color else "Black"
                    print(f"  {speed:7} {level:8} twin as {side}: {plies:3} half-moves, {end:22} "
                          f"book {sources['book']:2} / maia {sources['maia']:3} ({sources['on purpose']} on purpose), "
                          f"slowest reply {slowest * 1000:.0f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--live", action="store_true", help="play against the live server")
    args = parser.parse_args()
    if args.live:
        API = live.use()
    main(args.platform, args.username)
