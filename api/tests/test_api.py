import chess
import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.twin.service import TwinService

from .fixtures import FakeJudge, FakeMaia, game

GAMES = (
    [game("e4 e5 Nf3 Nc6", speed="blitz", rating=1650, played_at=100 + i) for i in range(25)]
    + [game("d4 d5 c4", speed="bullet", rating=1500, played_at=200 + i) for i in range(30)]
    + [game("e4 c5", color="black", speed="rapid", rating=1700, played_at=300 + i) for i in range(3)]
)


def fake_load(platform, username):
    if username == "nobody":
        raise PlayerNotFound("No player called 'nobody'.")
    return GAMES


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)  # never write test results into the real cache
    service = TwinService(load_games=fake_load, maia=FakeMaia(), background=False)
    monkeypatch.setattr(main, "twin_service", service)
    return TestClient(main.app)


def test_twin_info_lists_time_controls_ratings_and_levels(client):
    info = client.get("/twin/lichess/tester").json()
    assert info["default_speed"] == "bullet"  # most games
    speeds = {s["speed"]: s for s in info["speeds"]}
    assert list(speeds) == ["bullet", "blitz", "rapid"]
    assert speeds["blitz"]["rating"] == 1650 and speeds["blitz"]["model"] == "blitz"
    assert speeds["rapid"]["book_uses_all_games"] is True  # only 3 rapid games
    assert [lv["elo"] for lv in speeds["blitz"]["levels"]] == [1650, 1750, 1850]
    assert info["safety_check"] is False  # no engine in this test


def test_plus200_skips_a_blunder_and_says_so(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    maia = FakeMaia({"e7e5": 0.5, "d7d5": 0.3, "g8f6": 0.2})
    judge = FakeJudge({"e7e5": -900})
    service = TwinService(load_games=fake_load, maia=maia, background=False, judge=judge)
    monkeypatch.setattr(main, "twin_service", service)
    client = TestClient(main.app)
    assert client.get("/twin/lichess/tester").json()["safety_check"] is True
    body = {"speed": "blitz", "level": "plus200", "moves": ["a2a3", "h7h6", "h2h3"]}
    replies = [client.post("/twin/lichess/tester/move", json=body).json() for _ in range(20)]
    assert {r["uci"] for r in replies} <= {"d7d5", "g8f6"}
    assert all(r["skipped"] == 1 and "Safety check" in r["detail"] for r in replies)
    twin = client.post("/twin/lichess/tester/move", json={**body, "level": "twin"}).json()
    assert twin["skipped"] == 0  # Twin is never checked


def test_first_move_as_white_comes_from_your_games(client):
    reply = client.post("/twin/lichess/tester/move", json={"speed": "blitz", "level": "twin", "moves": []}).json()
    assert reply["uci"] == "e2e4" and reply["san"] == "e4" and reply["source"] == "book"
    assert "25 times" in reply["detail"]


def test_out_of_book_move_comes_from_maia_and_is_legal(client):
    moves = ["a2a3", "h7h6", "h2h3"]  # never played by this player
    reply = client.post("/twin/lichess/tester/move", json={"speed": "blitz", "level": "plus200", "moves": moves}).json()
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    assert reply["source"] == "maia"
    assert chess.Move.from_uci(reply["uci"]) in board.legal_moves


@pytest.mark.parametrize(
    "body, message",
    [
        ({"speed": "blitz", "moves": ["e2e5"]}, "isn't legal"),
        ({"speed": "blitz", "moves": ["hello"]}, "isn't a move"),
        ({"speed": "classical", "moves": []}, "No classical games"),
        ({"speed": "blitz", "level": "plus900", "moves": []}, "Unknown level"),
        ({"speed": "blitz", "moves": ["f2f3", "e7e5", "g2g4", "d8h4"]}, "already over"),
    ],
)
def test_bad_requests_are_explained(client, body, message):
    response = client.post("/twin/lichess/tester/move", json=body)
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_unknown_player_and_site(client):
    assert client.get("/twin/lichess/nobody").status_code == 404
    assert client.get("/twin/fics/tester").status_code == 404


def test_move_match_is_measured_and_saved(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    service = TwinService(load_games=fake_load, maia=FakeMaia(), background=False)
    monkeypatch.setattr(main, "twin_service", service)
    client = TestClient(main.app)

    assert client.get("/twin/lichess/tester/quality").json() == {"status": "not_started"}
    info = client.get("/twin/lichess/tester").json()  # opening the twin starts the measurement
    quality = info["quality"]
    assert quality["status"] == "done"
    assert quality["test_games"] == 6 and quality["positions"] > 0
    assert 0 <= quality["random_pct"] <= quality["twin_pct"] <= 100
    assert (tmp_path / "quality-lichess-tester.json").exists()
    assert client.get("/twin/lichess/tester/quality").json()["status"] == "done"  # saved for a day
