"""The after-game review: "3 moments where your better twin played differently".

1. Stockfish scores every position of the finished game once (it only judges).
2. For each of your moves: how many points of winning chances it lost compared with the best play.
3. For the biggest drops, Twin +200 (Maia-2 at your rating +200, with the +200 safety check) picks the
   move it would most likely play. A drop becomes a moment only if that move is different from yours and
   at least 5 points better. At most 3 moments, biggest first.
4. explain.py writes one plain sentence for each.

Also judges a "Try again" move on a moment's position (good / better / still a mistake / same move).
Stockfish never supplies the move shown as better: Maia-2 does.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import chess

from .explain import explain
from .judge import MATE_SCORE, Evaluation
from .maia import MoveModel
from .player import MoveJudge, Twin, guard, win_pct

REVIEW_DEPTH = 12
MIN_DROP = 5.0  # points of winning chances: Lichess calls a drop of 5+ an inaccuracy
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
class Review:
    status: str  # "ok", "no_engine" (Stockfish isn't installed on the server) or "engine_failed" (it stopped)
    better_elo: int  # Twin +200's rating
    moments: list[Moment]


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
    best_line: list[str]
    reply_line: list[str]


def _win(cp: int) -> float:
    return round(win_pct(cp), 1)


def _score(board: chess.Board, judge: PositionJudge) -> Evaluation | None:
    """Like judge.evaluate, but a finished game needs no engine: checkmate = mate, any draw = 0.
    Only draws that actually end the game on the website count (threefold repetition, 50 moves), not ones a
    player could merely claim with their next move."""
    if board.is_checkmate():
        return Evaluation(-MATE_SCORE, [])
    if board.is_game_over() or board.is_repetition(3) or board.is_fifty_moves():
        return Evaluation(0, [])
    return judge.evaluate(board.fen(), REVIEW_DEPTH)


def score_game(moves: list[str], you: chess.Color, judge: PositionJudge, from_ply: int = 0) -> list[Drop] | None:
    """Your moves (from `from_ply` on) that lost at least MIN_DROP points, biggest first.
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
        drop = win_pct(cp_before) - win_pct(cp_after)
        if drop >= MIN_DROP:
            drops.append(Drop(i, boards[i].fen(), moves[i], cp_before, cp_after, drop, evals[i].pv, evals[i + 1].pv))
    drops.sort(key=lambda d: d.drop, reverse=True)
    return drops


def better_move(board: chess.Board, twin: Twin, maia: MoveModel, judge: PositionJudge, exclude: str) -> str | None:
    """The move Twin +200 would most likely play here (after its safety check), other than `exclude`."""
    probs = maia.move_probs(board.fen(), twin.elo(BETTER_LEVEL), twin.rating, twin.speed)
    checked = guard(board, probs, BETTER_LEVEL, judge)
    kept = checked[0] if checked else probs
    options = {m: p for m, p in kept.items() if m != exclude}
    return max(options, key=options.get) if options else None


def review_game(
    moves: list[str], you: chess.Color, twin: Twin, maia: MoveModel, judge: PositionJudge, from_ply: int = 0
) -> Review:
    better_elo = twin.elo(BETTER_LEVEL)
    drops = score_game(moves, you, judge, from_ply)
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
        if win_pct(better_cp) < win_pct(d.cp_after) + MIN_GAIN:
            continue
        kind, text = explain(board, d.uci, d.cp_before, d.cp_after, d.best_line, d.reply_line, better, ev.pv)
        moments.append(Moment(
            ply=d.ply,
            move_number=d.ply // 2 + 1,
            fen=d.fen,
            played=MoveScore(d.uci, board.san(chess.Move.from_uci(d.uci)), d.cp_after, _win(d.cp_after)),
            better=MoveScore(better, board.san(chess.Move.from_uci(better)), better_cp, _win(better_cp)),
            cp_before=d.cp_before,
            win_before=_win(d.cp_before),
            drop=round(d.drop, 1),
            kind=kind,
            explanation=text,
        ))
    return Review("ok", better_elo, moments)


def _legal(board: chess.Board, uci: str) -> chess.Move:
    move = chess.Move.from_uci(uci)  # ValueError if it isn't a move at all
    if move not in board.legal_moves:
        raise ValueError(f"{uci} isn't legal in this position.")
    return move


def try_move(fen: str, move: str, played: str, judge: PositionJudge) -> TryResult | None:
    """Judge a "Try again" move in a moment's position. None if the engine isn't available.
    Raises ValueError for a bad position or an illegal move."""
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("That isn't a valid position.")
    tried, game_move = _legal(board, move), _legal(board, played)
    best = _score(board, judge)
    if best is None:
        return None

    def win_after(m: chess.Move) -> float | None:
        b = board.copy(stack=False)
        b.push(m)
        ev = _score(b, judge)
        return None if ev is None else win_pct(-ev.cp)

    win_best, win_tried, win_played = win_pct(best.cp), win_after(tried), win_after(game_move)
    if win_tried is None or win_played is None:
        return None
    san = board.san(tried)
    if tried == game_move:
        verdict, message = "same", "That's the move you played in the game. Try something else."
    elif win_best - win_tried < MIN_DROP:
        verdict, message = "good", f"Good move! Your winning chances stay at {round(win_tried)}%."
    elif win_tried >= win_played + MIN_GAIN:
        verdict, message = "better", (
            f"Better than {board.san(game_move)}: your winning chances are {round(win_tried)}% instead of "
            f"{round(win_played)}%. There's something even stronger."
        )
    else:
        verdict, message = "mistake", f"Still a mistake: your winning chances would drop to {round(win_tried)}%."
    return TryResult(san, verdict, round(win_best, 1), round(win_tried, 1), message)
