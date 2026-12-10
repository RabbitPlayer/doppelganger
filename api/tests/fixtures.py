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
