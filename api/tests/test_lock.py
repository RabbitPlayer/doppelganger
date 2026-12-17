"""The backend lock: once API_KEY is set, only calls that carry it (from the website's server) get answers."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.twin.service import TwinService

from .fixtures import FakeMaia, game

KEY = "the-website-key"


def fake_load(platform, username):
    if username == "nobody":
        raise PlayerNotFound("No player called 'nobody'.")
    return [game("e4 e5 Nf3 Nc6", speed="blitz", rating=1650, played_at=100 + i) for i in range(25)]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(main, "twin_service", TwinService(load_games=fake_load, maia=FakeMaia(), background=False))
    monkeypatch.setattr(main, "API_KEY", KEY)
    return TestClient(main.app)


@pytest.mark.parametrize("method, path", [
    ("get", "/twin/lichess/tester"),
    ("get", "/report/lichess/tester"),
    ("post", "/twin/lichess/tester/move"),
    ("post", "/twin/lichess/tester/review"),
    ("post", "/twin/lichess/tester/review/try"),
    ("get", "/twin/lichess/tester/quality"),
    ("get", "/docs"),
    ("get", "/openapi.json"),
    ("get", "/no-such-page"),
])
def test_calls_without_the_key_are_refused(client, method, path):
    response = getattr(client, method)(path)
    assert response.status_code == 401
    assert "only answers the Doppelganger website" in response.json()["detail"]


@pytest.mark.parametrize("given", ["wrong-key", "", "the-website-key ", "é-not-ascii"])
def test_a_wrong_key_is_refused(client, given):
    response = client.get("/twin/lichess/tester", headers={"X-Api-Key": given.encode("utf-8")})
    assert response.status_code == 401


def test_the_right_key_gets_answers(client):
    headers = {"X-Api-Key": KEY}
    assert client.get("/twin/lichess/tester", headers=headers).json()["default_speed"] == "blitz"
    move = client.post("/twin/lichess/tester/move", headers=headers, json={"speed": "blitz", "moves": []})
    assert move.status_code == 200 and move.json()["uci"] == "e2e4"
    assert client.get("/twin/lichess/nobody", headers=headers).status_code == 404  # normal errors still come through


def test_health_never_needs_the_key(client):
    assert client.get("/health").json() == {"ok": True}


def test_without_a_key_setting_everything_stays_open(client, monkeypatch):
    monkeypatch.setattr(main, "API_KEY", None)  # on your PC: no API_KEY, nothing changes
    assert client.get("/twin/lichess/tester").status_code == 200
