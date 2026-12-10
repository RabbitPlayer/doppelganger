"""How the twin picks a move.

1. If the position is in your opening book, play one of the moves you played there,
   picked at random but weighted by how often you played each ("from your games").
2. Otherwise ask Maia-2 what a player of the twin's rating would play, and pick at random
   using Maia's probabilities ("Maia"). Moves under 2% are ignored, so the twin feels human
   (it doesn't always play the same move) but rarely plays a move almost nobody would.

Levels: "Twin" plays at your rating, "Twin +100" and "Twin +200" ask Maia for a stronger player.
Your book is used at every level: the stronger twins still open like you.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

import chess

from ..importers import Game
from ..report import current_ratings
from .book import OpeningBook, build_book
from .maia import MoveModel, bucket_label, maia_bucket

LEVELS = {"twin": 0, "plus100": 100, "plus200": 200}
LEVEL_NAMES = {"twin": "Twin", "plus100": "Twin +100", "plus200": "Twin +200"}
MIN_MAIA_PROB = 0.02
DEFAULT_RATING = 1500  # only when a player has no rating at all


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


def choose_move(board: chess.Board, twin: Twin, level: str, maia: MoveModel, rng: random.Random) -> Choice:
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
    uci = sample_maia(probs, rng)
    p = probs[uci]
    return Choice(
        uci=uci,
        san=board.san(chess.Move.from_uci(uci)),
        source="maia",
        detail=f"Maia-2 thinks {p:.0%} of players rated {bucket_label(elo)} would play this.",
        probability=p,
    )
