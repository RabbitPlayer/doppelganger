"""Move ratings: Brilliant !!, Great !, Best, Good, Inaccuracy ?!, Mistake ?, Blunder ??.

One set of rules for the after-game review, the Style Report and the live badges, so they always agree. Everything
is measured in winning chances at the player's rating (win_chances): the same slip costs a beginner less, because
beginners' games turn around more often.

- Blunder ?? / Mistake ? / Inaccuracy ?!: the move loses 20 / 10 / 5+ points of winning chances against best play
  (Chess.com's published limits).
- Never a mistake or blunder: a move of common opening theory, or a move in a game that was already decided (still
  5+ pawns ahead after it, or already 5+ pawns behind before it). At most an inaccuracy then, and in a decided
  game only for losing 10+ points.
- Best: within 2 points of the best move. Good: everything else without a question mark.
- Great !: a best move when every other move would lose 10+ points (the only good move), while the game is still
  open (within 8 pawns). Not for an obvious recapture or a position with one legal move.
- Brilliant !!: a best move that gives up material (sacrifice: at least 2 pawns' worth, e.g. a bishop for a pawn),
  when Maia-2 thinks fewer than 15% of players at that rating would play it, the position wasn't already won
  (under +8) and the player isn't losing after it (-1.1 or better).

Stockfish only judges here. Maia-2's probability says how surprising a move is for a human.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import chess

from .judge import MATE_SCORE, Evaluation
from .maia import MoveModel
from .player import VALUES, win_chances

RATING_DEPTH = 12  # Stockfish depth for every rated position (the after-game review uses the same)
SCORE_CACHE_SIZE = 20_000  # positions remembered for all players (~20 MB)

THEORY_FILE = Path(__file__).with_name("theory.txt")  # made by scripts/build_theory.py

INACCURACY, MISTAKE, BLUNDER = 5.0, 10.0, 20.0
DECIDED = 500  # centipawns: a game this far from equal is already won or lost
BEST_WITHIN = 2.0
GREAT_GAP = 10.0  # the second-best move is this much worse
OPEN_GAME = 800  # centipawns: Great only while the game is still open, not won or lost anyway
BRILLIANT_MAX_PROB = 0.15  # Maia-2: fewer than this share of players at your rating would play it
BRILLIANT_MIN_AFTER = -110  # centipawns after the move: not when you're losing anyway
SACRIFICE_MIN = 2  # pawns' worth given up

class PositionJudge(Protocol):
    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        """Score (centipawns for the side to move), best line and second-best score; None without an engine."""
        ...


SYMBOLS = {"brilliant": "!!", "great": "!", "best": "", "good": "", "inaccuracy": "?!", "mistake": "?", "blunder": "??"}


@dataclass
class MoveRating:
    label: str  # brilliant / great / best / good / inaccuracy / mistake / blunder
    symbol: str  # "!!", "!", "", "", "?!", "?", "??"
    drop: float  # points of winning chances lost against best play
    win_before: float  # mover's winning chances with best play (0-100)
    win_after: float  # mover's winning chances after the move
    sacrificed: str | None = None  # brilliant: the piece given up ("bishop")
    maia_prob: float | None = None  # brilliant: Maia-2's chance for this move at the mover's rating


class ScoreCache:
    """Remembers the engine's score of each position (and depth) for every player: each analysis starts with a fresh
    engine memory, so the same question always gets the same answer. The live badges and then the after-game review of
    the same game ask about the same positions, so the review is quick. The +100 / +200 safety check's questions pass
    straight through. A stopped engine's "no answer" isn't remembered (it restarts on the next question)."""

    def __init__(self, judge: PositionJudge, size: int = SCORE_CACHE_SIZE):
        self.judge = judge
        self.size = size
        self._answers: OrderedDict[tuple[str, int], Evaluation] = OrderedDict()
        self._lock = threading.Lock()

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        key = (fen, depth)
        with self._lock:
            if key in self._answers:
                self._answers.move_to_end(key)
                return self._answers[key]
        answer = self.judge.evaluate(fen, depth)  # outside the lock: other players needn't wait for this one
        if answer is not None:
            with self._lock:
                self._answers[key] = answer
                self._answers.move_to_end(key)
                while len(self._answers) > self.size:
                    self._answers.popitem(last=False)
        return answer

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        return self.judge.score_moves(fen, moves, depth)


def _risks(position: chess.Board, me: chess.Color) -> dict[chess.Square, tuple[int, chess.PieceType]]:
    """With the other side to move: what each of my pieces would cost me if taken (free, or by a cheaper piece)."""
    risks: dict[chess.Square, tuple[int, chess.PieceType]] = {}
    for capture in position.legal_moves:
        piece = position.piece_at(capture.to_square)
        if piece is None or piece.color != me or piece.piece_type == chess.KING:
            continue
        value, by = VALUES[piece.piece_type], VALUES[position.piece_type_at(capture.from_square)]
        defended = any(True for _ in position.attackers(me, capture.to_square))
        loss = value if not defended else max(0, value - by)
        if loss > risks.get(capture.to_square, (-1, 0))[0]:
            risks[capture.to_square] = (loss, piece.piece_type)
    return risks


def sacrifice(board: chess.Board, move: chess.Move) -> tuple[int, chess.Square] | None:
    """(piece type, square) of the most material this move gives up, if that's at least SACRIFICE_MIN pawns more than
    it takes: one of the mover's pieces can now be taken for free, or by a cheaper piece. Only new risk counts: a piece
    that was already attacked before the move (and the moved piece, compared with where it stood) isn't given up by
    this move. None otherwise (also when the move mates). A quick rule, no engine: it looks one capture ahead."""
    me = board.turn
    taken = board.piece_at(move.to_square)
    gained = VALUES[taken.piece_type] if taken else (1 if board.is_en_passant(move) else 0)
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return None
    already = board.copy(stack=False)  # the position before the move, as if it were the other side's turn
    already.turn, already.ep_square = not me, None
    before = _risks(already, me)
    worst, at = 0, None
    for square, (loss, piece_type) in _risks(after, me).items():
        origin = move.from_square if square == move.to_square else square
        new = loss - before.get(origin, (0, 0))[0]
        if new > worst:
            worst, at = new, (piece_type, square)
    return at if at and worst - gained >= SACRIFICE_MIN else None


def _obvious_recapture(board: chess.Board, move: chess.Move) -> bool:
    last = board.peek() if board.move_stack else None
    return bool(last and board.is_capture(move) and move.to_square == last.to_square)


@lru_cache(maxsize=1)
def _theory() -> frozenset[str]:
    lines = THEORY_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(line for line in lines if line and not line.startswith("#"))


def is_theory(board: chess.Board, move: chess.Move) -> bool:
    """Does this move lead to a position of common opening theory (a named opening or a step towards one)?"""
    after = board.copy(stack=False)
    after.push(move)
    return after.epd() in _theory()


def question_mark(board: chess.Board, move: chess.Move, cp_before: int, cp_after: int, rating: int) -> str | None:
    """"inaccuracy", "mistake" or "blunder", or None for a move without a question mark. The live badges, the review's
    moments and its "Try again" all ask here. Scores from the mover's view; `rating`: the mover's."""
    drop = win_chances(cp_before, rating) - win_chances(cp_after, rating)
    if cp_after >= DECIDED or cp_before <= -DECIDED:
        return "inaccuracy" if drop >= MISTAKE else None
    if drop < INACCURACY:
        return None
    if drop < MISTAKE or is_theory(board, move):
        return "inaccuracy"
    return "blunder" if drop >= BLUNDER else "mistake"


def rate_move(
    board: chess.Board, move: chess.Move, before: Evaluation, after_cp: int, rating: int,
    maia_prob: float | None = None,
) -> MoveRating:
    """Rate one move. `before`: the position before it (side to move = the mover), with the second-best score;
    `after_cp`: the score after the move from the mover's view; `rating`: the mover's; `maia_prob`: Maia-2's chance
    for this move at that rating (only needed for Brilliant)."""
    win_before, win_after = win_chances(before.cp, rating), win_chances(after_cp, rating)
    drop = max(0.0, win_before - win_after)

    def rated(label: str, sacrificed: str | None = None) -> MoveRating:
        return MoveRating(label, SYMBOLS[label], round(drop, 1), round(win_before, 1), round(win_after, 1), sacrificed,
                          maia_prob if sacrificed else None)

    bad = question_mark(board, move, before.cp, after_cp, rating)
    if bad:
        return rated(bad)
    if drop >= BEST_WITHIN:
        return rated("good")
    if (maia_prob is not None and maia_prob < BRILLIANT_MAX_PROB and before.cp < OPEN_GAME
            and after_cp >= BRILLIANT_MIN_AFTER):
        given = sacrifice(board, move)
        if given:
            return rated("brilliant", chess.piece_name(given[0]))
    only_move = before.second_cp is not None and win_before - win_chances(before.second_cp, rating) >= GREAT_GAP
    still_open = abs(before.cp) < OPEN_GAME
    if only_move and still_open and board.legal_moves.count() > 1 and not _obvious_recapture(board, move):
        return rated("great")
    return rated("best")


def score_position(board: chess.Board, judge: PositionJudge) -> Evaluation | None:
    """Like judge.evaluate at RATING_DEPTH, but a finished game needs no engine: checkmate = mate, any draw = 0.
    Only draws that actually end the game on the website count (threefold repetition, 50 moves), not ones a
    player could merely claim with their next move."""
    if board.is_checkmate():
        return Evaluation(-MATE_SCORE, [])
    if board.is_game_over() or board.is_repetition(3) or board.is_fifty_moves():
        return Evaluation(0, [])
    return judge.evaluate(board.fen(), RATING_DEPTH)


def rate_game(
    moves: list[str], judge: PositionJudge, maia: MoveModel, speed: str, elos: dict[bool, int],
    plies: set[int] | None = None,
) -> list[MoveRating | None] | None:
    """A rating for each move (UCI, from the start) in `plies` (default: all; others None). `elos`: each colour's
    rating, for the winning chances and Maia-2's "how surprising" (asked only about sacrifices). None if the engine isn't available."""
    boards = [chess.Board()]
    for uci in moves:
        board = boards[-1].copy()
        board.push_uci(uci)
        boards.append(board)
    wanted = set(range(len(moves))) if plies is None else {i for i in plies if 0 <= i < len(moves)}
    evals: dict[int, Evaluation] = {}
    for i in sorted({j for i in wanted for j in (i, i + 1)}):
        ev = score_position(boards[i], judge)
        if ev is None:
            return None
        evals[i] = ev
    ratings: list[MoveRating | None] = [None] * len(moves)
    for i in sorted(wanted):
        board, move = boards[i], chess.Move.from_uci(moves[i])
        prob = None
        if sacrifice(board, move):
            me = board.turn
            probs = maia.move_probs(board.fen(), elos[me], elos[not me], speed)
            prob = probs.get(moves[i], 0.0)
        ratings[i] = rate_move(board, move, evals[i], -evals[i + 1].cp, elos[board.turn], prob)
    return ratings
