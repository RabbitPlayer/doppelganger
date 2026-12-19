"""Russian (?lang=ru): every sentence the server writes has a Russian version, grammar included. English is the default."""

import re

import chess
import pytest
from fastapi.testclient import TestClient

from app import main
from app.importers import PlayerNotFound
from app.lang import count, language, t
from app.report import build_report, opening_name
from app.twin.explain import explain
from app.twin.player import LEVELS, choose_move, make_twin
from app.twin.review import brilliant_sentence, try_move
from app.twin.service import TwinService

from .fixtures import REVIEW_GAME, FakeJudge, FakeMaia, ScriptedJudge, game, uci_moves
from .test_api import GAMES, signed

# Latin text that belongs in a Russian sentence: names and moves (Nf3, 1.e4, O-O, e8=Q+).
ALLOWED = re.compile(r"Maia-2|Chess\.com|Lichess|Elo|\b(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?|O-O(?:-O)?)\b")


def assert_russian(text: str) -> None:
    left = re.findall(r"[A-Za-z]{2,}", ALLOWED.sub("", text))
    assert re.search("[а-яё]", text) and not left, f"not (fully) Russian: {text!r} {left}"


def test_english_is_the_default_and_counts_follow_the_language():
    assert t("a move", "ход") == "a move"
    with language("ru"):
        assert t("a move", "ход") == "ход"
        assert [count(n, "ход", "хода", "ходов") for n in (1, 2, 4, 5, 11, 12, 21, 22, 111)] == [
            "1 ход", "2 хода", "4 хода", "5 ходов", "11 ходов", "12 ходов", "21 ход", "22 хода", "111 ходов"]
    assert t("a move", "ход") == "a move"


def report_games(kind: str):
    """Made-up players that set off different sentences."""
    if kind == "flagging":  # loses on time, castles, weak with one opening
        moves = "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6"
        return ([game(moves, speed="rapid", played_at=i, opening="Italian Game") for i in range(1, 20)]
                + [game(moves, speed="blitz", score=0.0, ended_by="time", played_at=100 + i, opening="King's Gambit: Accepted")
                   for i in range(12)]
                + [game("e4 c5", color="black", played_at=200 + i, opening="Sicilian Defense: Alapin") for i in range(5)]
                + [game("d4 Nf6", color="black", played_at=300 + i, opening="Indian Defense") for i in range(5)])
    if kind == "outplayed":  # loses to stronger players, and to weaker ones, rarely castles, early queen
        return ([game("d4 d5 Qd3 c6", score=0.0, opp_rating=1700, played_at=i, opening="Queen's Pawn Game") for i in range(12)]
                + [game("d4 d5 Qd3 c6", score=0.0, opp_rating=1300, played_at=50 + i) for i in range(12)]
                + [game("Nf3 d5", score=1.0, played_at=100 + i) for i in range(12)])
    return [game("e4 e5", played_at=i) for i in range(4)]


@pytest.mark.parametrize("kind", ["flagging", "outplayed", "few games"])
def test_report_sentences_are_russian(kind):
    with language("ru"):
        report = build_report("chesscom", "tester", report_games(kind))
    texts = [*report["summary"], report["style"]["label"], report["style"]["why"]]
    texts += [idea[k] for idea in report["train_first"] for k in ("title", "why", "tip")]
    for text in texts:
        assert_russian(text)
    assert re.fullmatch(r"\d+ [а-я]+ \d{4}", report["sample"]["from"])  # 1 января 1970


def test_report_numbers_and_row_labels_dont_depend_on_the_language():
    """The website looks up hints by the English row labels, so only opening names change."""
    english = build_report("chesscom", "tester", report_games("flagging"))
    with language("ru"):
        russian = build_report("chesscom", "tester", report_games("flagging"))
    for key in ("results", "endings", "opponents", "length", "ratings"):
        assert russian[key] == english[key]
    assert [r["label"] for r in english["openings"]["as_white"]] == ["Italian Game", "King's Gambit"]
    assert [r["label"] for r in russian["openings"]["as_white"]] == ["Итальянская партия", "Королевский гамбит"]
    assert len(russian["train_first"]) == len(english["train_first"]) > 0


def test_opening_names():
    with language("ru"):
        assert opening_name("Sicilian Defense") == "Сицилианская защита"
        assert opening_name("Semi Slav Defense") == opening_name("Semi-Slav Defense") == "Полуславянская защита"
        assert opening_name("Petrovs Defense") == opening_name("Petrov's Defense") == "Русская партия"
        assert opening_name("Some New Opening") == "Some New Opening"  # unknown ones keep their name
    assert opening_name("Sicilian Defense") == "Sicilian Defense"


def test_replies_are_named_for_the_move_they_answer():
    """1.d4 c5 isn't the Sicilian, and 1.e4 Nf6 isn't an Indian defence (the summary used to say so)."""
    games = ([game("d4 c5", color="black", played_at=i) for i in range(5)]
             + [game("e4 Nf6", color="black", played_at=50 + i) for i in range(5)])
    first = build_report("lichess", "tester", games)["summary"][0]
    assert "Sicilian" not in first and "Indian" not in first
    assert "1...c5" in first and "1...Nf6" in first


def test_explanations_are_russian_with_the_right_endings():
    board = chess.Board()
    for uci in uci_moves(REVIEW_GAME[: 47 * 2]):
        board.push_uci(uci)
    with language("ru"):
        # 48.Rh7 bxc5+ 49.Ke5 Nxh7: the rook can be taken for free
        kind, text = explain(board, "g7h7" if board.piece_at(chess.G7) else uci_moves(REVIEW_GAME)[94], 600, -700, [],
                             ["b6c5", "d4e5", "f6h7"], 1500)
        assert_russian(text)
        assert kind == "hanging_moved" and "ладья" in text and "конь" in text and "её" in text
        for before, after, lines in ((0, -99_999, []), (0, -99_997, []), (99_998, 0, []), (500, 200, []), (500, 0, []),
                                     (100, 0, []), (0, -300, []), (-300, -600, [])):
            assert_russian(explain(chess.Board(), "a2a3", before, after, lines, [], 1500)[1])


def test_review_and_try_again_sentences_are_russian():
    with language("ru"):
        text = brilliant_sentence("knight", 0.03, 1050)
        assert_russian(text)
        assert "коня" in text and "3%" in text and "ниже 1100" in text
        start = chess.STARTING_FEN
        for move in ("e2e4", "f2f3"):
            result = try_move(start, move, "f2f3", ScriptedJudge({start: 30}), 1500)
            assert_russian(result.message)


def test_move_notes_are_russian(monkeypatch):
    import random

    with language("ru"):
        twin = make_twin(GAMES, "blitz")
        assert_russian(choose_move(chess.Board(), twin, "twin", FakeMaia(), random.Random(1)).detail)  # from your games
        board = chess.Board()
        board.push_san("a3")
        maia = FakeMaia({"e7e5": 0.5, "d7d5": 0.3, "g8f6": 0.2})
        for level in LEVELS:
            choice = choose_move(board, twin, level, maia, random.Random(1), judge=FakeJudge({"e7e5": -900}))
            assert_russian(choice.detail)


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import app.twin.brilliant as brilliant
    import app.twin.evaluate as evaluate

    monkeypatch.setattr(evaluate, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(brilliant, "CACHE_DIR", tmp_path)

    def load(platform, username):
        if username == "nobody":
            raise PlayerNotFound(t("No player called 'nobody'.", "Игрок «nobody» не найден."))
        return GAMES

    monkeypatch.setattr(main, "_load_games", load)
    monkeypatch.setattr(main, "twin_service", TwinService(load_games=load, maia=FakeMaia(), background=False))
    return TestClient(main.app)


def test_the_lang_parameter_switches_every_answer(client):
    english = client.get("/report/lichess/tester").json()
    russian = client.get("/report/lichess/tester?lang=ru").json()
    assert english["summary"][0].startswith("You")
    assert_russian(russian["summary"][0])
    assert client.get("/report/lichess/tester?lang=xx").json() == english  # unknown language: English
    move = client.post("/twin/lichess/tester/move?lang=ru", json={"speed": "blitz", "level": "twin", "moves": []}).json()
    assert_russian(move["detail"])
    assert "не найден" in client.get("/report/lichess/nobody?lang=ru").json()["detail"]
    denied = client.post("/twin/lichess/tester/review?lang=ru", json={
        "speed": "blitz", "you": "white", "moves": ["e2e4", "e7e5", "g1f3"], "token": "forged"})
    assert denied.status_code == 403
    assert_russian(denied.json()["detail"])


def test_language_doesnt_change_the_game(client):
    """The twin's moves and the server's stamps are the same in both languages."""
    body = {"speed": "blitz", "level": "twin", "moves": ["e2e4"], "token": signed([])}
    answers = [client.post(f"/twin/lichess/tester/move{q}", json=body).json() for q in ("", "?lang=ru")]
    assert answers[0]["uci"] == answers[1]["uci"] and answers[0]["token"] == answers[1]["token"]


def test_saved_brilliant_moves_are_told_in_the_readers_language(client, monkeypatch):
    """They're looked for once and saved for a day; the sentence is written when someone reads it."""
    from app.twin.brilliant import save_brilliant

    move = {"sacrificed": "rook", "maia_prob": 0.04, "elo": 1500, "san": "Rxd5"}
    save_brilliant("lichess", "tester", {"games": 20, "count": 1, "moves": [move]})
    english = client.get("/report/lichess/tester/brilliant").json()["moves"][0]["explanation"]
    russian = client.get("/report/lichess/tester/brilliant?lang=ru").json()["moves"][0]["explanation"]
    assert english.startswith("You offered your rook, and it was the best move. Maia-2 thinks only 4%")
    assert_russian(russian)
    assert "ладью" in russian
