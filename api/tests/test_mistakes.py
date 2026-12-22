"""Fix your mistakes: which moments of your real games are worth training (made-up games and engine)."""

import chess
import pytest

from app.lang import language
from app.twin import mistakes
from app.twin.explain import explain
from app.twin.mistakes import PER_GAME, RECENT_GAMES, good_idea, pick, scan_game, training_games

from .fixtures import FakeMaia, ScriptedJudge, fen_after, game
from .test_russian import assert_russian

# A quiet game that leaves opening theory early. White's moves are the even plies.
LINE = ("e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4 cxd4 Bb4+ Kf1 d6 a3 Ba5 h3 O-O Nc3 h6 Bf4 a6 Qd3 b5 Ba2 Bb6 Rd1 Bb7 "
        "g4 Re8").split()
GAME = " ".join(LINE)


def at(ply: int) -> str:
    """The position before half-move `ply`."""
    return fen_after(LINE[:ply])


class Ideas(FakeMaia):
    """A Maia-2 stand-in with five equally likely ideas in every position, never the move from GAME."""

    def move_probs(self, fen, elo_self, elo_oppo, speed):
        self.calls.append((fen, elo_self, elo_oppo, speed))
        board = chess.Board(fen)
        played = {at(i): i for i in range(len(LINE))}.get(fen)
        skip = board.parse_san(LINE[played]) if played is not None else None
        return {m.uci(): 0.2 for m in [m for m in board.legal_moves if m != skip][:5]}


def judge(*bad: tuple[int, int]) -> ScriptedJudge:
    """Everything is equal, except that the move at each ply leaves its player this many centipawns down."""
    return ScriptedJudge({at(ply + 1): cp for ply, cp in bad})


def test_finds_your_mistakes_with_everything_needed_to_train():
    found = scan_game(game(GAME, rating=1700, opp_rating=1650, score=0.0, game_id="abc"), Ideas(), judge((18, 500)))
    assert len(found) == 1
    m = found[0]
    assert (m["id"], m["ply"], m["move_number"], m["san"], m["label"]) == ("abc-18", 18, 10, "Nc3", "blunder")
    assert m["fen"] == at(18) and len(m["moves"]) == 18 and m["uci"] == "b1c3"
    assert (m["color"], m["my_rating"], m["opp_rating"], m["speed"], m["score"]) == ("white", 1700, 1650, "blitz", 0.0)
    assert m["win_before"] == 50.0 and m["win_after"] < 25 and m["drop"] > 25


def test_only_your_own_mistakes_and_not_the_small_ones():
    engine = judge((18, 70), (19, 600))  # yours is a slip of about 6 points; the blunder is your opponent's
    assert scan_game(game(GAME, rating=1700), Ideas(), engine) == []
    black = scan_game(game(GAME, rating=1700, color="black"), Ideas(), engine)
    assert [m["san"] for m in black] == ["h6"] and black[0]["color"] == "black"


def test_at_most_three_per_game_the_worst_ones():
    engine = judge((14, 300), (16, 400), (18, 500), (20, 600), (22, 700))
    found = scan_game(game(GAME, rating=1700), Ideas(), engine)
    assert len(found) == PER_GAME == 3 and [m["ply"] for m in found] == [22, 20, 18]


def test_a_position_even_twin_plus200_would_not_solve_is_left_out():
    only_the_mistake = FakeMaia(by_fen={at(18): {"b1c3": 0.97, "b1d2": 0.03}})  # the good move is a 3% idea
    assert scan_game(game(GAME, rating=1700), only_the_mistake, judge((18, 500))) == []


def test_the_idea_shown_is_twin_plus200s_likeliest_good_move():
    board = chess.Board(at(18))
    engine = judge((18, 500))
    after = board.copy()
    after.push_uci("d1d3")
    engine.cps[after.fen()] = 90  # an inaccuracy: likelier than Nd2, but not good
    maia = FakeMaia(by_fen={at(18): {"b1c3": 0.5, "d1d3": 0.3, "b1d2": 0.2}})
    assert good_idea(board, 1700, "blitz", maia, engine, exclude="b1c3") == "b1d2"
    assert maia.calls[-1] == (at(18), 1900, 1700, "blitz")


def test_a_game_without_ratings_counts_as_1500():
    m = scan_game(game(GAME, rating=None, opp_rating=None), Ideas(), judge((18, 500)))[0]
    assert (m["my_rating"], m["opp_rating"]) == (1500, 1500)


def test_a_missing_opponent_rating_is_yours():
    assert scan_game(game(GAME, rating=1700, opp_rating=None), Ideas(), judge((18, 500)))[0]["opp_rating"] == 1700


def test_the_sentence_is_in_both_languages_and_about_an_opponent():
    text = scan_game(game(GAME, rating=1700), Ideas(), judge((18, 99_999)))[0]["text"]
    assert text["en"] == "This lets your opponent checkmate you next move."
    assert text["ru"] == "Теперь соперник может поставить тебе мат следующим ходом."


@pytest.mark.parametrize("fen, played, before, after, best, reply", [
    ("2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48", "g7h7", 579, -591, ["c5b6"], ["b6c5", "d4c4", "f6h7"]),
    ("rnb1kb1r/ppp3pp/5p2/6Nn/8/2NB3P/PPPP2P1/R1B1K2R w KQkq - 0 12", "d3b5", 6, -422, ["g5h7"],
     ["c7c6", "b5c4", "f6g5"]),
    ("7k/8/8/8/1n6/3B4/8/R3K3 w Q - 0 1", "d3f5", 0, -500, [], ["b4c2", "e1d2", "c2a1"]),
    ("rnb1kb1r/ppp1pppp/2q2n2/8/4P3/2NB1Q1P/PPPP2P1/R1B1K1NR w KQkq - 7 8", "e4e5", 849, 163,
     ["d3b5", "e7e5", "b5c6", "b8c6"], ["c6f3", "g1f3", "f6d7"]),
])
def test_no_sentence_about_a_real_game_mentions_the_twin(fen, played, before, after, best, reply):
    say = lambda: explain(chess.Board(fen), played, before, after, best, reply, 1700, opponent="opponent")[1]  # noqa: E731
    assert "twin" not in say()
    with language("ru"):
        assert "двойник" not in say()
        assert_russian(say())


def test_only_the_newest_real_games_count():
    long_ones = [game(GAME, played_at=i, game_id=f"g{i}") for i in range(RECENT_GAMES + 5)]
    chosen = training_games([game("e4 e5", played_at=999), *long_ones])
    assert [g.played_at for g in chosen] == list(range(RECENT_GAMES + 4, 4, -1))


def test_a_damaged_game_is_read_up_to_the_damage():
    broken = game(GAME, rating=1700)
    broken.moves = [*LINE[:20], "Zz9", *LINE[20:]]
    assert [m["ply"] for m in scan_game(broken, Ideas(), judge((18, 500), (22, 900)))] == [18]


def test_the_biggest_mistakes_come_first_and_the_list_is_short(monkeypatch):
    monkeypatch.setattr(mistakes, "MAX_MISTAKES", 3)
    per_game = [[{"id": "a", "drop": 20}, {"id": "b", "drop": 60}], [{"id": "c", "drop": 40}, {"id": "d", "drop": 10}]]
    assert [m["id"] for m in pick(per_game)] == ["b", "c", "a"]
