"""Fix your mistakes: the moments of your real games that are worth training.

1. Your newest finished games; every move of yours is graded by the same rules as the after-game review
   (review.score_game), at your rating in that game. Only mistakes and blunders count, so opening theory and games
   that were already decided are left out.
2. Fair training only: Twin +200 (Maia-2 at your rating +200, after its safety check) must have a good idea there. If
   even it wouldn't find a good move, the position is too hard and is left out.
3. One sentence says what went wrong (explain.py), in both languages: the browser keeps the mistake for weeks, and the
   reader may switch language.

Stockfish only judges. The move shown on request is Maia-2's (good_idea).
"""

from __future__ import annotations

import chess

from ..importers import Game
from ..lang import LANGUAGES, language
from .explain import explain
from .maia import MoveModel
from .move_ratings import question_mark, score_position
from .player import DEFAULT_RATING, LEVELS, guard, win_chances
from .review import BETTER_LEVEL, PositionJudge, score_game

RECENT_GAMES = 20  # your newest games
MIN_PLIES = 20  # at least 10 moves by each side
PER_GAME = 3  # one terrible game mustn't fill the whole training
MAX_MISTAKES = 30
MIN_IDEA = 0.05  # Twin +200 "has" an idea when Maia-2 gives it at least this chance


class EngineStopped(RuntimeError):
    """Stockfish stopped while checking."""


def training_games(games: list[Game]) -> list[Game]:
    """Your newest games that are long enough, newest first."""
    long_enough = [g for g in games if len(g.moves) >= MIN_PLIES]
    return sorted(long_enough, key=lambda g: g.played_at, reverse=True)[:RECENT_GAMES]


def good_idea(board: chess.Board, rating: int, speed: str, maia: MoveModel, judge: PositionJudge,
              exclude: str) -> str | None:
    """The likeliest idea of Twin +200 here that gets no question mark, other than `exclude`; None if it has none."""
    probs = maia.move_probs(board.fen(), rating + LEVELS[BETTER_LEVEL], rating, speed)
    checked = guard(board, probs, BETTER_LEVEL, judge)
    kept = checked[0] if checked else probs
    before = score_position(board, judge)
    if before is None:
        raise EngineStopped
    for uci in sorted(kept, key=kept.get, reverse=True):
        if kept[uci] < MIN_IDEA:
            return None
        if uci == exclude:
            continue
        move = chess.Move.from_uci(uci)
        after = board.copy()
        after.push(move)
        ev = score_position(after, judge)
        if ev is None:
            raise EngineStopped
        if question_mark(board, move, before.cp, -ev.cp, rating) is None:
            return uci
    return None


def _moves_of(game: Game) -> list[str]:
    """The game in UCI; a game the site stored oddly is read up to the damage."""
    board, moves = chess.Board(), []
    for san in game.moves:
        try:
            moves.append(board.push_san(san).uci())
        except ValueError:
            break
    return moves


def scan_game(game: Game, maia: MoveModel, judge: PositionJudge) -> list[dict]:
    """The mistakes of one game worth training, worst first. Raises EngineStopped if the engine stopped."""
    you = chess.WHITE if game.my_color == "white" else chess.BLACK
    mine = game.my_rating or DEFAULT_RATING
    moves = _moves_of(game)
    drops = score_game(moves, you, judge, mine)
    if drops is None:
        raise EngineStopped
    found = []
    for d in drops:
        if len(found) == PER_GAME:
            break
        if d.label == "inaccuracy":
            continue
        board = chess.Board()
        for uci in moves[: d.ply]:
            board.push_uci(uci)
        if good_idea(board, mine, game.speed, maia, judge, exclude=d.uci) is None:
            continue
        text, kind = {}, ""
        for lang in LANGUAGES:
            with language(lang):
                kind, text[lang] = explain(board, d.uci, d.cp_before, d.cp_after, d.best_line, d.reply_line, mine,
                                           opponent="opponent")
        found.append({
            "id": f"{game.id}-{d.ply}", "url": game.url, "played_at": game.played_at, "speed": game.speed,
            "color": game.my_color, "score": game.score, "my_rating": mine, "opp_rating": game.opp_rating or mine,
            "ply": d.ply, "move_number": d.ply // 2 + 1, "moves": moves[: d.ply], "fen": d.fen, "uci": d.uci,
            "san": board.san(chess.Move.from_uci(d.uci)), "label": d.label, "drop": round(d.drop, 1),
            "win_before": round(win_chances(d.cp_before, mine), 1), "win_after": round(win_chances(d.cp_after, mine), 1),
            "kind": kind, "text": text,
        })
    return found


def pick(per_game: list[list[dict]]) -> list[dict]:
    """All games' mistakes in one list, the biggest loss of winning chances first."""
    return sorted((m for found in per_game for m in found), key=lambda m: m["drop"], reverse=True)[:MAX_MISTAKES]
