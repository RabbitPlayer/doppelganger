"""The review of the friend's game with real Stockfish (skipped if the engine isn't downloaded).
Maia-2 is faked, so the result doesn't depend on anyone's rating."""

import time

import chess
import pytest

from app.twin.book import build_book
from app.twin.judge import StockfishJudge
from app.twin.player import Twin
from app.twin.review import review_game, score_game

from .fixtures import REVIEW_GAME, FakeMaia, fen_after, game, uci_moves

judge = StockfishJudge()
pytestmark = [pytest.mark.stockfish, pytest.mark.skipif(not judge.available, reason="Stockfish not in api/engines/")]
MOVES = uci_moves(REVIEW_GAME)


@pytest.fixture(autouse=True, scope="module")
def stop_engine():
    yield
    judge.close()  # a running engine keeps Python from exiting


def test_friend_game_worst_moves():
    drops = score_game(MOVES, chess.WHITE, judge)
    assert drops[0].ply == 94  # 48.Rh7
    assert {d.ply for d in drops[1:3]} == {22, 14}  # 12.Bb5+ and 8.e5: about 32 points each, so either order


def test_friend_game_review_finds_48_rh7():
    twin = Twin(speed="blitz", rating=1800, book=build_book([game("e4 e5")], "blitz"))
    maia = FakeMaia(by_fen={fen_after(REVIEW_GAME[:94]): {"c5b6": 1.0}})
    start = time.perf_counter()
    review = review_game(MOVES, chess.WHITE, twin, maia, judge)
    assert time.perf_counter() - start < 10
    first = review.moments[0]
    assert (first.ply, first.move_number, first.played.san, first.better.san) == (94, 48, "Rh7", "cxb6")
    assert first.kind == "hanging_moved" and "rook on h7" in first.explanation
    assert len(review.moments) <= 3
