"""Brilliant moves on the Style Report: the player's !! moves in their newest 20 games (same rules as the review)."""

import pytest

from app.twin import brilliant as brilliant_module
from app.twin.brilliant import RECENT_GAMES, find_brilliant, with_sentences
from app.twin.service import TwinService

from .fixtures import FakeMaia, ScriptedJudge, fen_after, game

SAC = "e4 e5 Qh5 Nc6 Qxf7+ Kxf7"  # 3.Qxf7+ gives the queen for a pawn
BEFORE, AFTER = fen_after(SAC.split()[:4]), fen_after(SAC.split()[:5])


def judge():
    # made-up engine: the sacrifice keeps White at +1.5, so it's the best move
    return ScriptedJudge({BEFORE: 150, AFTER: -150})


def maia(prob=0.03):
    return FakeMaia(by_fen={BEFORE: {"h5f7": prob, "h5e2": 1 - prob}})


def test_finds_your_brilliant_moves_in_your_newest_games():
    games = [game(SAC, played_at=100, rating=1400), game("d4 d5", played_at=200)]
    found = find_brilliant(games, maia(), judge())
    assert found["games"] == 2 and found["count"] == 1
    move = found["moves"][0]
    assert (move["move_number"], move["san"], move["sacrificed"], move["speed"]) == (3, "Qxf7+", "queen", "blitz")
    assert move["url"] == "https://example.org/game" and move["played_at"] == 100
    assert "3%" in with_sentences(found)["moves"][0]["explanation"]


def test_only_your_moves_and_only_surprising_ones():
    assert find_brilliant([game(SAC, color="black")], maia(), judge())["count"] == 0  # White's sacrifice, not yours
    assert find_brilliant([game(SAC)], maia(prob=0.5), judge())["count"] == 0  # half of players would play it


def test_only_the_newest_games_count():
    games = [game(SAC, played_at=1)] + [game("d4 d5", played_at=10 + i) for i in range(RECENT_GAMES)]
    found = find_brilliant(games, maia(), judge())
    assert found["games"] == RECENT_GAMES and found["count"] == 0


def test_the_service_measures_once_a_day_and_needs_the_engine(tmp_path, monkeypatch):
    monkeypatch.setattr(brilliant_module, "CACHE_DIR", tmp_path)
    calls = []

    def load(platform, username):
        calls.append(username)
        return [game(SAC)]

    service = TwinService(load_games=load, maia=maia(), background=False, judge=judge())
    first = service.brilliant("lichess", "Someone")
    assert first["status"] == "done" and first["count"] == 1
    again = TwinService(load_games=load, maia=maia(), background=False, judge=judge()).brilliant("lichess", "someone")
    assert again == first and calls == ["Someone"]  # saved for a day: no second look
    no_engine = TwinService(load_games=load, maia=maia(), background=False).brilliant("lichess", "other")
    assert no_engine == {"status": "no_engine"}


@pytest.mark.parametrize("bad", [[], [game("e4")]])
def test_too_few_moves_is_zero_not_an_error(bad):
    assert find_brilliant(bad, maia(), judge())["count"] == 0
