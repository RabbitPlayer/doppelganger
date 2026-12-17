"""Low ratings: Maia-2 has one group for everyone under 1100, so a 220-rated twin played like a ~1000 player (user
feedback). Below 1100 the twin now plays one of Maia-2's weaker ideas on purpose, more often the lower the rating.
Stockfish only labels which of Maia-2's ideas are weaker; the move always comes from Maia-2's list."""

import random
from collections import Counter

import chess
import pytest

from app.twin.book import build_book
from app.twin.player import BEGINNER_BELOW, Twin, beginner_chance, choose_move, level_info

from .fixtures import FakeJudge, FakeMaia, game

DRAWS = 3000
PROBS = {"g1f3": 0.6, "b1c3": 0.3, "f2f3": 0.1}  # Maia-2's ideas; f3 is the weak one
SCORES = {"g1f3": 40, "b1c3": 30, "f2f3": -400}  # Stockfish: f3 loses a lot of winning chances


def twin(rating):
    return Twin(speed="blitz", rating=rating, book=build_book([game("e4 e5")], "blitz"))  # book: only 1.e4


def after_e4_e5():
    board = chess.Board()
    board.push_san("e4")
    board.push_san("e5")
    return board  # out of the book: Maia-2 picks


def share(rating, move, level="twin", judge=None, probs=PROBS):
    rng, maia = random.Random(5), FakeMaia(probs)
    judge = FakeJudge(SCORES) if judge is None else judge
    picks = Counter(choose_move(after_e4_e5(), twin(rating), level, maia, rng, judge=judge).uci for _ in range(DRAWS))
    return picks[move] / DRAWS


def test_no_mistakes_on_purpose_where_maia_already_plays_like_the_player():
    # Calibration (scripts/low_rating_check.py): Maia-2's under-1100 group already makes as many mistakes as
    # Chess.com players rated ~750-1100, so only lower ratings get mistakes on purpose.
    assert BEGINNER_BELOW <= 1100
    assert beginner_chance(BEGINNER_BELOW) == 0 and beginner_chance(1050) == 0 and beginner_chance(1600) == 0


def test_the_lower_the_rating_the_more_often():
    chances = [beginner_chance(r) for r in (BEGINNER_BELOW - 50, 600, 400, 200, 100)]
    assert chances == sorted(chances) and len(set(chances)) == 5 and chances[0] > 0 and chances[-1] < 0.5


def test_a_low_rated_twin_plays_maias_weaker_idea_more_often():
    p = beginner_chance(220)
    assert share(220, "f2f3") == pytest.approx((1 - p) * 0.1 + p, abs=0.03)
    assert share(1600, "f2f3") == pytest.approx(0.1, abs=0.02)  # from 1100 up: unchanged


def test_without_stockfish_nothing_changes():
    rng, maia = random.Random(5), FakeMaia(PROBS)
    picks = Counter(choose_move(after_e4_e5(), twin(220), "twin", maia, rng).uci for _ in range(DRAWS))
    assert picks["f2f3"] / DRAWS == pytest.approx(0.1, abs=0.02)


def test_stockfish_is_only_asked_when_a_mistake_is_due():
    judge = FakeJudge(SCORES)
    share(1600, "f2f3", judge=judge)
    assert judge.calls == []
    judge = FakeJudge(SCORES)
    share(220, "f2f3", judge=judge)
    assert 0 < len(judge.calls) < DRAWS


def test_when_all_of_maias_ideas_are_fine_the_twin_plays_normally():
    fine = FakeJudge({"g1f3": 40, "b1c3": 35, "f2f3": 30})
    assert share(220, "f2f3", judge=fine) == pytest.approx(0.1, abs=0.02)


def test_the_move_says_it_was_a_mistake_on_purpose():
    rng, maia, judge = random.Random(5), FakeMaia(PROBS), FakeJudge(SCORES)
    choices = [choose_move(after_e4_e5(), twin(220), "twin", maia, rng, judge=judge) for _ in range(200)]
    on_purpose = [c for c in choices if c.on_purpose]
    assert on_purpose and all(c.uci == "f2f3" and "on purpose" in c.detail for c in on_purpose)
    assert all(c.source == "maia" and c.probability == 0.1 for c in on_purpose)
    assert not any(c.on_purpose for c in choices if "on purpose" not in c.detail)


def test_stronger_levels_make_fewer_mistakes_on_purpose():
    assert beginner_chance(420) < beginner_chance(320) < beginner_chance(220)
    assert share(220, "f2f3", level="plus200") < share(220, "f2f3", level="plus100") < share(220, "f2f3")


def test_book_moves_are_never_mistakes_on_purpose():
    rng, maia, judge = random.Random(5), FakeMaia(PROBS), FakeJudge(SCORES)
    picks = {choose_move(chess.Board(), twin(220), "twin", maia, rng, judge=judge).uci for _ in range(200)}
    assert picks == {"e2e4"} and judge.calls == []


def test_low_levels_differ_when_the_engine_is_there():
    assert [lv["same_as"] for lv in level_info(300)] == [None, None, None]
    assert [lv["same_as"] for lv in level_info(300, engine=False)] == [None, "twin", "twin"]
    chances = [lv["beginner_chance"] for lv in level_info(300)]
    assert chances == [beginner_chance(300), beginner_chance(400), beginner_chance(500)]
    assert [lv["beginner_chance"] for lv in level_info(300, engine=False)] == [0, 0, 0]
    assert [lv["beginner_chance"] for lv in level_info(1593)] == [0, 0, 0]
    # From BEGINNER_BELOW up, +100 and +200 differ only by their safety check, as before
    assert [lv["same_as"] for lv in level_info(BEGINNER_BELOW)] == [None, "twin", "twin"]


def test_the_twin_page_shows_the_chances_only_with_the_engine(tmp_path, monkeypatch):
    import app.twin.evaluate as evaluate
    from app.twin.service import TwinService

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)  # never write test results into the real cache
    games = [game("e4 e5", speed="blitz", rating=300, played_at=100 + i) for i in range(25)]
    load = lambda platform, username: games  # noqa: E731
    with_engine = TwinService(load_games=load, maia=FakeMaia(), background=False, judge=FakeJudge())
    without = TwinService(load_games=load, maia=FakeMaia(), background=False)
    levels = with_engine.info("lichess", "low")["speeds"][0]["levels"]
    assert [lv["beginner_chance"] for lv in levels] == [beginner_chance(300), beginner_chance(400), beginner_chance(500)]
    levels = without.info("lichess", "low")["speeds"][0]["levels"]
    assert [lv["beginner_chance"] for lv in levels] == [0, 0, 0] and levels[1]["same_as"] == "twin"
