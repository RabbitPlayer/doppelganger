"""Fix your mistakes: the scan and the two training steps, through the API (made-up games, engine and Maia-2)."""

import threading
import time

import chess
import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.twin import training as training_module
from app.twin.training import HOLD_MOVES, TrainingService

from .fixtures import game
from .test_mistakes import GAME, Ideas, at, judge

URL = "/train/lichess/tester"


class Site:
    """The player's games, and how often they were asked for."""

    def __init__(self, *games):
        self.games = list(games)
        self.asked = 0

    def load(self, platform, username):
        self.asked += 1
        if username == "nobody":
            raise PlayerNotFound("No player called 'nobody'.")
        return self.games


@pytest.fixture()
def start(monkeypatch, tmp_path):
    monkeypatch.setattr(training_module, "CACHE_DIR", tmp_path)

    def make(engine, *games, maia=None):
        site = Site(*(games or [game(GAME, rating=1700, opp_rating=1650, game_id="abc")]))
        service = TrainingService(site.load, maia or Ideas(), engine, main.signer, background=False)
        monkeypatch.setattr(main, "training", service)
        client = TestClient(main.app)
        client.site, client.service = site, service
        return client

    return make


def first(client) -> dict:
    return client.get(URL).json()["mistakes"][0]


# ---------------------------------------------------------------- the scan


def test_lists_the_mistakes_with_tokens_and_never_the_answer(start):
    data = start(judge((18, 500))).get(URL).json()
    assert (data["status"], data["games_done"], data["games_total"]) == ("done", 1, 1)
    m = data["mistakes"][0]
    assert m["san"] == "Nc3" and m["token"] and set(m["text"]) == {"en", "ru"}
    assert not {"show", "best", "better"} & set(m)


def test_a_finished_scan_is_saved_and_only_new_games_are_looked_at(start, monkeypatch):
    engine = judge((18, 500))
    client = start(engine)
    client.get(URL)
    asked = len(engine.asked)
    client.get(URL)
    assert client.site.asked == 1 and len(engine.asked) == asked  # fresh: nothing is asked again
    monkeypatch.setattr(training_module, "FRESH_SECONDS", 0)  # an hour later
    client.get(URL)
    assert client.site.asked == 2 and len(engine.asked) == asked  # no new games: no new questions
    client.site.games.append(game(GAME, rating=1700, played_at=1_800_000_000, game_id="new"))
    data = client.get(URL).json()
    assert data["games_total"] == 2 and {m["id"] for m in data["mistakes"]} == {"abc-18", "new-18"}


def test_when_the_engine_stops_the_finished_games_stay(start):
    engine = judge((18, 500))
    answers, real = [], engine.evaluate

    def stops_in_the_second_game(fen, depth):
        answers.append(fen)
        return real(fen, depth) if len(answers) <= 45 else None

    engine.evaluate = stops_in_the_second_game
    games = [game(GAME, rating=1700, played_at=100 - i, game_id=f"g{i}") for i in range(2)]
    client = start(engine, *games)
    data = client.get(URL).json()
    assert (data["status"], data["games_done"], len(data["mistakes"])) == ("failed", 1, 1)
    engine.evaluate = real
    data = client.get(URL).json()
    assert (data["status"], data["games_done"]) == ("done", 2)


def test_a_scan_in_progress_already_shows_what_it_found(start):
    client = start(judge((18, 500)))
    client.get(URL)
    scan = training_module._read_scan("lichess", "tester")
    client.service._scanning[("lichess", "tester")] = {**scan, "order": ["abc", "later"]}
    data = client.get(URL).json()
    assert (data["status"], data["games_done"], data["games_total"], len(data["mistakes"])) == ("scanning", 1, 2, 1)


def test_two_players_scans_take_turns(start, monkeypatch):
    order, both_wait = [], threading.Event()

    def slow_scan(g, maia, engine):
        both_wait.wait(5)
        order.append(g.opp_name)
        return []

    monkeypatch.setattr(training_module, "scan_game", slow_scan)
    client = start(judge())

    def games(name):
        found = [game(GAME, played_at=i, game_id=f"{name}{i}") for i in range(4)]
        for g in found:
            g.opp_name = name
        return found

    service = client.service
    service.background, service.load_games = True, lambda platform, username: games(username)
    service.mistakes("lichess", "first")
    service.mistakes("lichess", "second")
    while service._turns._next < 2:  # both are in the queue
        time.sleep(0.01)
    both_wait.set()
    end = time.time() + 10
    while len(order) < 8 and time.time() < end:
        time.sleep(0.01)
    assert set(order[:2]) == {"first", "second"} and sorted(order[:4]) == ["first", "first", "second", "second"]


def test_without_games_or_without_the_engine(start):
    assert start(judge(), game("e4 e5")).get(URL).json() == {
        "status": "done", "games_done": 0, "games_total": 0, "mistakes": []}
    assert start(None).get(URL).json()["status"] == "no_engine"


def test_unknown_players_and_strange_names(start):
    client = start(judge())
    assert client.get("/train/lichess/nobody").status_code == 404
    assert client.get("/train/lichess/..%5Csecret").status_code == 404
    assert client.get("/train/elsewhere/tester").status_code == 404
    assert client.site.asked == 1


# ---------------------------------------------------------------- step 1: find it


def test_a_good_move_gets_an_answer_at_your_opponents_rating(start):
    client = start(judge((18, 500)))
    m = first(client)
    client.service.maia.calls.clear()
    answer = client.post(f"{URL}/try", json={"mistake": m, "move": "b1d2"}).json()
    assert (answer["verdict"], answer["san"], answer["outcome"]) == ("good", "Nbd2", "go")
    assert answer["token"] and answer["reply"]["uci"]
    fen, elo_self, _, speed = client.service.maia.calls[-1]
    assert (elo_self, speed) == (1650, "blitz") and " b " in fen


def test_other_moves_do_not_go_on(start):
    client = start(judge((18, 500)))
    m = first(client)
    worse = chess.Board(at(18))
    worse.push_uci("d1d3")
    client.service.judge.cps[worse.fen()] = 480
    for move, verdict in (("b1c3", "same"), ("d1d3", "mistake")):
        answer = client.post(f"{URL}/try", json={"mistake": m, "move": move}).json()
        assert (answer["verdict"], answer["outcome"], answer["reply"], answer["token"]) == (verdict, None, None, None)
    assert client.post(f"{URL}/try", json={"mistake": m, "move": "a1a8"}).status_code == 400


def test_show_me_a_move_gives_one_that_counts(start):
    client = start(judge((18, 500)))
    m = first(client)
    shown = client.post(f"{URL}/show", json={"mistake": m}).json()
    assert shown["uci"] != m["uci"]
    assert client.post(f"{URL}/try", json={"mistake": m, "move": shown["uci"]}).json()["verdict"] == "good"


def test_changed_mistakes_and_other_players_are_refused(start):
    client = start(judge((18, 500)))
    m = first(client)
    for change in ({"moves": m["moves"][:-2]}, {"my_rating": 400}, {"opp_rating": 3000}, {"uci": "a2a4"}, {"token": "x"}):
        response = client.post(f"{URL}/try", json={"mistake": {**m, **change}, "move": "b1d2"})
        assert response.status_code == 403 and "Reload the page" in response.json()["detail"]
    assert client.post("/train/lichess/someone/try", json={"mistake": m, "move": "b1d2"}).status_code == 403


# ---------------------------------------------------------------- step 2: prove it


def begin(client):
    m = first(client)
    answer = client.post(f"{URL}/try", json={"mistake": m, "move": "b1d2"}).json()
    return m, [*m["moves"], "b1d2", answer["reply"]["uci"]], answer["token"]


def quiet_move(moves):
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    return next(m.uci() for m in board.legal_moves), board


def test_five_kept_moves_pass(start):
    client = start(judge((18, 500)))
    m, moves, token = begin(client)
    for n in range(1, HOLD_MOVES + 1):
        moves = [*moves, quiet_move(moves)[0]]
        answer = client.post(f"{URL}/move", json={"mistake": m, "moves": moves, "token": token}).json()
        assert answer["kept"] == n
        if n < HOLD_MOVES:
            assert answer["outcome"] == "go"
            moves, token = [*moves, answer["reply"]["uci"]], answer["token"]
    assert HOLD_MOVES == 5 and answer["outcome"] == "passed" and answer["reply"] is None


def test_a_new_mistake_stops_with_a_sentence_and_a_small_slip_does_not(start):
    client = start(judge((18, 500)))
    m, moves, token = begin(client)
    uci, board = quiet_move(moves)
    board.push_uci(uci)
    body = {"mistake": m, "moves": [*moves, uci], "token": token}
    client.service.judge.cps[board.fen()] = 90
    slip = client.post(f"{URL}/move", json=body).json()
    assert (slip["label"], slip["outcome"], slip["kept"]) == ("inaccuracy", "go", 1)
    client.service.judge.cps[board.fen()] = 700
    stopped = client.post(f"{URL}/move", json=body).json()
    assert (stopped["label"], stopped["outcome"], stopped["kept"]) == ("blunder", "stopped", 0)
    assert stopped["message"] and stopped["reply"] is None and stopped["token"] is None
    russian = client.post(f"{URL}/move?lang=ru", json=body).json()
    assert russian["message"] != stopped["message"]


def test_only_the_next_move_of_a_real_attempt_is_accepted(start):
    client = start(judge((18, 500)))
    m, moves, token = begin(client)
    uci, _ = quiet_move(moves)
    for body in ({"moves": [*moves, uci], "token": None}, {"moves": [*moves[:-2], "d1d2", moves[-1], uci], "token": token},
                 {"moves": [], "token": token}):
        assert client.post(f"{URL}/move", json={"mistake": m, **body}).status_code == 403
    assert client.post(f"{URL}/move", json={"mistake": m, "moves": [*moves, "a1a8"], "token": token}).status_code == 400


def test_asking_again_gives_the_same_answer(start):
    client = start(judge((18, 500)))
    m, moves, token = begin(client)
    body = {"mistake": m, "moves": [*moves, quiet_move(moves)[0]], "token": token}
    replies = {client.post(f"{URL}/move", json=body).json()["reply"]["uci"] for _ in range(6)}
    assert len(replies) == 1


# ---------------------------------------------------------------- games that end during training


def signed_mistake(sans, uci, rating=1700):
    board = chess.Board()
    for san in sans.split():
        board.push_san(san)
    facts = {"speed": "blitz", "my_rating": rating, "opp_rating": rating, "uci": uci,
             "moves": [m.uci() for m in board.move_stack]}
    return {**facts, "token": main.signer.sign_mistake("lichess", "tester", facts)}


def test_a_fix_that_checkmates_passes_at_once(start):
    client = start(judge())
    m = signed_mistake("e4 e5 Bc4 Nc6 Qh5 a6 a3 b6", "b1c3")
    answer = client.post(f"{URL}/try", json={"mistake": m, "move": "h5f7"}).json()
    assert (answer["verdict"], answer["outcome"], answer["reply"]) == ("good", "passed", None)


def test_a_checkmate_while_proving_it_passes(start):
    client = start(judge())
    m = signed_mistake("e4 e5 Bc4 Nc6", "b1c3")
    moves = [*m["moves"], "d1h5", "a7a6"]
    token = main.signer.sign_attempt("try-1", m["token"], moves)
    answer = client.post(f"{URL}/move", json={"mistake": m, "moves": [*moves, "h5f7"], "token": token}).json()
    assert (answer["outcome"], answer["kept"]) == ("passed", 1)


def test_being_checkmated_stops(start):
    class Mates(Ideas):
        def move_probs(self, fen, *rest):
            return {"d8h4": 1.0}

    engine = judge()
    client = start(engine, maia=Mates())
    m = signed_mistake("f3 e5", "a2a3")
    board = chess.Board()
    for uci in [*m["moves"], "g2g4"]:
        board.push_uci(uci)
    engine.cps = {}  # the made-up engine sees nothing wrong with g4, so the bot gets to play
    answer = client.post(f"{URL}/try", json={"mistake": m, "move": "g2g4"}).json()
    assert (answer["outcome"], answer["reply"]["san"]) == ("stopped", "Qh4#")
    assert "checkmated" in answer["message"]


def test_an_engine_that_stopped_says_try_again(start):
    client = start(judge((18, 500)))
    m, moves, token = begin(client)
    client.service.judge.evaluate = lambda fen, depth: None
    response = client.post(f"{URL}/move", json={"mistake": m, "moves": [*moves, quiet_move(moves)[0]], "token": token})
    assert response.status_code == 503 and "try again" in response.json()["detail"]
