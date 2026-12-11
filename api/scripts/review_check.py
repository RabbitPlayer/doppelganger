"""Sends the friend's game (tests/fixtures.py REVIEW_GAME, White = the player) to the running backend's
after-game review and prints the moments. Uses the given account's twin for the rating and Maia-2, so the
real Maia-2 and Stockfish are used. Exits 1 unless 48.Rh7 is one of the moments.

Needs the backend running. Usage (from api/):
    .venv\\Scripts\\python scripts/review_check.py chesscom Gamersweez [--speed blitz]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.fixtures import REVIEW_GAME, uci_moves  # noqa: E402


def call(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--speed", help="time control (default: the account's most played)")
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # sentences contain "→"

    base = f"{args.api}/twin/{args.platform}/{args.username}"
    info = call(base)
    speed = args.speed or info["default_speed"]
    rating = next(s["rating"] for s in info["speeds"] if s["speed"] == speed)
    print(f"twin: {args.platform} {args.username}, {speed} {rating}; safety check: {info['safety_check']}")

    start = time.perf_counter()
    review = call(f"{base}/review", {"speed": speed, "you": "white", "moves": uci_moves(REVIEW_GAME)})
    seconds = time.perf_counter() - start
    print(f"review: {review['status']} in {seconds:.1f} s, Twin +200 = {review['better_elo']}")
    for i, m in enumerate(review["moments"], 1):
        print(f"{i}. move {m['move_number']}: you {m['played']['san']}, Twin +200 {m['better']['san']} | "
              f"winning chances {m['win_before']:.0f}% -> {m['played']['win']:.0f}% "
              f"(Twin +200: {m['better']['win']:.0f}%) | {m['kind']}: {m['explanation']}")
        assert m["better"]["uci"] != m["played"]["uci"], "Twin +200 played the same move"

    found = any(m["move_number"] == 48 and m["played"]["san"] == "Rh7" for m in review["moments"])
    print("48.Rh7 found" if found else "48.Rh7 NOT FOUND")
    if not found:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
