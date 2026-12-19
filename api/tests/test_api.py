import json
import time
from urllib.parse import quote

import chess
import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.twin.service import TwinService
from app.twin.signing import GameKey

from .fixtures import FakeJudge, FakeMaia, ScriptedJudge, fen_after, game, uci_moves

MOVE = "/twin/lichess/tester/move"
REVIEW = "/twin/lichess/tester/review"
TRY = "/twin/lichess/tester/review/try"

GAMES = (
    [game("e4 e5 Nf3 Nc6", speed="blitz", rating=1650, played_at=100 + i) for i in range(25)]
    + [game("d4 d5 c4", speed="bullet", rating=1500, played_at=200 + i) for i in range(30)]
    + [game("e4 c5", color="black", speed="rapid", rating=1700, played_at=300 + i) for i in range(3)]
)


def fake_load(platform, username):
    if username == "nobody":
        raise PlayerNotFound("No player called 'nobody'.")
    return GAMES


def signed(moves, speed="blitz", level="twin", username="tester", game_id="test-game"):
    """The token the server would have sent after these moves of one game against this twin."""
    return main.signer.sign(GameKey(game_id, "lichess", username, speed, level), moves)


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
    body = {"speed": "blitz", "level": "plus200", "moves": ["a2a3"]}  # a new game every time: fresh random choices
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
    body = {"speed": "blitz", "level": "plus200", "moves": moves, "token": signed(moves[:-1], level="plus200")}
    reply = client.post("/twin/lichess/tester/move", json=body).json()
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
    token = signed(body["moves"][:-1], speed=body["speed"], level=body.get("level", "twin"))
    response = client.post("/twin/lichess/tester/move", json={**body, "token": token})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_every_twin_move_comes_with_a_token_for_the_next_one(client):
    first = client.post(MOVE, json={"speed": "blitz", "level": "twin", "moves": []}).json()
    body = {"speed": "blitz", "level": "twin", "moves": [first["uci"], "e7e5"], "token": first["token"]}
    second = client.post(MOVE, json=body)
    assert second.status_code == 200
    assert second.json()["token"] not in (None, first["token"])


def test_a_game_not_played_here_cannot_go_on(client):
    moves = ["e2e4", "e7e5", "g1f3"]  # e.g. a game someone is playing elsewhere
    body = {"speed": "blitz", "level": "twin", "moves": moves}
    for token in (None, "made-up", signed(["d2d4", "e7e5"])):
        response = client.post(MOVE, json={**body, "token": token})
        assert response.status_code == 403
        assert "Start a new game" in response.json()["detail"]


def test_your_first_move_never_needs_a_token(client):
    # e.g. "Play on" from your very first move, with a token from a review made at another level
    body = {"speed": "blitz", "level": "plus100", "moves": ["e2e4"], "token": signed([], level="twin")}
    assert client.post(MOVE, json=body).status_code == 200


def test_a_token_only_fits_its_own_twin_and_settings(client):
    moves = ["e2e4", "e7e5", "g1f3"]
    body = {"speed": "blitz", "level": "twin", "moves": moves, "token": signed(moves[:-1])}
    assert client.post(MOVE, json=body).status_code == 200
    assert client.post(MOVE, json={**body, "level": "plus100"}).status_code == 403
    assert client.post(MOVE, json={**body, "speed": "bullet"}).status_code == 403
    assert client.post("/twin/lichess/someone/move", json=body).status_code == 403


def test_asking_again_in_the_same_game_gives_the_same_move(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    maia = FakeMaia({"e7e5": 0.34, "d7d5": 0.33, "g8f6": 0.33})
    monkeypatch.setattr(main, "twin_service", TwinService(load_games=fake_load, maia=maia, background=False))
    client = TestClient(main.app)
    moves = ["a2a3", "h7h6", "h2h3"]
    same_game = {"speed": "blitz", "level": "twin", "moves": moves, "token": signed(moves[:-1])}
    assert len({client.post(MOVE, json=same_game).json()["uci"] for _ in range(15)}) == 1  # no re-rolls
    other_games = [{**same_game, "token": signed(moves[:-1], game_id=f"game{i}")} for i in range(15)]
    assert len({client.post(MOVE, json=body).json()["uci"] for body in other_games}) > 1  # new games still vary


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


# Names that could point at another file: the username becomes part of the saved result's file name.
BAD_NAMES = ["x\\..\\..\\outside", "x/../../outside", "..", "a", "a" * 31, "tester\n", "te ster", "a\0b", ""]


def test_move_match_of_a_strange_name_never_reads_outside_the_cache(monkeypatch, tmp_path):
    import app.twin.evaluate as evaluate

    cache = tmp_path / "cache"
    cache.mkdir()
    (tmp_path / "outside.json").write_text(json.dumps({"measured_at": time.time(), "private": "secret"}))
    monkeypatch.setattr(evaluate, "CACHE_DIR", cache)
    monkeypatch.setattr(main, "twin_service", TwinService(load_games=fake_load, maia=FakeMaia(), background=False))
    client = TestClient(main.app)
    for name in filter(None, BAD_NAMES):
        response = client.get(f"/twin/lichess/{quote(name, safe='')}/quality")
        assert response.status_code == 404, repr(name)
        assert "secret" not in response.text
    assert client.get("/twin/lichess/Some_Player-1/quality").json() == {"status": "not_started"}


@pytest.mark.parametrize("name", BAD_NAMES)
def test_a_strange_name_never_becomes_a_result_file_name(name):
    from app.twin.brilliant import brilliant_file
    from app.twin.evaluate import quality_file

    for file_name in (quality_file, brilliant_file):
        with pytest.raises(ValueError):
            file_name("lichess", name)


@pytest.mark.parametrize("name", BAD_NAMES)
def test_games_of_a_strange_name_are_never_asked_for(monkeypatch, tmp_path, name):
    import app.importers as importers

    asked = []
    monkeypatch.setattr(importers, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(importers, "fetch_lichess", lambda username: asked.append(username) or [])
    with pytest.raises(PlayerNotFound):
        importers.load_games("lichess", name)
    assert asked == []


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
    moves = uci_moves(REVIEW_SANS)
    body = {"speed": "blitz", "you": "white", "moves": moves, "token": signed(moves)}
    data = client.post(REVIEW, json=body).json()
    assert data["status"] == "ok" and data["better_elo"] == 1850  # blitz 1650 + 200
    [moment] = data["moments"]
    assert moment["ply"] == 2 and moment["move_number"] == 2 and moment["played"]["san"] == "Nf3"
    assert moment["better"]["uci"] != "g1f3" and moment["explanation"]
    later = client.post(REVIEW, json={**body, "from_ply": 4}).json()
    assert later["moments"] == []


def test_review_without_engine_says_so(client):
    moves = uci_moves(REVIEW_SANS)
    data = client.post(REVIEW, json={"speed": "blitz", "you": "white", "moves": moves, "token": signed(moves)}).json()
    assert data == {"status": "no_engine", "better_elo": 1850, "moments": [], "highlights": []}


@pytest.mark.parametrize("body, status, message", [
    ({"speed": "blitz", "you": "white", "moves": ["e2e4", "e2e4"]}, 400, "Move 2 (e2e4) isn't legal"),
    ({"speed": "classical", "you": "white", "moves": ["e2e4"]}, 400, "No classical games"),
    ({"speed": "blitz", "you": "green", "moves": ["e2e4"]}, 422, None),
])
def test_review_rejects_bad_requests(monkeypatch, tmp_path, body, status, message):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    response = client.post(REVIEW, json={**body, "token": signed(body["moves"][:-1], speed=body["speed"])})
    assert response.status_code == status
    if message:
        assert message in response.json()["detail"]


def test_a_game_not_played_here_cannot_be_reviewed(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    moves = uci_moves(REVIEW_SANS)
    body = {"speed": "blitz", "you": "white", "moves": moves}
    for token in (None, "made-up", signed(moves[:4]), signed(moves, speed="bullet")):
        response = client.post(REVIEW, json={**body, "token": token})
        assert response.status_code == 403
        assert "Start a new game" in response.json()["detail"]


def test_a_game_that_ended_on_your_move_can_be_reviewed(monkeypatch, tmp_path):
    # You gave mate, or resigned while your twin was thinking: the server signed the game up to before your move.
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    moves = uci_moves(REVIEW_SANS)[:7]  # ends with your 4.c3
    response = client.post(REVIEW, json={"speed": "blitz", "you": "white", "moves": moves, "token": signed(moves[:-1])})
    assert response.status_code == 200


def test_a_game_of_one_move_can_always_be_reviewed(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    for token in (None, "old-or-made-up"):
        response = client.post(REVIEW, json={"speed": "blitz", "you": "white", "moves": ["f2f3"], "token": token})
        assert response.status_code == 200


def test_play_on_and_try_again_work_from_a_reviewed_moment(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge({fen_after(REVIEW_SANS[:3]): 400}))
    moves = uci_moves(REVIEW_SANS)
    review = client.post(REVIEW, json={"speed": "blitz", "you": "white", "moves": moves, "token": signed(moves)}).json()
    [moment] = review["moments"]
    play_on = {"speed": "blitz", "level": "twin", "moves": moves[: moment["ply"]] + ["b1c3"], "token": moment["play_on_token"]}
    assert client.post(MOVE, json=play_on).status_code == 200
    attempt = {"fen": moment["fen"], "move": "b1c3", "played": "g1f3", "token": moment["try_token"]}
    assert client.post(TRY, json=attempt).status_code == 200


def fen_after_move(fen, uci):
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.fen()


def try_body(fen, move, played="g7h7"):
    """A "Try again" request for a review moment's position (with the token the review gave it)."""
    return {"fen": fen, "move": move, "played": played, "token": main.signer.sign_position(fen)}


def test_try_move_gives_a_verdict(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())  # every move scores the same
    data = client.post(TRY, json=try_body(F48, "c5b6")).json()
    assert data["verdict"] == "good" and data["san"] == "cxb6"
    assert data["message"] == "Good move! Your winning chances stay at 50%."


def test_try_again_judges_by_the_rating_of_the_games_time_control(monkeypatch, tmp_path):
    judge = ScriptedJudge({fen_after_move(F48, "c5b6"): 400})
    client = review_client(monkeypatch, tmp_path, judge)
    for speed, chances in (("blitz", 26), (None, 28)):  # blitz 1650; without a time control: 1500
        data = client.post(TRY, json={**try_body(F48, "c5b6"), "speed": speed}).json()
        assert round(data["win_after"]) == chances
    assert client.post(TRY, json={**try_body(F48, "c5b6"), "speed": "classical"}).status_code == 400


def test_try_again_only_judges_positions_from_your_reviewed_games(monkeypatch, tmp_path):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    for token in (None, "made-up", main.signer.sign_position(fen_after(["e4"]))):
        response = client.post(TRY, json={**try_body(F48, "c5b6"), "token": token})
        assert response.status_code == 403


def test_try_move_without_engine_is_503(client):
    response = client.post(TRY, json=try_body(F48, "c5b6"))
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
    response = client.post(TRY, json=try_body(F48, "c5b6"))
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()


@pytest.mark.parametrize("fen, move", [("not a position", "e2e4"), (F48, "g7a1")])
def test_try_move_rejects_bad_input(monkeypatch, tmp_path, fen, move):
    client = review_client(monkeypatch, tmp_path, ScriptedJudge())
    response = client.post(TRY, json=try_body(fen, move))
    assert response.status_code == 400


def test_brilliant_moves_endpoint(client):
    # the test service has no engine: the report just leaves the count out
    assert client.get("/report/lichess/tester/brilliant").json() == {"status": "no_engine"}
    assert client.get("/report/lichess/..%5Cx/brilliant").status_code == 404  # never a file name it didn't check
    assert client.get("/report/lichess/tester%0A/brilliant").status_code == 404  # nor a line break at the end
    assert client.get("/report/elsewhere/tester/brilliant").status_code == 404
