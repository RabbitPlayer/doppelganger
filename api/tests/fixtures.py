"""Made-up games for tests. No real player data lives in the repo."""

from __future__ import annotations

import chess

from app.importers import Game
from app.twin.judge import Evaluation

# A real game played against a twin (moves only, no names). White = the player, who was winning and
# lost after 48.Rh7?? (...bxc5+ and ...Nxh7). The first test case for the after-game review.
REVIEW_GAME = """e4 d5 f3 dxe4 fxe4 Qd7 h3 Qe6 Bd3 Qg6 Qf3 Qc6 Nc3 Nf6 e5 Qxf3 Nxf3 Nh5 Ng5 f6 exf6 exf6 Bb5+ c6
a4 cxb5 Nge4 f5 Nf2 b4 Nd5 Na6 g4 Ng3 Rg1 Ne4 Nxe4 fxe4 c3 bxc3 dxc3 Bd6 Bf4 Bxf4 Nxf4 Rf8 Rf1 Nc5 Kd2 e3+
Kxe3 Nb3 Rad1 g5 Nd5 Rxf1 Rxf1 Be6 Nc7+ Ke7 Nxa8 Na5 b4 Nc4+ Kd4 Nb2 a5 Bc4 Re1+ Kd8 Re5 Bf1 Rxg5 Bxh3 Rg7
Kc8 Nc7 Na4 b5 h6 g5 b6 a6 hxg5 Nd5 g4 c4 Nc5 Nf4 Nd7 Nxh3 Nf6 c5 gxh3 Rh7 bxc5+ Ke5 Nxh7 Kd5 h2 Kxc5 h1=Q
b6 Qh5+ Kc6 axb6 a7 Qe8+ Kxb6 Qe4 Ka6 Qb7+ Ka5 Qxa7+ Kb5 Qb7+ Ka4 Kc7 Ka5 Kc6 Ka4 Kc5 Ka5 Qb5#""".split()


def uci_moves(sans: list[str]) -> list[str]:
    """SAN moves from the starting position -> UCI."""
    board = chess.Board()
    out = []
    for san in sans:
        move = board.push_san(san)
        out.append(move.uci())
    return out


def game(
    moves: str,
    *,
    color: str = "white",
    speed: str = "blitz",
    score: float = 1.0,
    rating: int | None = 1500,
    opp_rating: int | None = 1500,
    played_at: int = 1_700_000_000,
    opening: str = "Test Opening",
    ended_by: str = "resign",
    game_id: str | None = None,
) -> Game:
    """A Game from space-separated SAN moves, e.g. game("e4 e5 Nf3 Nc6"). Checks the moves are legal."""
    sans = moves.split()
    board = chess.Board()
    for san in sans:
        board.push_san(san)  # raises if a test game has an illegal move
    return Game(
        platform="lichess",
        id=game_id or f"g{played_at}{color}{len(sans)}",
        url="https://example.org/game",
        played_at=played_at,
        speed=speed,
        rated=True,
        my_color=color,
        my_rating=rating,
        opp_rating=opp_rating,
        opp_name="opponent",
        score=score,
        ended_by=ended_by,
        eco="C00",
        opening=opening,
        moves=sans,
    )


class FakeMaia:
    """Stands in for Maia-2 in tests: same answers every time, and remembers what it was asked."""

    def __init__(self, probs: dict[str, float] | None = None, by_fen: dict[str, dict[str, float]] | None = None,
                 win: float = 0.5):
        self.probs = probs  # fixed answer; None = every legal move equally likely
        self.win = win  # win_chance's fixed answer for the side to move
        self.by_fen = by_fen or {}  # answers for particular positions (win over `probs`)
        self.calls: list[tuple[str, int, int, str]] = []

    def move_probs(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> dict[str, float]:
        self.calls.append((fen, elo_self, elo_oppo, speed))
        if fen in self.by_fen:
            return dict(self.by_fen[fen])
        if self.probs is not None:
            return dict(self.probs)
        legal = [m.uci() for m in chess.Board(fen).legal_moves]
        return {m: 1 / len(legal) for m in legal}

    def move_probs_many(self, items: list[tuple[str, int, int]], speed: str) -> list[dict[str, float]]:
        return [self.move_probs(fen, a, b, speed) for fen, a, b in items]

    def win_chance(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> float:
        return self.win


class FakeJudge:
    """Stands in for Stockfish in tests: fixed scores (centipawns for the side to move), and remembers
    which moves it was asked about. Moves without a score count as 0 (an equal position)."""

    def __init__(self, scores: dict[str, int] | None = None):
        self.scores = scores or {}
        self.calls: list[list[str]] = []

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        self.calls.append(list(moves))
        return {m: self.scores.get(m, 0) for m in moves}


class ScriptedJudge:
    """Stands in for Stockfish in review tests: a fixed score (centipawns for the side to move) and line for
    some positions, 0 and no line for the rest. Remembers which positions it was asked about."""

    def __init__(self, cps: dict[str, int] | None = None, lines: dict[str, list[str]] | None = None,
                 seconds: dict[str, int] | None = None):
        self.cps = cps or {}
        self.lines = lines or {}
        self.seconds = seconds or {}  # the second-best move's score for some positions
        self.asked: list[str] = []

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        self.asked.append(fen)
        return Evaluation(self.cps.get(fen, 0), list(self.lines.get(fen, [])), self.seconds.get(fen))

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        scores = {}
        for uci in moves:
            board = chess.Board(fen)
            board.push_uci(uci)
            scores[uci] = -self.cps.get(board.fen(), 0)
        return scores


def fen_after(sans: list[str]) -> str:
    """The position after these SAN moves from the start."""
    board = chess.Board()
    for san in sans:
        board.push_san(san)
    return board.fen()
