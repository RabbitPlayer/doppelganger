import chess
import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.twin.service import TwinService

from .fixtures import FakeJudge, FakeMaia, ScriptedJudge, fen_after, game, uci_moves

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


# The after-game review.
REVIEW_SANS = "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6".split()
F48 = "2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48"


def review_client(monkeypatch, tmp_path, judge):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    service = TwinService(load_games=fake_load, maia=FakeMaia(), background=False, judge=judge)
    monkeypatch.setattr(main, "twin_service", service)
    return TestClient(main.app)


def test_review_returns_moments_with_sentences(monkeypatch, tmp_path):
    judge = ScriptedJudge({fen_after(REVIEW_SANS[:3]): 400})  # your 2.Nf3 loses about 31 points
    client = review_client(monkeypatch, tmp_path, judge)
    body = {"speed": "blitz", "you": "white", "moves": uci_moves(REVIEW_SANS)}
    data = client.post("/twin/lichess/tester/review", json=body).json()
    assert data["status"] == "ok" and data["better_elo"] == 1850  # blitz 1650 + 200
    [moment] = data["moments"]
    assert moment["ply"] == 2 and moment["move_number"] == 2 and moment["played"]["san"] == "Nf3"
    assert moment["better"]["uci"] != "g1f3" and moment["explanation"]
    later = client.post("/twin/lichess/tester/review", json={**body, "from_ply": 4}).json()
    assert later["moments"] == []


def test_review_without_engine_says_so(client):
    body = {"speed": "blitz", "you": "white", "moves": uci_moves(REVIEW_SANS)}
    data = client.post("/twin/lichess/tester/review", json=body).json()
    assert data == {"status": "no_engine", "better_elo": 1850, "moments": []}


@pytest.mark.parametrize("body, status, message", [
    ({"speed": "blitz", "you": "white", "moves": ["e2e4", "e2e4"]}, 400, "Move 2 (e2e4) isn't legal"),
    ({"speed": "classical", "you": "white", "moves": ["e2e4"]}, 400, "No classical games"),
    ({"speed": "blitz", "you": "green", "moves": ["e2e4"]}, 422, None),
])
def test_review_rejects_bad_requests(monkeypatch, tmp_path, body, status, message):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    response = client.post("/twin/lichess/tester/review", json=body)
    assert response.status_code == status
    if message:
        assert message in response.json()["detail"]


def test_try_move_gives_a_verdict(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())  # every move scores the same
    data = client.post("/twin/lichess/tester/review/try", json={"fen": F48, "move": "c5b6", "played": "g7h7"}).json()
    assert data["verdict"] == "good" and data["san"] == "cxb6"
    assert data["message"] == "Good move! Your winning chances stay at 50%."


def test_try_move_without_engine_is_503(client):
    response = client.post("/twin/lichess/tester/review/try", json={"fen": F48, "move": "c5b6", "played": "g7h7"})
    assert response.status_code == 503
    assert response.json()["detail"] == "The review needs the chess engine on the server."


class _BrokenJudge:
    """Stockfish is installed but stops answering (crashed)."""

    def evaluate(self, fen, depth):
        return None

    def score_moves(self, fen, moves, depth):
        return None


def test_try_move_when_engine_fails_says_try_again(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, _BrokenJudge())
    response = client.post("/twin/lichess/tester/review/try", json={"fen": F48, "move": "c5b6", "played": "g7h7"})
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()


@pytest.mark.parametrize("fen, move", [("not a position", "e2e4"), (F48, "g7a1")])
def test_try_move_rejects_bad_input(monkeypatch, tmp_path, fen, move):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    response = client.post("/twin/lichess/tester/review/try", json={"fen": fen, "move": move, "played": "g7h7"})
    assert response.status_code == 400
