"""The after-game review: "3 moments where your better twin played differently".

1. Stockfish scores every position of the finished game once (it only judges).
2. Your moves that get a question mark by the same rules as the live move ratings (move_ratings.question_mark):
   blunders first, then mistakes, then inaccuracies; the biggest drop in winning chances first.
3. For those, Twin +200 (Maia-2 at your rating +200, with the +200 safety check) picks the
   move it would most likely play. A drop becomes a moment only if that move is different from yours and
   at least 5 points better. At most 3 moments.
4. explain.py writes one plain sentence for each.
5. Highlights: your Brilliant !! and Great ! moves (move_ratings.py, the same rules as the live move ratings,
   from the same evaluations), each with one plain sentence.

Also judges a "Try again" move on a moment's position (good / better / still a mistake / same move).
Stockfish never supplies the move shown as better: Maia-2 does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import chess

from ..lang import PIECES, t
from .explain import explain
from .judge import Evaluation
from .maia import MoveModel, bucket_label
from .move_ratings import RATING_DEPTH, GREAT_GAP, MoveRating, question_mark, rate_game, score_position
from .player import MoveJudge, Twin, guard, win_chances

REVIEW_DEPTH = RATING_DEPTH  # the live move ratings use the same, so they agree with the review
SEVERITY = {"inaccuracy": 1, "mistake": 2, "blunder": 3}
MIN_GAIN = 5.0  # Twin +200's move must be at least this much better than yours
MAX_MOMENTS = 3
BETTER_LEVEL = "plus200"


class PositionJudge(MoveJudge, Protocol):
    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        """Score (centipawns for the side to move) and best line; None if the engine isn't available."""
        ...


@dataclass
class MoveScore:
    uci: str
    san: str
    cp: int  # centipawns after the move, from your view
    win: float  # your winning chances after the move (0-100)


@dataclass
class Moment:
    ply: int  # half-move index of your move in the game (0 = White's first move)
    move_number: int
    fen: str  # the position before your move
    played: MoveScore
    better: MoveScore  # Twin +200's move
    cp_before: int  # the position's score with best play, from your view
    win_before: float
    drop: float  # points of winning chances your move lost
    kind: str  # which explanation rule fitted (explain.py)
    explanation: str


@dataclass
class Highlight:
    ply: int
    move_number: int
    fen: str  # the position before your move
    uci: str
    san: str
    label: str  # "brilliant" or "great"
    symbol: str  # "!!" or "!"
    win_before: float
    win_after: float
    explanation: str


@dataclass
class Review:
    status: str  # "ok", "no_engine" (Stockfish isn't installed on the server) or "engine_failed" (it stopped)
    better_elo: int  # Twin +200's rating
    moments: list[Moment]
    highlights: list[Highlight] = field(default_factory=list)  # your brilliant and great moves, in game order


@dataclass
class TryResult:
    san: str
    verdict: str  # "good", "better", "mistake" or "same"
    win_best: float
    win_after: float
    message: str


@dataclass
class Drop:
    ply: int
    fen: str
    uci: str
    cp_before: int
    cp_after: int
    drop: float
    label: str  # inaccuracy / mistake / blunder
    best_line: list[str]
    reply_line: list[str]


def _win(cp: int, rating: int) -> float:
    return round(win_chances(cp, rating), 1)


_score = score_position  # checkmate / draws need no engine


def score_game(moves: list[str], you: chess.Color, judge: PositionJudge, rating: int,
               from_ply: int = 0) -> list[Drop] | None:
    """Your moves (from `from_ply` on) with a question mark, worst first. `rating`: yours.
    None if the engine isn't available."""
    board = chess.Board()
    boards = [board.copy(stack=False)]
    for uci in moves:
        board.push_uci(uci)
        boards.append(board.copy())
    yours = [i for i in range(max(from_ply, 0), len(moves)) if boards[i].turn == you]
    evals: dict[int, Evaluation] = {}
    for i in sorted({j for i in yours for j in (i, i + 1)}):
        ev = _score(boards[i], judge)
        if ev is None:
            return None
        evals[i] = ev
    drops = []
    for i in yours:
        cp_before, cp_after = evals[i].cp, -evals[i + 1].cp
        label = question_mark(boards[i], chess.Move.from_uci(moves[i]), cp_before, cp_after, rating)
        if label:
            drop = win_chances(cp_before, rating) - win_chances(cp_after, rating)
            drops.append(Drop(i, boards[i].fen(), moves[i], cp_before, cp_after, drop, label, evals[i].pv, evals[i + 1].pv))
    drops.sort(key=lambda d: (SEVERITY[d.label], d.drop), reverse=True)
    return drops


def better_move(board: chess.Board, twin: Twin, maia: MoveModel, judge: PositionJudge, exclude: str) -> str | None:
    """The move Twin +200 would most likely play here (after its safety check), other than `exclude`."""
    probs = maia.move_probs(board.fen(), twin.elo(BETTER_LEVEL), twin.rating, twin.speed)
    checked = guard(board, probs, BETTER_LEVEL, judge)
    kept = checked[0] if checked else probs
    options = {m: p for m, p in kept.items() if m != exclude}
    return max(options, key=options.get) if options else None


class _Remembering:
    """Asks the real judge once per position during one review (answers are the same every time anyway)."""

    def __init__(self, judge: PositionJudge):
        self.judge = judge
        self.answers: dict[tuple[str, int], Evaluation | None] = {}

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        if (fen, depth) not in self.answers:
            self.answers[(fen, depth)] = self.judge.evaluate(fen, depth)
        return self.answers[(fen, depth)]

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        return self.judge.score_moves(fen, moves, depth)


def _percent(p: float) -> str:
    return t("fewer than 1%", "меньше 1%") if p < 0.005 else t(f"only {p:.0%}", f"только {p:.0%}")


def brilliant_sentence(sacrificed: str, maia_prob: float, elo: int) -> str:
    """The review's and the Style Report's words for a brilliant move."""
    share = _percent(maia_prob)
    return t(
        f"You offered your {sacrificed}, and it was the best move. Maia-2 thinks {share} of players "
        f"rated {bucket_label(elo)} would find it.",
        f"Ты жертвуешь {PIECES[sacrificed].acc}, и это лучший ход. По оценке Maia-2, его нашли бы {share} игроков "
        f"с рейтингом {bucket_label(elo)}.",
    )


def _highlight(board: chess.Board, ply: int, uci: str, rating: MoveRating, elo: int) -> Highlight:
    if rating.label == "brilliant":
        text = brilliant_sentence(rating.sacrificed, rating.maia_prob or 0, elo)
    else:
        text = t(
            f"The only good move: every other move would have cost you at least {GREAT_GAP:.0f} points of winning chances.",
            f"Единственный хороший ход: любой другой снизил бы твои шансы на победу минимум на {GREAT_GAP:.0f} "
            f"процентных пунктов.",
        )
    san = board.san(chess.Move.from_uci(uci))
    return Highlight(ply, ply // 2 + 1, board.fen(), uci, san, rating.label, rating.symbol, rating.win_before,
                     rating.win_after, text)


def highlights(moves: list[str], you: chess.Color, twin: Twin, maia: MoveModel, judge: PositionJudge,
               from_ply: int = 0) -> list[Highlight] | None:
    """Your brilliant and great moves from `from_ply` on, in game order. None if the engine isn't available."""
    board = chess.Board()
    boards = [board.copy()]
    for uci in moves:
        board.push_uci(uci)
        boards.append(board.copy())
    yours = {i for i in range(max(from_ply, 0), len(moves)) if boards[i].turn == you}
    ratings = rate_game(moves, judge, maia, twin.speed, {you: twin.rating, not you: twin.rating}, plies=yours)
    if ratings is None:
        return None
    return [_highlight(boards[i], i, moves[i], r, twin.rating)
            for i, r in enumerate(ratings) if r is not None and r.label in ("brilliant", "great")]


def review_game(
    moves: list[str], you: chess.Color, twin: Twin, maia: MoveModel, judge: PositionJudge, from_ply: int = 0
) -> Review:
    better_elo = twin.elo(BETTER_LEVEL)
    judge = _Remembering(judge)
    drops = score_game(moves, you, judge, twin.rating, from_ply)
    if drops is None:
        return Review("engine_failed", better_elo, [])
    moments: list[Moment] = []
    for d in drops:
        if len(moments) == MAX_MOMENTS:
            break
        board = chess.Board(d.fen)
        better = better_move(board, twin, maia, judge, exclude=d.uci)
        if better is None:
            continue
        after = board.copy(stack=False)
        after.push_uci(better)
        ev = _score(after, judge)
        if ev is None:
            return Review("engine_failed", better_elo, [])
        better_cp = -ev.cp
        if win_chances(better_cp, twin.rating) < win_chances(d.cp_after, twin.rating) + MIN_GAIN:
            continue
        kind, text = explain(board, d.uci, d.cp_before, d.cp_after, d.best_line, d.reply_line, twin.rating,
                             better, ev.pv)
        moments.append(Moment(
            ply=d.ply,
            move_number=d.ply // 2 + 1,
            fen=d.fen,
            played=MoveScore(d.uci, board.san(chess.Move.from_uci(d.uci)), d.cp_after, _win(d.cp_after, twin.rating)),
            better=MoveScore(better, board.san(chess.Move.from_uci(better)), better_cp, _win(better_cp, twin.rating)),
            cp_before=d.cp_before,
            win_before=_win(d.cp_before, twin.rating),
            drop=round(d.drop, 1),
            kind=kind,
            explanation=text,
        ))
    best = highlights(moves, you, twin, maia, judge, from_ply)
    if best is None:
        return Review("engine_failed", better_elo, [])
    return Review("ok", better_elo, moments, best)


def _legal(board: chess.Board, uci: str) -> chess.Move:
    move = chess.Move.from_uci(uci)  # ValueError if it isn't a move at all
    if move not in board.legal_moves:
        raise ValueError(t(f"{uci} isn't legal in this position.", f"Ход {uci} здесь невозможен."))
    return move


def try_move(fen: str, move: str, played: str, judge: PositionJudge, rating: int) -> TryResult | None:
    """Judge a "Try again" move in a moment's position (`rating`: yours). None if the engine isn't available.
    Raises ValueError for a bad position or an illegal move."""
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError(t("That isn't a valid position.", "Такой позиции не бывает."))
    tried, game_move = _legal(board, move), _legal(board, played)
    best = _score(board, judge)
    if best is None:
        return None

    def cp_after(m: chess.Move) -> int | None:
        b = board.copy(stack=False)
        b.push(m)
        ev = _score(b, judge)
        return None if ev is None else -ev.cp

    cp_tried, cp_played = cp_after(tried), cp_after(game_move)
    if cp_tried is None or cp_played is None:
        return None
    win_best, win_tried, win_played = (win_chances(cp, rating) for cp in (best.cp, cp_tried, cp_played))
    san = board.san(tried)
    if tried == game_move:
        verdict, message = "same", t("That's the move you played in the game. Try something else.",
                                     "Это ход из партии. Попробуй другой.")
    elif question_mark(board, tried, best.cp, cp_tried, rating) is None:
        verdict, message = "good", t(f"Good move! Your winning chances stay at {round(win_tried)}%.",
                                     f"Хороший ход! Твои шансы на победу остаются {round(win_tried)}%.")
    elif win_tried >= win_played + MIN_GAIN:
        verdict, message = "better", t(
            f"Better than {board.san(game_move)}: your winning chances are {round(win_tried)}% instead of "
            f"{round(win_played)}%. There's something even stronger.",
            f"Лучше, чем {board.san(game_move)}: твои шансы на победу {round(win_tried)}% вместо "
            f"{round(win_played)}%. Но есть ход ещё сильнее.",
        )
    else:
        verdict, message = "mistake", t(f"Still a mistake: your winning chances would drop to {round(win_tried)}%.",
                                        f"Это тоже ошибка: твои шансы на победу упали бы до {round(win_tried)}%.")
    return TryResult(san, verdict, round(win_best, 1), round(win_tried, 1), message)
