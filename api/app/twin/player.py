"""How the twin picks a move.

1. If the position is in your opening book, play one of the moves you played there,
   picked at random but weighted by how often you played each ("from your games").
2. Otherwise ask Maia-2 what a player of the twin's rating would play, and pick at random
   using Maia's probabilities ("Maia"). Moves under 2% are ignored, so the twin feels human
   (it doesn't always play the same move) but rarely plays a move almost nobody would.

Levels: "Twin" plays at your rating, "Twin +100" and "Twin +200" ask Maia for a stronger player.
Your book is used at every level: the stronger twins still open like you.

Safety check (+100 and +200 only, after the book): Stockfish takes a quick look at Maia's top 5 ideas
and the twin skips the ones that throw away too much of its winning chances: blunders at +100,
mistakes and blunders at +200 (Lichess's definitions). It then picks among the rest by Maia's
probabilities as usual, so Maia still chooses the move; Stockfish only judges. "Twin" is never
checked: it plays like you, mistakes included.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Protocol

import chess

from ..importers import Game
from ..report import current_ratings
from .book import OpeningBook, build_book
from .maia import MoveModel, bucket_label, maia_bucket

LEVELS = {"twin": 0, "plus100": 100, "plus200": 200}
LEVEL_NAMES = {"twin": "Twin", "plus100": "Twin +100", "plus200": "Twin +200"}
MIN_MAIA_PROB = 0.02
DEFAULT_RATING = 1500  # only when a player has no rating at all

# Safety check: the biggest drop in winning chances (percentage points, compared with the best of the
# candidates) a level accepts. Lichess calls a drop of 10+ points a mistake and 15+ a blunder.
GUARD = {"plus100": 15.0, "plus200": 10.0}
GUARD_KIND = {"plus100": "blunders", "plus200": "mistakes or blunders"}
GUARD_CANDIDATES = 5
JUDGE_DEPTH = 10  # a quick look: about 0.1 s


class MoveJudge(Protocol):
    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        """Centipawns for each move, from the side to move's view; None if the engine isn't available."""
        ...


def win_pct(cp: float) -> float:
    """Winning chances (0-100) for a score in centipawns: Lichess's formula."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


class GameOver(Exception):
    pass


@dataclass
class Twin:
    speed: str
    rating: int  # the player's current rating in this time control
    book: OpeningBook

    def elo(self, level: str) -> int:
        return self.rating + LEVELS[level]


@dataclass
class Choice:
    uci: str
    san: str
    source: str  # "book" (from your games) or "maia"
    detail: str  # plain-English reason, shown on the website
    times_played: int | None = None  # book: how often you played this move here
    times_total: int | None = None  # book: how often you were in this position
    probability: float | None = None  # maia: chance Maia gave this move
    skipped: int = 0  # maia at +100/+200: how many of Maia's top ideas the safety check ruled out


def rating_for(games: list[Game], speed: str) -> int:
    """Your rating in this time control, or your closest available rating."""
    rated = current_ratings(games)
    if speed in rated:
        return rated[speed]
    newest = sorted(games, key=lambda g: g.played_at, reverse=True)
    for pool in ([g for g in newest if g.speed == speed], newest):
        for g in pool:
            if g.my_rating:
                return g.my_rating
    return DEFAULT_RATING


def make_twin(games: list[Game], speed: str) -> Twin:
    return Twin(speed=speed, rating=rating_for(games, speed), book=build_book(games, speed))


def level_info(rating: int) -> list[dict]:
    """The three levels with their rating. `same_as` is set when Maia-2 can't tell a level apart from
    the one below it (Maia-2 has one group for everyone under 1100 and one for 2000+)."""
    levels = []
    for key, plus in LEVELS.items():
        elo = rating + plus
        same_as = next((lv["key"] for lv in levels if maia_bucket(lv["elo"]) == maia_bucket(elo)), None)
        levels.append({"key": key, "name": LEVEL_NAMES[key], "elo": elo, "maia_group": bucket_label(elo), "same_as": same_as})
    return levels


def sample_maia(probs: dict[str, float], rng: random.Random, min_prob: float = MIN_MAIA_PROB) -> str:
    """Pick a move at random using Maia's probabilities, skipping moves below min_prob."""
    likely = {m: p for m, p in probs.items() if p >= min_prob}
    if not likely:  # every move is unlikely (many equal choices): just use them all
        likely = probs
    moves = list(likely)
    return rng.choices(moves, weights=[likely[m] for m in moves])[0]


def guard(board: chess.Board, probs: dict[str, float], level: str, judge: MoveJudge | None) -> tuple[dict[str, float], int, int] | None:
    """The safety check. Returns (Maia's top candidates that passed, with their probabilities; how many
    were ruled out; how many were checked), or None when this level isn't checked or there's no engine."""
    max_drop = GUARD.get(level)
    if max_drop is None or judge is None:
        return None
    top = sorted(probs, key=probs.get, reverse=True)[:GUARD_CANDIDATES]
    scores = judge.score_moves(board.fen(), top, JUDGE_DEPTH)
    if not scores:
        return None
    wins = {m: win_pct(scores[m]) for m in top if m in scores}
    best = max(wins.values())
    kept = {m: probs[m] for m in top if m not in wins or best - wins[m] < max_drop}
    return kept, len(top) - len(kept), len(top)


def choose_move(
    board: chess.Board, twin: Twin, level: str, maia: MoveModel, rng: random.Random, judge: MoveJudge | None = None
) -> Choice:
    if level not in LEVELS:
        raise ValueError(f"Unknown level '{level}'")
    if board.is_game_over():
        raise GameOver("The game is already over.")

    counts = twin.book.moves(board)
    if counts:
        moves = list(counts)
        uci = rng.choices(moves, weights=[counts[m] for m in moves])[0]
        played, total = counts[uci], sum(counts.values())
        times = "once" if played == 1 else f"{played} times"
        return Choice(
            uci=uci,
            san=board.san(chess.Move.from_uci(uci)),
            source="book",
            detail=f"You played this {times} in this position (out of {total}).",
            times_played=played,
            times_total=total,
        )

    elo = twin.elo(level)
    probs = maia.move_probs(board.fen(), elo, twin.rating, twin.speed)
    checked = guard(board, probs, level, judge)
    skipped = 0
    if checked is None:
        uci = sample_maia(probs, rng)
    else:
        kept, skipped, total = checked
        likely = {m: q for m, q in kept.items() if q >= MIN_MAIA_PROB}
        if likely:
            uci = sample_maia(likely, rng)
        else:  # only unlikely moves passed: play the likeliest of them
            uci = max(kept, key=kept.get)
    p = probs[uci]
    detail = f"Maia-2 thinks {p:.0%} of players rated {bucket_label(elo)} would play this."
    if skipped:
        detail += f" Safety check: skipped {skipped} of Maia-2's top {total} moves ({GUARD_KIND[level]})."
    return Choice(
        uci=uci,
        san=board.san(chess.Move.from_uci(uci)),
        source="maia",
        detail=detail,
        probability=p,
        skipped=skipped,
    )
