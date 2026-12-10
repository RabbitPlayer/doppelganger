"""Made-up games for tests. No real player data lives in the repo."""

from __future__ import annotations

import chess

from app.importers import Game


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

    def __init__(self, probs: dict[str, float] | None = None):
        self.probs = probs  # fixed answer; None = every legal move equally likely
        self.calls: list[tuple[str, int, int, str]] = []

    def move_probs(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> dict[str, float]:
        self.calls.append((fen, elo_self, elo_oppo, speed))
        if self.probs is not None:
            return dict(self.probs)
        legal = [m.uci() for m in chess.Board(fen).legal_moves]
        return {m: 1 / len(legal) for m in legal}

    def move_probs_many(self, items: list[tuple[str, int, int]], speed: str) -> list[dict[str, float]]:
        return [self.move_probs(fen, a, b, speed) for fen, a, b in items]


class FakeJudge:
    """Stands in for Stockfish in tests: fixed scores (centipawns for the side to move), and remembers
    which moves it was asked about. Moves without a score count as 0 (an equal position)."""

    def __init__(self, scores: dict[str, int] | None = None):
        self.scores = scores or {}
        self.calls: list[list[str]] = []

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        self.calls.append(list(moves))
        return {m: self.scores.get(m, 0) for m in moves}
