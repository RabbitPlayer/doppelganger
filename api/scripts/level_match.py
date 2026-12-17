"""Bot against bot: how much stronger do the levels play? Plays games between two settings of the same
player's twin (for example Twin +200 with and without the safety check), swapping colours each game,
and prints the score. Both sides open from the player's book and pick moves with Maia-2.

Usage (from api/; needs the Maia-2 models, and Stockfish for the safety check):
    .venv\\Scripts\\python scripts/level_match.py chesscom Gamersweez --games 30
    --compare repeats: each level plays itself; counts moves that undo the same side's previous move
    ("shuffles"), positions that come back, and threefold-repetition draws (--no-repeat-rule: the old twin).
"""

from __future__ import annotations

import argparse
import math
import random
import sys
import time
from collections import Counter
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.importers import load_games  # noqa: E402
from app.twin.judge import shared_judge  # noqa: E402
from app.twin.maia import shared_maia  # noqa: E402
from app.twin.player import LEVEL_NAMES, choose_move, make_twin  # noqa: E402

MAX_PLIES = 300  # longer games count as a draw


def play(twin, white, black, maia, rng, stats: Counter | None = None, **options) -> tuple[str, int]:
    """One game. Returns ('white' | 'black' | 'draw', number of half-moves). If `stats` is given, counts
    shuffles (a move that undoes the same side's previous move), repeated positions and the game's end."""
    board = chess.Board()
    sides = {chess.WHITE: white, chess.BLACK: black}
    shuffles = Counter()
    while not board.is_game_over(claim_draw=True) and board.ply() < MAX_PLIES:
        level, judge = sides[board.turn]
        move = chess.Move.from_uci(choose_move(board, twin, level, maia, rng, judge=judge, **options).uci)
        if stats is not None:
            previous = board.move_stack[-2] if len(board.move_stack) >= 2 else None
            if previous and (move.from_square, move.to_square) == (previous.to_square, previous.from_square) \
                    and not board.is_capture(move):
                shuffles[board.turn] += 1
        board.push(move)
        if stats is not None and board.is_repetition(2):
            stats["repeated positions"] += 1
    outcome = board.outcome(claim_draw=True)
    if stats is not None:
        stats["shuffles"] += sum(shuffles.values())
        stats["games with 4+ shuffles by one side"] += max(shuffles.values(), default=0) >= 4
        stats["threefold draws"] += outcome is not None and outcome.termination in (
            chess.Termination.THREEFOLD_REPETITION, chess.Termination.FIVEFOLD_REPETITION)
    if outcome is None or outcome.winner is None:
        return "draw", board.ply()
    return ("white" if outcome.winner == chess.WHITE else "black"), board.ply()


def repeat_counts(twin, maia, judge, games: int, seed: int, options: dict) -> None:
    """Each level plays itself; prints how often moves and positions repeat."""
    for level in ("twin", "plus100", "plus200"):
        side = (level, None if level == "twin" else judge)
        rng, stats, plies, draws = random.Random(seed), Counter(), 0, 0
        start = time.perf_counter()
        for _ in range(games):
            result, n = play(twin, side, side, maia, rng, stats, **options)
            plies += n
            draws += result == "draw"
        print(f"{LEVEL_NAMES[level]} vs itself, {games} games, {plies / games / 2:.0f} moves a game, {draws} draws "
              f"({time.perf_counter() - start:.0f}s):")
        for name in ("shuffles", "repeated positions", "games with 4+ shuffles by one side", "threefold draws"):
            print(f"  {name}: {stats[name]} ({stats[name] / games:.2f} a game)")


def elo_gap(score: float) -> str:
    if score <= 0:
        return "-∞"
    if score >= 1:
        return "+∞"
    return f"{-400 * math.log10(1 / score - 1):+.0f}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console can't print "∞" (a 100% score)
    parser = argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--speed", help="time control (default: the one with the most games)")
    parser.add_argument("--games", type=int, default=30, help="games per pairing")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--compare", choices=["check", "ladder", "repeats"], default="check",
                        help="check: +200 with vs without the safety check (and against Twin); "
                             "ladder: +100 vs Twin and +200 vs +100, both with the check; "
                             "repeats: each level against itself, counting repeated moves and positions")
    parser.add_argument("--no-repeat-rule", action="store_true", help="play like the old twin (no repeat rule)")
    args = parser.parse_args()

    games = load_games(args.platform, args.username)
    speed = args.speed or Counter(g.speed for g in games).most_common(1)[0][0]
    twin = make_twin(games, speed)
    maia, judge = shared_maia(), shared_judge()
    if not judge.available:
        sys.exit("Stockfish isn't in api/engines/stockfish/: nothing to compare.")
    rng = random.Random(args.seed)

    def setting(level: str, checked: bool):
        label = LEVEL_NAMES[level] + (" (safety check)" if checked else " (no check)" if level != "twin" else "")
        return label, (level, judge if checked else None)

    if args.compare == "check":
        pairings = [
            (setting("plus200", True), setting("plus200", False)),
            (setting("plus200", True), setting("twin", False)),
            (setting("plus200", False), setting("twin", False)),
        ]
    else:
        pairings = [
            (setting("plus100", True), setting("twin", False)),
            (setting("plus200", True), setting("plus100", True)),
        ]
    print(f"{args.username} ({args.platform}), {speed}: Twin {twin.rating}, +200 = {twin.elo('plus200')}, {args.games} games each\n")
    if args.compare == "repeats":
        try:
            repeat_counts(twin, maia, judge, args.games, args.seed, {"avoid_repeats": False} if args.no_repeat_rule else {})
        finally:
            judge.close()
        return
    try:
        for (name_a, a), (name_b, b) in pairings:
            start = time.perf_counter()
            wins = draws = losses = plies = 0
            for i in range(args.games):
                a_white = i % 2 == 0
                result, n = play(twin, a if a_white else b, b if a_white else a, maia, rng)
                plies += n
                if result == "draw":
                    draws += 1
                elif (result == "white") == a_white:
                    wins += 1
                else:
                    losses += 1
            score = (wins + draws / 2) / args.games
            print(
                f"{name_a} vs {name_b}: {wins} wins, {draws} draws, {losses} losses "
                f"= {100 * score:.0f}% (about {elo_gap(score)} Elo) | "
                f"{plies / args.games / 2:.0f} moves a game, {time.perf_counter() - start:.0f}s"
            )
    finally:
        judge.close()  # a running engine keeps Python from exiting


if __name__ == "__main__":
    main()
