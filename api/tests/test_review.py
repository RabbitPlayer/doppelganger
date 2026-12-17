"""The after-game review with stand-ins for Stockfish and Maia-2 (made-up games)."""

import chess
import pytest

from app.twin.book import build_book
from app.twin.player import Twin
from app.twin.review import review_game, score_game, try_move

from .fixtures import FakeMaia, ScriptedJudge, fen_after, game, uci_moves

GAME = "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4".split()  # White's (your) moves are plies 0, 2, 4, 6, 8
MOVES = uci_moves(GAME)
TWIN = Twin(speed="blitz", rating=1600, book=build_book([game("e4 e5")], "blitz"))


def pos(ply: int) -> str:
    """The position before half-move `ply`."""
    return fen_after(GAME[:ply])


def scripted() -> ScriptedJudge:
    """Your plies 2, 6, 8 lose about 31, 50 and 11 points of winning chances. The twin blunders at ply 3
    (you'd be +20 after it), which must never show up: only your moves are reviewed."""
    return ScriptedJudge({pos(3): 400, pos(7): 1500, pos(9): 120, pos(4): 2000, pos(5): -2000})


def plies(review):
    return [m.ply for m in review.moments]


def test_finds_your_biggest_drops_biggest_first():
    review = review_game(MOVES, chess.WHITE, TWIN, FakeMaia(), scripted())
    assert review.status == "ok"
    assert plies(review) == [6, 2, 8]
    first = review.moments[0]
    assert first.move_number == 4 and first.played.san == "c3" and first.fen == pos(6)
    assert first.drop == pytest.approx(49.6, abs=0.1)
    assert first.better.uci != "c2c3" and first.better.win > first.played.win
    assert first.explanation and first.kind


def test_small_drops_are_not_moments():
    review = review_game(MOVES, chess.WHITE, TWIN, FakeMaia(), ScriptedJudge({pos(3): 40}))  # about 4 points
    assert review.status == "ok" and review.moments == []


def test_twin_plus200_move_is_maia_most_likely_kept_move():
    maia = FakeMaia(by_fen={pos(2): {"d1h5": 0.6, "f1c4": 0.3, "b1c3": 0.1}})
    judge = scripted()
    board = chess.Board(pos(2))
    board.push_uci("d1h5")
    judge.cps[board.fen()] = 600  # Qh5 loses 40 points: the +200 safety check skips it
    review = review_game(MOVES, chess.WHITE, TWIN, maia, judge)
    moment = next(m for m in review.moments if m.ply == 2)
    assert moment.better.uci == "f1c4" and moment.better.san == "Bc4"
    assert (pos(2), 1800, 1600, "blitz") in maia.calls
    assert review.better_elo == 1800


def test_skips_moment_when_plus200_would_play_your_move():
    maia = FakeMaia(by_fen={pos(2): {"g1f3": 1.0}})
    assert plies(review_game(MOVES, chess.WHITE, TWIN, maia, scripted())) == [6, 8]


def test_skips_moment_when_plus200_move_is_not_5_points_better():
    maia = FakeMaia(by_fen={pos(6): {"d2d4": 1.0}})
    judge = scripted()
    board = chess.Board(pos(6))
    board.push_uci("d2d4")
    judge.cps[board.fen()] = 1400  # 0.6% instead of your 0.4%
    assert plies(review_game(MOVES, chess.WHITE, TWIN, maia, judge)) == [2, 8]


def test_from_ply_reviews_only_the_new_part():
    assert plies(review_game(MOVES, chess.WHITE, TWIN, FakeMaia(), scripted(), from_ply=4)) == [6, 8]


def test_from_ply_past_the_end_is_empty():
    review = review_game(MOVES, chess.WHITE, TWIN, FakeMaia(), scripted(), from_ply=50)
    assert review.status == "ok" and review.moments == []


def test_reviewing_as_black():
    review = review_game(MOVES, chess.BLACK, TWIN, FakeMaia(), ScriptedJudge({pos(6): 400}))
    assert plies(review) == [5]
    moment = review.moments[0]
    assert moment.move_number == 3 and moment.played.san == "Bc5"
    assert moment.win_before == 50.0 and moment.played.win == pytest.approx(18.7, abs=0.1)


def test_game_ending_with_your_checkmate_does_not_ask_the_engine_about_the_final_position():
    mate = "f3 e5 g4 Qh4#".split()
    judge = ScriptedJudge()
    review = review_game(uci_moves(mate), chess.BLACK, TWIN, FakeMaia(), judge)
    assert review.status == "ok"
    assert fen_after(mate) not in judge.asked


class NoEngine:
    def evaluate(self, fen, depth):
        return None

    def score_moves(self, fen, moves, depth):
        return None


def test_engine_failing_mid_review_gives_status_engine_failed():
    # The service only calls review_game when Stockfish is installed, so no answer means it stopped
    # (crashed, killed): not "no_engine". The page offers to try again.
    review = review_game(MOVES, chess.WHITE, TWIN, FakeMaia(), NoEngine())
    assert review.status == "engine_failed" and review.moments == []


# Puzzle tries: the friend's position before 48.Rh7 (White to move, winning).
F48 = "2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48"


def after(fen: str, uci: str) -> str:
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.fen()


def try_judge() -> ScriptedJudge:
    return ScriptedJudge({
        F48: 1300,  # 99%
        after(F48, "c5b6"): -950,  # you 97%
        after(F48, "d4e3"): -112,  # you 60%
        after(F48, "d4c3"): 340,  # you 22%
        after(F48, "g7h7"): 340,  # the game move: 22%
    })


@pytest.mark.parametrize("move, verdict, message", [
    ("c5b6", "good", "Good move! Your winning chances stay at 97%."),
    ("d4e3", "better",
     "Better than Rh7: your winning chances are 60% instead of 22%. There's something even stronger."),
    ("d4c3", "mistake", "Still a mistake: your winning chances would drop to 22%."),
    ("g7h7", "same", "That's the move you played in the game. Try something else."),
])
def test_try_move_verdicts(move, verdict, message):
    result = try_move(F48, move, "g7h7", try_judge())
    assert (result.verdict, result.message) == (verdict, message)
    assert result.win_best == pytest.approx(99.2, abs=0.1)


def test_try_move_promotion():
    result = try_move("8/4P3/8/8/8/8/k7/4K3 w - - 0 1", "e7e8q", "e1d1", ScriptedJudge())
    assert result.san == "e8=Q"


@pytest.mark.parametrize("fen, move", [(F48, "g7a1"), ("not a position", "e2e4"), (F48, "zz")])
def test_try_move_rejects_bad_input(fen, move):
    with pytest.raises(ValueError):
        try_move(fen, move, "g7h7", try_judge())


def test_try_move_without_engine_is_none():
    assert try_move(F48, "c5b6", "g7h7", NoEngine()) is None


def test_a_draw_you_could_only_claim_is_not_a_finished_game():
    # White is +8 and shuffles a knight; after 4.Ng1 Black *could* repeat a third time, but the game goes on,
    # so 4.Ng1 must not look like throwing the win away (a claimable draw isn't scored as 0).
    sans = "Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1".split()
    cps = {}
    board = chess.Board()
    for san in [None, *sans]:
        if san:
            board.push_san(san)
        cps[board.fen()] = 800 if board.turn == chess.WHITE else -800
    assert score_game(uci_moves(sans), chess.WHITE, ScriptedJudge(cps)) == []
