"""Move-match %: how often does the twin pick the move you actually played?

We hide your newest 10% of games, build the twin only from your older games, then go through every
position in the hidden games where it was your move and ask: which move would the twin pick?
That's how the twin is really used: it learns from your past and has to play like you now.

Compared against:
- plain Maia-2 at your rating (no opening book): shows what your own games add;
- a random legal move: the "no skill at all" baseline.

With --levels it also measures Twin +100 / +200 with and without the Stockfish safety check
(needs Stockfish in api/engines/; takes a few minutes).

Run it for one or more players (from api/):
    .venv\\Scripts\\python -m app.twin.evaluate chesscom:Gamersweez lichess:imoglosing --levels --doc ../docs/twin-quality.md
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import chess

from ..importers import CACHE_DIR, USERNAME_RE, Game, load_games
from .book import OpeningBook, build_book
from .maia import MoveModel, model_type
from .player import GUARD_KIND, LEVEL_NAMES, LEVELS, MIN_MAIA_PROB, MoveJudge, guard, rating_for

HOLDOUT_SHARE = 0.10
SMALL_SAMPLE = 1000  # fewer of your moves than this: the numbers can move a few points either way
QUALITY_MAX_AGE = 24 * 60 * 60  # the website re-measures after a day


@dataclass
class Position:
    fen: str
    board: chess.Board
    actual: str  # the move you played (UCI)
    speed: str
    my_elo: int
    opp_elo: int


def split_games(games: list[Game], share: float = HOLDOUT_SHARE) -> tuple[list[Game], list[Game]]:
    """(older games to learn from, newest games to test on)."""
    newest_first = sorted(games, key=lambda g: g.played_at, reverse=True)
    n_test = max(1, round(len(newest_first) * share))
    return newest_first[n_test:], newest_first[:n_test]


def your_positions(games: list[Game], train: list[Game]) -> list[Position]:
    """Every position in these games where it was your move, with the move you played."""
    positions = []
    for game in games:
        my_turn = chess.WHITE if game.my_color == "white" else chess.BLACK
        my_elo = game.my_rating or rating_for(train, game.speed)
        opp_elo = game.opp_rating or my_elo
        board = chess.Board()
        for san in game.moves:
            try:
                move = board.parse_san(san)
            except ValueError:
                break
            if board.turn == my_turn:
                positions.append(Position(board.fen(), board.copy(stack=False), move.uci(), game.speed, my_elo, opp_elo))
            board.push(move)
    return positions


def _pct(hits: float, total: int) -> float | None:
    return round(100 * hits / total, 1) if total else None


def measure(games: list[Game], maia: MoveModel) -> dict:
    """Move-match numbers for one player. Needs at least 2 games."""
    if len(games) < 2:
        raise ValueError("Need at least 2 games to measure move-match.")
    train, test = split_games(games)
    positions = your_positions(test, train)
    books: dict[str, OpeningBook] = {speed: build_book(train, speed) for speed in {p.speed for p in positions}}

    maia_probs = _ask_maia(maia, positions, lambda p: (p.my_elo, p.opp_elo))

    totals: dict[str, float] = defaultdict(float)
    per_speed: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for p, probs in zip(positions, maia_probs):
        maia_top = next(iter(probs))
        counts = books[p.speed].moves(p.board)
        if counts:
            twin_top = counts.most_common(1)[0][0]
            twin_sampled = counts.get(p.actual, 0) / sum(counts.values())
        else:
            twin_top = maia_top
            likely = {m: q for m, q in probs.items() if q >= MIN_MAIA_PROB} or probs
            twin_sampled = likely.get(p.actual, 0) / sum(likely.values())
        row = {
            "positions": 1,
            "twin": twin_top == p.actual,
            "twin_sampled": twin_sampled,
            "maia": maia_top == p.actual,
            "random": 1 / p.board.legal_moves.count(),
            "book": bool(counts),
            "book_twin": bool(counts) and twin_top == p.actual,
            "book_maia": bool(counts) and maia_top == p.actual,
        }
        for key, value in row.items():
            totals[key] += value
            per_speed[p.speed][key] += value

    n, n_book = int(totals["positions"]), int(totals["book"])
    return {
        "games": len(games),
        "train_games": len(train),
        "test_games": len(test),
        "test_from": _day(test[-1].played_at),
        "test_to": _day(test[0].played_at),
        "positions": n,
        "small_sample": n < SMALL_SAMPLE,
        "twin_pct": _pct(totals["twin"], n),
        "twin_sampled_pct": _pct(totals["twin_sampled"], n),
        "maia_pct": _pct(totals["maia"], n),
        "random_pct": _pct(totals["random"], n),
        "book_positions": n_book,
        "book_share_pct": _pct(n_book, n),
        "book_twin_pct": _pct(totals["book_twin"], n_book),
        "book_maia_pct": _pct(totals["book_maia"], n_book),
        "by_speed": [
            {
                "speed": speed,
                "positions": int(t["positions"]),
                "twin_pct": _pct(t["twin"], int(t["positions"])),
                "maia_pct": _pct(t["maia"], int(t["positions"])),
                "random_pct": _pct(t["random"], int(t["positions"])),
            }
            for speed, t in sorted(per_speed.items(), key=lambda kv: -kv[1]["positions"])
        ],
        "measured_at": int(time.time()),
    }


def _ask_maia(maia: MoveModel, positions: list[Position], elos) -> list[dict[str, float]]:
    """Maia's probabilities for every position at once, grouped by model (blitz / rapid).
    `elos(position)` gives (rating Maia plays at, opponent's rating)."""
    answers: list[dict[str, float]] = [{} for _ in positions]
    by_model: dict[str, list[int]] = defaultdict(list)
    for i, p in enumerate(positions):
        by_model[model_type(p.speed)].append(i)
    for kind, indices in by_model.items():
        speed = "blitz" if kind == "blitz" else "rapid"
        results = maia.move_probs_many([(positions[i].fen, *elos(positions[i])) for i in indices], speed)
        for i, probs in zip(indices, results):
            answers[i] = probs
    return answers


class _RememberingJudge:
    """Asks the real judge once per position and set of moves (+100 and +200 often check the same)."""

    def __init__(self, judge: MoveJudge):
        self.judge = judge
        self.answers: dict[tuple, dict[str, int] | None] = {}

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        key = (fen, tuple(sorted(moves)), depth)
        if key not in self.answers:
            self.answers[key] = self.judge.score_moves(fen, moves, depth)
        return self.answers[key]


def measure_levels(games: list[Game], maia: MoveModel, judge: MoveJudge) -> list[dict]:
    """Move-match for Twin +100 / +200 on the same hidden games, without and with the safety check.
    Each level's pick: your most-played move in the book, else Maia-2's top move at your rating +100/+200;
    with the check, Maia's likeliest move that passes it."""
    train, test = split_games(games)
    positions = your_positions(test, train)
    books = {speed: build_book(train, speed) for speed in {p.speed for p in positions}}
    remembering = _RememberingJudge(judge)
    rows = []
    for level in ("plus100", "plus200"):
        plus = LEVELS[level]
        answers = _ask_maia(maia, positions, lambda p: (p.my_elo + plus, p.my_elo))
        totals: dict[str, int] = defaultdict(int)
        for p, probs in zip(positions, answers):
            counts = books[p.speed].moves(p.board)
            if counts:
                pick = counts.most_common(1)[0][0]
                totals["plain"] += pick == p.actual
                totals["checked"] += pick == p.actual
                continue
            totals["outside"] += 1
            maia_top = max(probs, key=probs.get)
            result = guard(p.board, probs, level, remembering)
            safe_top = max(result[0], key=result[0].get) if result else maia_top
            totals["plain"] += maia_top == p.actual
            totals["checked"] += safe_top == p.actual
            totals["changed"] += safe_top != maia_top
            totals["changed_you_played"] += safe_top != maia_top and maia_top == p.actual
        n = len(positions)
        rows.append(
            {
                "level": level,
                "name": LEVEL_NAMES[level],
                "skips": GUARD_KIND[level],
                "plain_pct": _pct(totals["plain"], n),
                "checked_pct": _pct(totals["checked"], n),
                "outside_book": totals["outside"],
                "changed": totals["changed"],
                "changed_pct": _pct(totals["changed"], totals["outside"]),
                "changed_you_played": totals["changed_you_played"],
            }
        )
    return rows


def _day(t: int) -> str:
    d = datetime.fromtimestamp(t, tz=timezone.utc)
    return f"{d:%b} {d.day}, {d.year}"


# ---------------------------------------------------------------- saved results (for the website)


def quality_file(platform: str, username: str) -> Path:
    if not USERNAME_RE.match(username):  # the name becomes part of a file name
        raise ValueError("bad username")
    return CACHE_DIR / f"quality-{platform}-{username.lower()}.json"


def saved_quality(platform: str, username: str, max_age: int = QUALITY_MAX_AGE) -> dict | None:
    path = quality_file(platform, username)
    if not path.exists():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if time.time() - result.get("measured_at", 0) > max_age:
        return None
    return result


def save_quality(platform: str, username: str, result: dict) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    quality_file(platform, username).write_text(json.dumps(result), encoding="utf-8")


# ---------------------------------------------------------------- the written report


def markdown_report(results: list[tuple[str, str, dict]]) -> str:
    lines = [
        "# Twin quality: move-match %",
        "",
        "How often does the twin pick the move the player actually played? We hide each player's newest 10%",
        "of games, build the twin only from their older games, and check every position in the hidden games",
        "where it was the player's move. This is the main quality number from PLAN.md.",
        "",
        "- **Twin**: the player's own opening book while the position is in it (their most-played move),",
        "  then Maia-2's top move at their rating.",
        "- **Plain Maia-2**: Maia-2's top move at the player's rating everywhere (no opening book).",
        "- **Random**: a random legal move (exact average).",
        "- **Twin, as it plays**: the twin picks moves at random by their weights, so this is the chance its",
        "  actual pick matches. It's lower than the Twin number on purpose: variety makes it feel human.",
        "",
        "| Player | Hidden games (your moves) | Twin | Plain Maia-2 | Random | Twin, as it plays | In your book |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for platform, username, r in results:
        site = "Lichess" if platform == "lichess" else "Chess.com"
        lines.append(
            f"| {username} ({site}) | {r['test_games']} ({r['positions']}) | **{r['twin_pct']}%** | {r['maia_pct']}% | "
            f"{r['random_pct']}% | {r['twin_sampled_pct']}% | {r['book_share_pct']}% of moves |"
        )
    lines += ["", "## Details", ""]
    for platform, username, r in results:
        site = "Lichess" if platform == "lichess" else "Chess.com"
        lines += [
            f"### {username} ({site})",
            "",
            f"- {r['games']} games: learned from the older {r['train_games']}, tested on the newest {r['test_games']} "
            f"({r['test_from']} to {r['test_to']}), {r['positions']} of the player's moves.",
            f"- Inside the opening book ({r['book_positions']} moves): Twin {r['book_twin_pct']}% vs plain Maia-2 "
            f"{r['book_maia_pct']}%. Outside the book both play Maia-2's move, so the whole difference comes from here.",
        ]
        for s in r["by_speed"]:
            lines.append(
                f"- {s['speed'].title()}: {s['positions']} moves, Twin {s['twin_pct']}%, "
                f"Maia-2 {s['maia_pct']}%, random {s['random_pct']}%."
            )
        if r["small_sample"]:
            lines.append(f"- Small sample (under {SMALL_SAMPLE} moves): these numbers can move a few points either way.")
        lines.append("")
        if r.get("levels"):
            lines += [
                "| Level | Matches your move, no safety check | With the safety check | Moves the check changed |",
                "| --- | --- | --- | --- |",
            ]
            for lv in r["levels"]:
                lines.append(
                    f"| {lv['name']} (skips {lv['skips']}) | {lv['plain_pct']}% | {lv['checked_pct']}% | "
                    f"{lv['changed']} of {lv['outside_book']} moves after the book ({lv['changed_pct']}%) |"
                )
            lines += [
                "",
                "Matching stays about the same at every level: Maia-2's rating setting changes its favourite move only a",
                "little. The safety check (Stockfish looks at Maia-2's top 5 ideas and the level skips the ones that lose",
                "too much) changes only a few moves, so the stronger twins still play like the player; Twin is never checked.",
                "",
            ]
    when = datetime.now(timezone.utc)
    lines.append(f"_Measured {when:%b} {when.day}, {when.year} with `python -m app.twin.evaluate`._")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("players", nargs="+", help="platform:username, e.g. chesscom:Gamersweez")
    parser.add_argument("--doc", type=Path, help="write a markdown report to this file")
    parser.add_argument("--levels", action="store_true", help="also measure +100 / +200 with and without the safety check")
    args = parser.parse_args()

    from .judge import shared_judge

    judge = shared_judge()
    if args.levels and not judge.available:
        parser.error("--levels needs Stockfish in api/engines/stockfish/ (or STOCKFISH_PATH)")
    try:
        _run(args, judge)
    finally:
        judge.close()  # a running engine keeps Python from exiting


def _run(args, judge) -> None:
    from .maia import shared_maia

    results = []
    for player in args.players:
        platform, username = player.split(":", 1)
        start = time.perf_counter()
        result = measure(load_games(platform, username), shared_maia())
        save_quality(platform, username, result)
        results.append((platform, username, result))
        print(
            f"{username} ({platform}): {result['positions']} moves in {result['test_games']} hidden games | "
            f"Twin {result['twin_pct']}% | Maia-2 {result['maia_pct']}% | random {result['random_pct']}% | "
            f"as it plays {result['twin_sampled_pct']}% | in book {result['book_share_pct']}% "
            f"(Twin {result['book_twin_pct']}% vs Maia {result['book_maia_pct']}%) | {time.perf_counter() - start:.0f}s"
        )
        if args.levels:
            start = time.perf_counter()
            result["levels"] = measure_levels(load_games(platform, username), shared_maia(), judge)
            for lv in result["levels"]:
                print(
                    f"  {lv['name']}: {lv['plain_pct']}% without the check, {lv['checked_pct']}% with it; "
                    f"check changed {lv['changed']} of {lv['outside_book']} moves after the book "
                    f"({lv['changed_you_played']} of them were the move you played)"
                )
            print(f"  levels measured in {time.perf_counter() - start:.0f}s")
    if args.doc:
        args.doc.write_text(markdown_report(results), encoding="utf-8")
        print(f"Wrote {args.doc}")


if __name__ == "__main__":
    main()
