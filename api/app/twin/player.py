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

Repeats (every level, after the book): Maia-2 looks at one position at a time and doesn't remember the game, so the
twin could undo its own moves (users saw a knight go back and forth 4 times). A move that repeats keeps only a small
part of its chance, as long as the twin has other likely moves. When Maia-2 itself rates the twin's chances as low, a
repetition draw would suit it, so then it may repeat a position (only that leads to a draw; going back and forth while
the opponent makes progress doesn't).

Low ratings: Maia-2 has one group for everyone under 1100, and it makes as many mistakes as Chess.com players rated
~750-1100. Lower-rated players make more, so below 750 the twin sometimes plays one of Maia-2's weaker ideas on
purpose, more often the lower the rating (beginner_chance, matched to 16 real players' mistakes with
scripts/low_rating_check.py). Stockfish only labels which of Maia-2's top ideas lose 10+ points of winning chances;
the move always comes from Maia-2's list.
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
from ..lang import count, t
from .maia import MoveModel, bucket_label, maia_bucket

LEVELS = {"twin": 0, "plus100": 100, "plus200": 200}
LEVEL_NAMES = {"twin": "Twin", "plus100": "Twin +100", "plus200": "Twin +200"}
MIN_MAIA_PROB = 0.02
DEFAULT_RATING = 1500  # only when a player has no rating at all

# Safety check: the biggest drop in winning chances (percentage points, compared with the best of the
# candidates) a level accepts. Lichess calls a drop of 10+ points a mistake and 15+ a blunder.
GUARD = {"plus100": 15.0, "plus200": 10.0}
GUARD_KIND = {"plus100": "blunders", "plus200": "mistakes or blunders"}
GUARD_KIND_RU = {"plus100": "зевки", "plus200": "ошибки и зевки"}
GUARD_CANDIDATES = 5
JUDGE_DEPTH = 10  # a quick look: about 0.1 s

REPEAT_FACTOR = 0.02  # a move that repeats keeps 2% of its chance
REPEAT_WINDOW = 4  # "pieces back where they stood": compared with the twin's last 4 moves
CLEARLY_WORSE = 0.30  # Maia-2's own estimate of the twin's chances; below this the twin may repeat (for a draw)
BEGINNER_BELOW = 750  # from here up Maia-2's under-1100 group already makes as many mistakes as the players
BEGINNER_PER_100 = 0.02  # chance of a weaker idea, per 100 points under BEGINNER_BELOW (220 -> 0.106)
BEGINNER_MAX = 0.15
BEGINNER_CANDIDATES = 8  # how many of Maia-2's top ideas Stockfish labels
BEGINNER_DROP = 10.0  # a weaker idea loses this many points of winning chances (a mistake or a blunder)
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}


class MoveJudge(Protocol):
    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        """Centipawns for each move, from the side to move's view; None if the engine isn't available."""
        ...


def win_pct(cp: float) -> float:
    """Winning chances (0-100) for a score in centipawns: Lichess's formula."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def win_chances(cp: float, rating: int) -> float:
    """What a score is really worth to players of this rating (0-100): the expected score of their games.
    Lichess's formula fits strong players. Measured on 2,721 real games between players rated 100-3300
    (docs/twin-quality.md), a lead of 3-5 pawns scores only 53-58% under 500, because beginners give it back.
    Used for the move ratings and the review; the twin's own checks (guard, beginner_chance) keep win_pct."""
    steepness = min(0.00368208, 0.0009 + 0.000001 * max(rating, 0))
    return 100 / (1 + math.exp(-steepness * cp))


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
    detail: str  # the reason in plain words, shown on the website
    times_played: int | None = None  # book: how often you played this move here
    times_total: int | None = None  # book: how often you were in this position
    probability: float | None = None  # maia: chance Maia gave this move
    skipped: int = 0  # maia at +100/+200: how many of Maia's top ideas the safety check ruled out
    on_purpose: bool = False  # under 1100: one of Maia's weaker ideas, played on purpose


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


def beginner_chance(rating: int) -> float:
    """How often (0-1) a twin at this rating plays one of Maia-2's weaker ideas on purpose: 0 from BEGINNER_BELOW up."""
    if rating >= BEGINNER_BELOW:
        return 0.0
    return round(min(BEGINNER_MAX, BEGINNER_PER_100 * (BEGINNER_BELOW - rating) / 100), 3)


def level_info(rating: int, engine: bool = True) -> list[dict]:
    """The three levels with their rating. `same_as` is set when a level would play like the one below it:
    Maia-2 has one group for everyone under 1100 and one for 2000+. Under BEGINNER_BELOW the levels still differ
    when Stockfish is there (`engine`), by how often they play a weaker idea on purpose (`beginner_chance`)."""
    levels = []
    for key, plus in LEVELS.items():
        elo = rating + plus
        chance = beginner_chance(elo) if engine else 0.0
        same_as = next(
            (lv["key"] for lv in levels if maia_bucket(lv["elo"]) == maia_bucket(elo) and lv["beginner_chance"] == chance),
            None,
        )
        levels.append({
            "key": key, "name": LEVEL_NAMES[key], "elo": elo, "maia_group": bucket_label(elo), "same_as": same_as,
            "beginner_chance": chance,
        })
    return levels


def sample_maia(
    probs: dict[str, float], rng: random.Random, min_prob: float = MIN_MAIA_PROB, avoid: frozenset | set = frozenset()
) -> str:
    """Pick a move at random using Maia's probabilities, skipping moves below min_prob. Moves in `avoid` (repeats)
    keep only REPEAT_FACTOR of their chance; an unlikely move never takes their place."""
    likely = {m: p for m, p in probs.items() if p >= min_prob}
    if not likely:  # every move is unlikely (many equal choices): just use them all
        likely = probs
    moves = list(likely)
    return rng.choices(moves, weights=[likely[m] * (REPEAT_FACTOR if m in avoid else 1) for m in moves])[0]


def _setup(board: chess.Board, color: chess.Color) -> frozenset:
    """Where this side's pieces stand."""
    return frozenset((square, piece.piece_type) for square, piece in board.piece_map().items() if piece.color == color)


def _in_danger(board: chess.Board, square: chess.Square) -> bool:
    """Is the piece on this square attacked by a cheaper piece, or attacked and not defended?"""
    piece = board.piece_at(square)
    attackers = board.attackers(not piece.color, square)
    if not attackers:
        return False
    if not board.attackers(piece.color, square):
        return True
    return min(VALUES[board.piece_type_at(a)] for a in attackers) < VALUES[piece.piece_type]


def _repeats_position(board: chess.Board, move: chess.Move) -> bool:
    board.push(move)
    try:
        return board.is_repetition(2)
    finally:
        board.pop()


def repeats(board: chess.Board, moves) -> set[str]:
    """Which of these moves (UCI) repeat: they bring back a position already seen in this game, move a piece straight
    back to where it just came from, or put the side to move's pieces back where they stood within its last
    REPEAT_WINDOW moves (a piece going back and forth). Never a repeat: captures, pawn moves and castling (they can't
    be undone), moves out of check, moving a piece in danger."""
    if board.is_check():
        return set()
    me = board.turn
    last = board.move_stack[-2] if len(board.move_stack) >= 2 else None  # this side's previous move
    earlier, replay = set(), board.copy()
    for _ in range(min(2 * REPEAT_WINDOW, len(replay.move_stack))):
        replay.pop()
        earlier.add(_setup(replay, me))
    found = set()
    for uci in moves:
        move = chess.Move.from_uci(uci)
        if (board.is_capture(move) or board.is_castling(move) or board.piece_type_at(move.from_square) == chess.PAWN
                or _in_danger(board, move.from_square)):
            continue
        if last and (move.from_square, move.to_square) == (last.to_square, last.from_square):
            found.add(uci)
            continue
        board.push(move)
        try:
            if board.is_repetition(2) or _setup(board, me) in earlier:
                found.add(uci)
        finally:
            board.pop()
    return found


def repeats_to_avoid(board: chess.Board, probs: dict[str, float], maia: MoveModel, twin: Twin, elo: int) -> set[str]:
    """The likely moves that repeat. When Maia-2 rates the twin's chances as clearly worse, the ones that repeat a
    position stay allowed (a repetition draw would suit it)."""
    found = repeats(board, [m for m, p in probs.items() if p >= MIN_MAIA_PROB])
    if found and maia.win_chance(board.fen(), elo, twin.rating, twin.speed) < CLEARLY_WORSE:
        return {m for m in found if not _repeats_position(board, chess.Move.from_uci(m))}
    return found


def mistake_on_purpose(
    board: chess.Board, probs: dict[str, float], elo: int, judge: MoveJudge | None, rng: random.Random, avoid: set[str]
) -> str | None:
    """Under 1100, with beginner_chance(elo): one of Maia-2's top ideas that Stockfish says loses 10+ points of
    winning chances, picked by Maia-2's probabilities. None when no mistake is due or none of the ideas is weaker
    (Stockfish is only asked when a mistake is due)."""
    chance = beginner_chance(elo)
    if judge is None or chance <= 0 or rng.random() >= chance:
        return None
    ideas = sorted(probs, key=probs.get, reverse=True)[:BEGINNER_CANDIDATES]
    scores = judge.score_moves(board.fen(), ideas, JUDGE_DEPTH)
    if not scores:
        return None
    top = max(win_pct(cp) for cp in scores.values())
    weaker = {m: probs[m] for m, cp in scores.items() if top - win_pct(cp) >= BEGINNER_DROP}
    return sample_maia(weaker, rng, min_prob=0, avoid=avoid) if weaker else None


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
    board: chess.Board, twin: Twin, level: str, maia: MoveModel, rng: random.Random, judge: MoveJudge | None = None,
    avoid_repeats: bool = True,
) -> Choice:
    if level not in LEVELS:
        raise ValueError(f"Unknown level '{level}'")
    if board.is_game_over():
        raise GameOver(t("The game is already over.", "Партия уже закончена."))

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
            detail=t(
                f"You played this {times} in this position (out of {total}).",
                f"Ход из твоих партий: в этой позиции он встречался {count(played, 'раз', 'раза', 'раз')} из {total}.",
            ),
            times_played=played,
            times_total=total,
        )

    elo = twin.elo(level)
    probs = maia.move_probs(board.fen(), elo, twin.rating, twin.speed)
    avoid = repeats_to_avoid(board, probs, maia, twin, elo) if avoid_repeats else set()
    weaker = mistake_on_purpose(board, probs, elo, judge, rng, avoid)
    if weaker:
        p = probs[weaker]
        return Choice(
            uci=weaker,
            san=board.san(chess.Move.from_uci(weaker)),
            source="maia",
            detail=t(
                f"Players rated around {elo} make more mistakes than Maia-2's group for all players under 1100, so "
                f"now and then the twin plays one of Maia-2's weaker ideas on purpose. This was one: Maia-2 thinks "
                f"{p:.0%} of players rated under 1100 would play it.",
                f"Игроки с рейтингом около {elo} ошибаются чаще, чем вся группа Maia-2 с рейтингом ниже 1100, поэтому "
                f"иногда двойник нарочно выбирает ход послабее. Это как раз такой ход: по оценке Maia-2, так сыграли бы "
                f"{p:.0%} игроков с рейтингом ниже 1100.",
            ),
            probability=p,
            on_purpose=True,
        )
    checked = guard(board, probs, level, judge)
    skipped = 0
    if checked is None:
        uci = sample_maia(probs, rng, avoid=avoid)
    else:
        kept, skipped, total = checked
        likely = {m: q for m, q in kept.items() if q >= MIN_MAIA_PROB}
        if likely:
            uci = sample_maia(likely, rng, avoid=avoid)
        else:  # only unlikely moves passed: play the likeliest of them
            uci = max(kept, key=kept.get)
    p = probs[uci]
    detail = t(f"Maia-2 thinks {p:.0%} of players rated {bucket_label(elo)} would play this.",
               f"По оценке Maia-2, так сыграли бы {p:.0%} игроков с рейтингом {bucket_label(elo)}.")
    if skipped:
        detail += t(f" Safety check: skipped {skipped} of Maia-2's top {total} moves ({GUARD_KIND[level]}).",
                    f" Проверка ходов: отброшено {skipped} из {total} главных идей Maia-2 ({GUARD_KIND_RU[level]}).")
    return Choice(
        uci=uci,
        san=board.san(chess.Move.from_uci(uci)),
        source="maia",
        detail=detail,
        probability=p,
        skipped=skipped,
    )
