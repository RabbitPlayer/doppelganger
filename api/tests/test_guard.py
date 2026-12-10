"""The safety check for Twin +100 / +200: Stockfish judges Maia-2's top candidate moves and the twin
skips blunders (+100) or mistakes and blunders (+200). Twin itself is never checked."""

import random
from collections import Counter

import chess
import pytest

from app.twin.book import build_book
from app.twin.player import Twin, choose_move, win_pct

from .fixtures import FakeJudge, FakeMaia, game


def out_of_book():
    """A twin whose book never reaches this position (1. d4 as Black), at rating 1600."""
    twin = Twin(speed="blitz", rating=1600, book=build_book([game("e4 e5")], "blitz"))
    board = chess.Board()
    board.push_san("d4")
    return twin, board


# Maia's ideas for Black after 1. d4, most likely first.
PROBS = {"d7d5": 0.40, "g8f6": 0.25, "e7e6": 0.15, "c7c5": 0.10, "f7f5": 0.06, "b7b5": 0.04}


def test_winning_chances_scale():
    assert win_pct(0) == pytest.approx(50)
    assert win_pct(300) == pytest.approx(75.1, abs=0.2)  # 3 pawns up: about 3 in 4
    assert win_pct(100_000) == pytest.approx(100, abs=0.01)  # mate
    assert win_pct(-100_000) == pytest.approx(0, abs=0.01)


def test_twin_level_is_never_checked():
    twin, board = out_of_book()
    judge = FakeJudge({"d7d5": -900})
    picks = Counter(choose_move(board, twin, "twin", FakeMaia(PROBS), random.Random(i), judge=judge).uci for i in range(300))
    assert judge.calls == []
    assert picks["d7d5"] > 0  # Twin still plays the "blunder": that's you, mistakes included


def test_twin_level_picks_exactly_as_without_a_judge():
    twin, board = out_of_book()
    with_judge = [choose_move(board, twin, "twin", FakeMaia(PROBS), random.Random(i), judge=FakeJudge()).uci for i in range(50)]
    without = [choose_move(board, twin, "twin", FakeMaia(PROBS), random.Random(i)).uci for i in range(50)]
    assert with_judge == without


def test_only_the_top_5_candidates_are_checked():
    twin, board = out_of_book()
    judge = FakeJudge()
    choose_move(board, twin, "plus100", FakeMaia(PROBS), random.Random(0), judge=judge)
    assert judge.calls == [["d7d5", "g8f6", "e7e6", "c7c5", "f7f5"]]


def test_plus100_skips_blunders_but_keeps_mistakes():
    twin, board = out_of_book()
    # Best idea 0; d7d5 loses a piece (blunder); g8f6 is a smaller mistake (about 11 points of winning chances).
    judge = FakeJudge({"d7d5": -350, "g8f6": -120})
    picks = Counter(choose_move(board, twin, "plus100", FakeMaia(PROBS), random.Random(i), judge=judge).uci for i in range(2000))
    assert picks["d7d5"] == 0
    assert picks["g8f6"] > 0
    assert set(picks) <= {"g8f6", "e7e6", "c7c5", "f7f5"}


def test_plus200_also_skips_mistakes():
    twin, board = out_of_book()
    judge = FakeJudge({"d7d5": -350, "g8f6": -120, "e7e6": -40})
    picks = Counter(choose_move(board, twin, "plus200", FakeMaia(PROBS), random.Random(i), judge=judge).uci for i in range(2000))
    assert picks["d7d5"] == picks["g8f6"] == 0
    assert picks["e7e6"] > 0  # a small inaccuracy is still human
    # The kept moves follow Maia's probabilities: e6 (15%) more often than f5 (6%).
    assert picks["e7e6"] > picks["c7c5"] > picks["f7f5"]


def test_skipped_moves_are_explained():
    twin, board = out_of_book()
    judge = FakeJudge({"d7d5": -350, "g8f6": -350})
    choice = choose_move(board, twin, "plus100", FakeMaia(PROBS), random.Random(0), judge=judge)
    assert choice.skipped == 2
    assert "skipped 2 of Maia-2's top 5 moves" in choice.detail
    quiet = choose_move(board, twin, "plus100", FakeMaia(PROBS), random.Random(0), judge=FakeJudge())
    assert quiet.skipped == 0 and "skipped" not in quiet.detail


def test_when_only_unlikely_moves_survive_play_the_likeliest():
    twin, board = out_of_book()
    probs = {"d7d5": 0.97, "g8f6": 0.015, "e7e6": 0.01, "c7c5": 0.005}
    judge = FakeJudge({"d7d5": -900, "g8f6": -10, "e7e6": 0})
    picks = {choose_move(board, twin, "plus200", FakeMaia(probs), random.Random(i), judge=judge).uci for i in range(50)}
    assert picks == {"g8f6"}  # the likeliest move that isn't a blunder or mistake


def test_book_moves_are_not_checked():
    twin = Twin(speed="blitz", rating=1600, book=build_book([game("e4 e5")], "blitz"))
    judge = FakeJudge({"e2e4": -900})
    choice = choose_move(chess.Board(), twin, "plus200", FakeMaia(), random.Random(0), judge=judge)
    assert choice.source == "book" and judge.calls == []


def test_without_an_engine_the_levels_still_play():
    twin, board = out_of_book()

    class Broken(FakeJudge):
        def score_moves(self, fen, moves, depth):
            return None  # engine missing or crashed

    for judge in (None, Broken()):
        choice = choose_move(board, twin, "plus200", FakeMaia(PROBS), random.Random(0), judge=judge)
        assert choice.uci in PROBS and choice.skipped == 0
