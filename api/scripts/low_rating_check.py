"""Low ratings: does the twin make about as many mistakes as the player?

Maia-2 has one group for everyone under 1100, so without help a 220-rated twin plays like a ~1000 player.
Below 1100 the twin sometimes plays one of Maia-2's weaker ideas on purpose (BEGINNER_* in app/twin/player.py).
This script measures how often players really make mistakes, and how often the twin would.

Two steps (from api/; needs Stockfish and the Maia-2 files):

    collect: for the newest games of each account, every position where it was the player's move (outside the
             twin's opening book): Maia-2's ideas, and Stockfish's score for them and for the player's real move.
        .venv\\Scripts\\python scripts/low_rating_check.py collect chesscom:NAME:rapid ... --games 20 --out low.json

    fit: from that file, with no engine time: the player's mistakes per 100 moves, the twin's (exact expected
         values, not samples) without and with the beginner mistakes, and the chance that would match each player.
        .venv\\Scripts\\python scripts/low_rating_check.py fit low.json

A "mistake" here loses 10+ points of winning chances (Lichess formula), a "blunder" 15+: the same scale as the
after-game review and the +100 / +200 safety check. Account names stay in the output file; the printout only
shows ratings.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.importers import load_games  # noqa: E402
from app.twin.judge import StockfishJudge  # noqa: E402
from app.twin.maia import shared_maia  # noqa: E402
from app.twin.player import (  # noqa: E402
    BEGINNER_CANDIDATES,
    BEGINNER_DROP,
    JUDGE_DEPTH,
    MIN_MAIA_PROB,
    REPEAT_FACTOR,
    beginner_chance,
    make_twin,
    repeats_to_avoid,
    win_pct,
)

MISTAKE, BLUNDER = 10.0, 15.0
BALANCED = 300  # centipawns
BANDS = [(0, 300), (300, 450), (450, 700), (700, 900), (900, 1200)]


def collect(accounts: list[str], games_each: int, out: Path) -> None:
    maia, judge = shared_maia(), StockfishJudge()
    if not judge.available:
        sys.exit("Stockfish isn't installed (api/engines/).")
    done = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    try:
        for account in accounts:
            if account in done:
                continue
            site, user, speed = account.strip().split(":")
            games = sorted((g for g in load_games(site, user) if g.speed == speed), key=lambda g: g.played_at)
            if len(games) < 2 * games_each:
                print(f"skipped an account: only {len(games)} {speed} games", flush=True)
                continue
            train, test = games[:-games_each], games[-games_each:]
            twin = make_twin(train, speed)
            start, positions = time.perf_counter(), []
            for game in test:
                me = chess.WHITE if game.my_color == "white" else chess.BLACK
                board = chess.Board()
                for san in game.moves:
                    try:
                        move = board.parse_san(san)
                    except ValueError:
                        break
                    if board.turn == me and not twin.book.moves(board):
                        positions.append(_position(board, move.uci(), twin, maia, judge))
                    board.push(move)
            done[account] = {"rating": twin.rating, "speed": speed, "games": len(test), "positions": positions}
            out.write_text(json.dumps(done), encoding="utf-8")
            print(f"{twin.rating} {speed}: {len(positions)} positions ({time.perf_counter() - start:.0f}s)", flush=True)
    finally:
        judge.close()


def _position(board: chess.Board, played: str, twin, maia, judge) -> dict:
    fen = board.fen()
    probs = maia.move_probs(fen, twin.rating, twin.rating, twin.speed)
    ranked = list(probs)  # most likely first
    asked = set(ranked[:BEGINNER_CANDIDATES]) | {m for m, p in probs.items() if p >= MIN_MAIA_PROB} | {played}
    scores = judge.score_moves(fen, sorted(asked), JUDGE_DEPTH) or {}
    best = judge.evaluate(fen, JUDGE_DEPTH)
    return {
        "fen": fen,
        "played": played,
        "probs": {m: round(p, 5) for m, p in probs.items() if p >= 0.001},
        "avoid": sorted(repeats_to_avoid(board, probs, maia, twin, twin.rating)),
        "scores": scores,
        "best": max(([best.cp] if best else []) + list(scores.values())),
    }


def _drop(pos: dict, move: str) -> float | None:
    cp = pos["scores"].get(move)
    return None if cp is None else max(0.0, win_pct(pos["best"]) - win_pct(cp))


def twin_moves(pos: dict) -> tuple[dict[str, float], dict[str, float] | None]:
    """(how the twin normally picks, how it picks when it plays a weaker idea on purpose, or None if it has none):
    move -> chance. The same rules as choose_move in app/twin/player.py."""
    probs, avoid = pos["probs"], set(pos["avoid"])
    likely = {m: p for m, p in probs.items() if p >= MIN_MAIA_PROB} or probs
    weights = {m: p * (REPEAT_FACTOR if m in avoid else 1) for m, p in likely.items()}
    total = sum(weights.values())
    normal = {m: w / total for m, w in weights.items()}
    ideas = sorted(probs, key=probs.get, reverse=True)[:BEGINNER_CANDIDATES]
    scored = {m: pos["scores"][m] for m in ideas if m in pos["scores"]}
    if not scored:
        return normal, None
    top = max(win_pct(cp) for cp in scored.values())
    weaker = {m: probs[m] for m, cp in scored.items() if top - win_pct(cp) >= BEGINNER_DROP}
    if not weaker:
        return normal, None
    total = sum(weaker.values())
    return normal, {m: w / total for m, w in weaker.items()}


def rates(positions: list[dict], chance: float) -> dict[str, float]:
    """Expected mistakes and blunders per 100 moves for the twin playing a weaker idea with this chance, and how
    often it would play the player's own move."""
    mistakes = blunders = same = counted = 0.0
    for pos in positions:
        normal, weaker = twin_moves(pos)
        mix = dict(normal) if weaker is None else {
            m: (1 - chance) * normal.get(m, 0) + chance * weaker.get(m, 0) for m in set(normal) | set(weaker)}
        known = {m: q for m, q in mix.items() if _drop(pos, m) is not None}
        if not known:
            continue
        scale = 1 / sum(known.values())
        counted += 1
        mistakes += scale * sum(q for m, q in known.items() if _drop(pos, m) >= MISTAKE)
        blunders += scale * sum(q for m, q in known.items() if _drop(pos, m) >= BLUNDER)
        same += mix.get(pos["played"], 0)
    return {"mistakes": 100 * mistakes / counted, "blunders": 100 * blunders / counted, "match": 100 * same / len(positions)}


def player_rates(positions: list[dict]) -> dict[str, float]:
    drops = [d for d in (_drop(p, p["played"]) for p in positions) if d is not None]
    return {"mistakes": 100 * sum(d >= MISTAKE for d in drops) / len(drops),
            "blunders": 100 * sum(d >= BLUNDER for d in drops) / len(drops)}


def balanced(positions: list[dict]) -> list[dict]:
    """Positions within BALANCED centipawns of equal before the move. Once a game is lopsided, even losing a piece
    barely moves the winning chances, so mistakes there don't show (low-rated games turn lopsided early)."""
    return [p for p in positions if abs(p["best"]) <= BALANCED]


def _row(label: str, positions: list[dict], chance: float, players: int | None = None) -> str:
    bal = balanced(positions)
    you, before, now = player_rates(bal), rates(bal, 0.0), rates(bal, chance)
    full = rates(bal, 1.0)
    span = full["mistakes"] - before["mistakes"]
    needed = (you["mistakes"] - before["mistakes"]) / span if span > 0 else float("nan")
    match_before, match_now = rates(positions, 0.0)["match"], rates(positions, chance)["match"]
    who = "" if players is None else f" | {players}"
    return (f"| {label}{who} | {len(bal)} | {you['mistakes']:.1f} | {before['mistakes']:.1f} | {now['mistakes']:.1f} "
            f"| {needed:.2f} | {chance:.2f} | {match_before:.1f}% -> {match_now:.1f}% |")


def fit(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = sorted(data.values(), key=lambda a: a["rating"])
    print("Mistakes (10+ points of winning chances) per 100 moves in balanced positions (within 3 pawns), outside the")
    print("opening book. 'Needed' = the chance of a weaker idea that would match the players; 'used' = beginner_chance.")
    print("Match = how often the twin would play the player's own move (all positions).\n")
    print("| Player | Balanced moves | Player | Twin before | Twin now | Needed | Used | Match before -> now |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for a in rows:
        print(_row(f"{a['rating']} {a['speed']}", a["positions"], beginner_chance(a["rating"])))
    print("\nPooled by rating band (individual players vary a lot; bands are steadier):\n")
    print("| Band | Players | Balanced moves | Players | Twin before | Twin now | Needed | Used (average) | Match before -> now |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for low, high in BANDS:
        group = [a for a in rows if low <= a["rating"] < high]
        if not group:
            continue
        label = f"{min(a['rating'] for a in group)}-{max(a['rating'] for a in group)}"
        chance = sum(beginner_chance(a["rating"]) for a in group) / len(group)
        positions = [p for a in group for p in a["positions"]]
        print(_row(label, positions, chance, players=len(group)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="step", required=True)
    c = sub.add_parser("collect")
    c.add_argument("accounts", nargs="+", help="site:username:speed, e.g. chesscom:someone:rapid")
    c.add_argument("--games", type=int, default=20, help="newest games per account to check (default 20)")
    c.add_argument("--out", type=Path, required=True)
    f = sub.add_parser("fit")
    f.add_argument("file", type=Path)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.step == "collect":
        collect(args.accounts, args.games, args.out)
    else:
        fit(args.file)


if __name__ == "__main__":
    main()
