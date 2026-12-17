import random
from collections import Counter

import chess
import pytest

from app.report import current_ratings
from app.twin.book import build_book
from app.twin.player import GameOver, Twin, choose_move, level_info, make_twin, rating_for, sample_maia

from .fixtures import FakeMaia, game


def twin_from(games, speed="blitz", rating=1600):
    return Twin(speed=speed, rating=rating, book=build_book(games, speed))


def test_current_rating_is_from_the_newest_rated_game():
    games = [
        game("e4", speed="blitz", rating=1500, played_at=1),
        game("e4", speed="blitz", rating=1550, played_at=3),
        game("e4", speed="bullet", rating=1400, played_at=2),
    ]
    assert current_ratings(games) == {"blitz": 1550, "bullet": 1400}
    assert rating_for(games, "blitz") == 1550
    assert rating_for(games, "rapid") == 1550  # no rapid games: newest rating of any kind
    assert rating_for([], "blitz") == 1500


def test_book_moves_are_picked_by_how_often_you_played_them():
    games = [game("e4 e5", played_at=i) for i in range(3)] + [game("d4 d5", played_at=10)]
    twin, maia, rng = twin_from(games), FakeMaia(), random.Random(1)
    picks = Counter(choose_move(chess.Board(), twin, "twin", maia, rng).uci for _ in range(4000))
    assert picks["e2e4"] / 4000 == pytest.approx(0.75, abs=0.03)
    assert set(picks) == {"e2e4", "d2d4"}
    assert maia.calls == []  # in the book, Maia isn't asked


def test_book_choice_explains_itself():
    twin = twin_from([game("e4 e5", played_at=i) for i in range(3)])
    choice = choose_move(chess.Board(), twin, "twin", FakeMaia(), random.Random(0))
    assert (choice.uci, choice.san, choice.source) == ("e2e4", "e4", "book")
    assert (choice.times_played, choice.times_total) == (3, 3)
    assert choice.detail == "You played this 3 times in this position (out of 3)."


def test_after_the_book_maia_plays_at_the_level_rating():
    twin = twin_from([game("e4 e5")], rating=1600)
    board = chess.Board()
    board.push_san("d4")  # you never had this position as Black
    maia = FakeMaia({"d7d5": 0.6, "g8f6": 0.4})
    choice = choose_move(board, twin, "plus100", maia, random.Random(0))
    assert choice.source == "maia" and choice.uci in {"d7d5", "g8f6"}
    fen, elo_self, elo_oppo, speed = maia.calls[0]
    assert (elo_self, elo_oppo, speed) == (1700, 1600, "blitz")
    assert fen == board.fen()
    assert "1700–1799" in choice.detail


def test_maia_moves_follow_its_probabilities_but_skip_very_unlikely_ones():
    probs = {"e2e4": 0.70, "d2d4": 0.25, "g1f3": 0.04, "a2a3": 0.01}
    rng = random.Random(7)
    picks = Counter(sample_maia(probs, rng) for _ in range(5000))
    assert picks["a2a3"] == 0
    assert picks["e2e4"] / 5000 == pytest.approx(0.70 / 0.99, abs=0.03)
    assert picks["g1f3"] > 0


def test_when_every_move_is_unlikely_it_still_moves():
    probs = {f"m{i}": 0.01 for i in range(100)}
    assert sample_maia(probs, random.Random(0)) in probs


def test_same_seed_same_game():
    twin = twin_from([game("e4 e5"), game("d4 d5")])
    a = [choose_move(chess.Board(), twin, "twin", FakeMaia(), random.Random(42)).uci for _ in range(5)]
    b = [choose_move(chess.Board(), twin, "twin", FakeMaia(), random.Random(42)).uci for _ in range(5)]
    assert a == b


def test_levels_and_when_maia_cannot_tell_them_apart():
    mid = level_info(1593)
    assert [(lv["name"], lv["elo"], lv["same_as"]) for lv in mid] == [
        ("Twin", 1593, None),
        ("Twin +100", 1693, None),
        ("Twin +200", 1793, None),
    ]
    beginner = level_info(650, engine=False)  # with Stockfish they differ: see test_beginner.py
    assert [lv["same_as"] for lv in beginner] == [None, "twin", "twin"]
    assert beginner[0]["maia_group"] == "under 1100"
    strong = level_info(1950)
    assert [lv["same_as"] for lv in strong] == [None, None, "plus100"]


def test_no_move_when_the_game_is_over():
    mated = chess.Board()
    for san in "f3 e5 g4 Qh4#".split():
        mated.push_san(san)
    with pytest.raises(GameOver):
        choose_move(mated, twin_from([]), "twin", FakeMaia(), random.Random(0))


def test_unknown_level_is_rejected():
    with pytest.raises(ValueError):
        choose_move(chess.Board(), twin_from([]), "plus500", FakeMaia(), random.Random(0))


def test_make_twin_uses_rating_and_book_for_the_time_control():
    games = [game("e4 e5", speed="blitz", rating=1700, played_at=i) for i in range(25)]
    twin = make_twin(games, "blitz")
    assert twin.rating == 1700 and twin.book.games == 25 and not twin.book.all_speeds
