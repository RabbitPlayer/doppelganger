"""Live move ratings ("Show move ratings"): a badge for every move, yours and the twin's, by the same rules and engine
depth as the after-game review, so a badge and the review never disagree. Only for games played here; labels only."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.twin.move_ratings import ScoreCache
from app.twin.service import NoEngine, TwinService

from .fixtures import FakeMaia, ScriptedJudge, fen_after, game, uci_moves

GAMES = [game("e4 e5 Nf3 Nc6", speed="blitz", rating=1650, played_at=100 + i) for i in range(25)]
# White: 1.e4 fine, 2.Qh5 the only good move (great), 3.Qxf7+ a queen sacrifice few find (brilliant).
# Black: 1...e5 fine, 2...Nc6 a blunder (it allows the sacrifice), 3...Kxf7 forced.
SANS = ["e4", "e5", "Qh5", "Nc6", "Qxf7+", "Kxf7"]
MOVES = uci_moves(SANS)
RATE = "/twin/lichess/tester/rate"


def pos(ply):
    return fen_after(SANS[:ply])


def judge():
    # scores for the side to move: about even until 2...Nc6, then White is winning (+6) and stays winning
    return ScriptedJudge({pos(1): -100, pos(2): 100, pos(3): -100, pos(4): 600, pos(5): -600, pos(6): 600},
                         seconds={pos(2): -200})  # after 2.Qh5 every other move would have been 27 points worse


def maia():
    return FakeMaia(by_fen={pos(4): {"h5f7": 0.03, "h5e2": 0.97}})


def service(engine=True):
    return TwinService(load_games=lambda p, u: GAMES, maia=maia(), background=False, judge=judge() if engine else None)


def test_rates_every_move_of_both_sides():
    ratings = service().rate("lichess", "tester", "blitz", MOVES)
    assert {ply: r.label for ply, r in ratings.items()} == {
        0: "best", 1: "best", 2: "great", 3: "blunder", 4: "brilliant", 5: "best"}
    assert ratings[4].symbol == "!!" and ratings[3].symbol == "??"


def test_only_the_moves_asked_for():
    ratings = service().rate("lichess", "tester", "blitz", MOVES, plies=[4, 5, 99])
    assert sorted(ratings) == [4, 5]


def test_live_badges_and_the_review_agree():
    s = service()
    ratings = s.rate("lichess", "tester", "blitz", MOVES)
    for you, color in (("white", 0), ("black", 1)):
        review = s.review("lichess", "tester", "blitz", you, MOVES)
        for moment in review.moments:
            assert ratings[moment.ply].label in ("inaccuracy", "mistake", "blunder")
            assert ratings[moment.ply].drop == round(moment.drop, 1)
        assert {h.ply: h.label for h in review.highlights} == {
            ply: r.label for ply, r in ratings.items() if ply % 2 == color and r.label in ("brilliant", "great")}


def test_without_the_engine_there_are_no_ratings():
    with pytest.raises(NoEngine):
        service(engine=False).rate("lichess", "tester", "blitz", MOVES)


def test_the_engine_is_asked_once_per_position_for_everyone():
    j = ScriptedJudge()
    cache = ScoreCache(j, size=2)
    a, b, c = pos(1), pos(2), pos(3)
    assert cache.evaluate(a, 12) == cache.evaluate(a, 12)
    assert j.asked == [a]
    cache.evaluate(b, 12)
    cache.evaluate(c, 12)  # only the newest 2 are kept: a is forgotten
    cache.evaluate(a, 12)
    assert j.asked == [a, b, c, a]
    assert cache.score_moves(a, ["e7e5"], 10) == j.score_moves(a, ["e7e5"], 10)  # the safety check isn't remembered


def test_a_stopped_engine_is_not_remembered():
    class Stopped(ScriptedJudge):
        def evaluate(self, fen, depth):
            self.asked.append(fen)
            return None

    j = Stopped()
    cache = ScoreCache(j)
    assert cache.evaluate(pos(1), 12) is None and cache.evaluate(pos(1), 12) is None
    assert len(j.asked) == 2  # asked again: it may have restarted


# ---------------------------------------------------------------- the API


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(main, "twin_service", service())
    return TestClient(main.app)


def signed(moves):
    from app.twin.signing import GameKey

    return main.signer.sign(GameKey("test-game", "lichess", "tester", "blitz", "twin"), moves)


def test_the_api_gives_labels_only(client):
    body = {"speed": "blitz", "moves": MOVES, "plies": [3, 4], "token": signed(MOVES)}
    data = client.post(RATE, json=body).json()
    assert data == {"status": "ok", "ratings": [{"ply": 3, "label": "blunder", "symbol": "??"},
                                                {"ply": 4, "label": "brilliant", "symbol": "!!"}]}


def test_the_api_only_rates_games_played_here(client):
    body = {"speed": "blitz", "moves": MOVES}
    for token in (None, "made-up", signed(MOVES[:3])):
        assert client.post(RATE, json={**body, "token": token}).status_code == 403
    # a game that ended on your move: the server signed it up to before that move
    assert client.post(RATE, json={**body, "token": signed(MOVES[:-1])}).status_code == 200


def test_the_api_without_engine(monkeypatch, client):
    monkeypatch.setattr(main, "twin_service", service(engine=False))
    data = client.post(RATE, json={"speed": "blitz", "moves": MOVES, "token": signed(MOVES)}).json()
    assert data == {"status": "no_engine", "ratings": []}
