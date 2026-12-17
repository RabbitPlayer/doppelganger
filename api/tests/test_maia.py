import time

import chess
import pytest

from app.twin.maia import Maia2, bucket_label, maia_bucket, model_type, models_downloaded


def test_rating_groups_match_maia2():
    assert maia_bucket(650) == 1000 and bucket_label(650) == "under 1100"
    assert maia_bucket(1100) == 1100
    assert maia_bucket(1593) == 1500 and bucket_label(1593) == "1500–1599"
    assert maia_bucket(1999) == 1900
    assert maia_bucket(2000) == 2000 and bucket_label(2350) == "2000+"


def test_time_control_picks_model():
    assert model_type("bullet") == "blitz"
    assert model_type("blitz") == "blitz"
    assert model_type("rapid") == "rapid"
    assert model_type("classical") == "rapid"
    assert model_type("daily") == "rapid"


needs_models = pytest.mark.skipif(not models_downloaded(), reason="Maia-2 model files not downloaded")

# White to move, Black to move, and a position where White can promote.
POSITIONS = [
    chess.STARTING_FEN,
    "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
    "8/4P1k1/8/8/8/8/6K1/8 w - - 0 1",
    "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
]


@pytest.fixture(scope="module")
def maia():
    return Maia2()


@pytest.mark.maia
@needs_models
@pytest.mark.parametrize("speed", ["blitz", "rapid"])
def test_probabilities_cover_exactly_the_legal_moves(maia, speed):
    for fen in POSITIONS:
        probs = maia.move_probs(fen, 1500, 1500, speed)
        legal = {m.uci() for m in chess.Board(fen).legal_moves}
        assert set(probs) == legal
        assert sum(probs.values()) == pytest.approx(1.0, abs=0.01)
        assert list(probs.values()) == sorted(probs.values(), reverse=True)


@pytest.mark.maia
@needs_models
def test_start_position_top_move_is_a_normal_opening_move(maia):
    top = next(iter(maia.move_probs(chess.STARTING_FEN, 1500, 1500, "blitz")))
    assert top in {"e2e4", "d2d4", "g1f3", "c2c4"}


@pytest.mark.maia
@needs_models
def test_many_at_once_matches_one_at_a_time(maia):
    items = [(fen, 1500, 1600) for fen in POSITIONS]
    many = maia.move_probs_many(items, "blitz")
    for (fen, elo_self, elo_oppo), batch_probs in zip(items, many):
        single = maia.move_probs(fen, elo_self, elo_oppo, "blitz")
        assert set(batch_probs) == set(single)
        for move, p in single.items():
            assert batch_probs[move] == pytest.approx(p, abs=0.002)


@pytest.mark.maia
@needs_models
def test_one_move_is_fast_on_cpu(maia):
    maia.load("blitz")
    start = time.perf_counter()
    maia.move_probs(POSITIONS[3], 1700, 1700, "blitz")
    seconds = time.perf_counter() - start
    print(f"one Maia-2 move on CPU: {seconds * 1000:.0f} ms")
    assert seconds < 2


@pytest.mark.maia
@needs_models
def test_win_chance_is_for_the_side_to_move(maia):
    start = maia.win_chance(chess.STARTING_FEN, 1500, 1500, "blitz")
    assert 0.35 < start < 0.65
    white_up_a_queen = "rnb1kbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR {} KQkq - 0 3"
    assert maia.win_chance(white_up_a_queen.format("w"), 1500, 1500, "blitz") > 0.75  # White to move: good for White
    assert maia.win_chance(white_up_a_queen.format("b"), 1500, 1500, "blitz") < 0.25  # Black to move: bad for Black
