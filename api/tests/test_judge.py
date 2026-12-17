"""Real Stockfish (skipped if the engine isn't downloaded)."""

import time

import chess
import pytest

from app.twin.judge import StockfishJudge

judge = StockfishJudge()
pytestmark = [pytest.mark.stockfish, pytest.mark.skipif(not judge.available, reason="Stockfish not in api/engines/")]


@pytest.fixture(autouse=True, scope="module")
def stop_engine():
    yield
    judge.close()  # a running engine keeps Python from exiting

# 1. e4 e5 2. Nf3 Nc6: White to move. Ng5?? just loses the knight to ...Qxg5.
FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"


def test_scores_each_candidate_and_spots_a_blunder():
    scores = judge.score_moves(FEN, ["f1c4", "f1b5", "d2d4", "f3g5", "b1c3"], depth=10)
    assert set(scores) == {"f1c4", "f1b5", "d2d4", "f3g5", "b1c3"}
    assert scores["f3g5"] < -300 < min(v for m, v in scores.items() if m != "f3g5")


def test_scores_are_for_the_side_to_move_and_mate_is_huge():
    # Black to move, and ...Qh4 is checkmate (fool's mate).
    board = chess.Board()
    for san in ["f3", "e5", "g4"]:
        board.push_san(san)
    scores = judge.score_moves(board.fen(), ["d8h4", "a7a6"], depth=8)
    assert scores["d8h4"] >= 99_000 > scores["a7a6"]  # mate in 1 = 99,999


def test_a_quick_look_is_quick():
    judge.score_moves(FEN, ["f1c4"], depth=10)  # engine already started
    start = time.perf_counter()
    judge.score_moves(FEN, ["f1c4", "f1b5", "d2d4", "f3g5", "b1c3"], depth=10)
    assert time.perf_counter() - start < 1.0


def test_a_broken_engine_path_means_no_check_not_a_crash(tmp_path):
    assert StockfishJudge(path=str(tmp_path / "no-stockfish.exe")).score_moves(FEN, ["f1c4"], 8) is None


def test_evaluate_gives_score_and_best_line():
    ev = judge.evaluate(FEN, depth=10)  # 1.e4 e5 2.Nf3 Nc6, White to move: about equal
    assert -150 < ev.cp < 150
    assert len(ev.pv) >= 2 and chess.Move.from_uci(ev.pv[0]) in chess.Board(FEN).legal_moves


def test_evaluate_sees_mate_for_the_side_to_move():
    board = chess.Board()
    for san in ["f3", "e5", "g4"]:
        board.push_san(san)
    ev = judge.evaluate(board.fen(), depth=8)
    assert ev.cp == 99_999 and ev.pv[0] == "d8h4"


def test_evaluate_without_engine_is_none(tmp_path):
    assert StockfishJudge(path=str(tmp_path / "none.exe")).evaluate(FEN, 8) is None


def _positions_from_the_review_game():
    from .fixtures import REVIEW_GAME

    board, fens = chess.Board(), []
    for move in REVIEW_GAME if isinstance(REVIEW_GAME, list) else REVIEW_GAME.split():
        try:
            board.push_uci(move)
        except ValueError:
            board.push_san(move)
        fens.append(board.fen())
    return fens


def test_the_same_question_always_gets_the_same_answer():
    # Stockfish remembers earlier searches; without a fresh start each time, its answers drift (live move ratings
    # and the after-game review must agree).
    fens = _positions_from_the_review_game()
    first = [judge.evaluate(f, 12) for f in fens[20:50:6]]
    for other in fens[:60:7]:
        judge.evaluate(other, 12)
        judge.score_moves(other, [m.uci() for m in list(chess.Board(other).legal_moves)[:3]], 10)
    again = [judge.evaluate(f, 12) for f in fens[20:50:6]]
    assert [(e.cp, e.pv[:3]) for e in first] == [(e.cp, e.pv[:3]) for e in again]
    moves = [m.uci() for m in list(chess.Board(fens[30]).legal_moves)[:5]]
    assert judge.score_moves(fens[30], moves, 10) == judge.score_moves(fens[30], moves, 10)


def test_evaluate_also_gives_the_second_best_move_score():
    ev = judge.evaluate(FEN, depth=10)
    assert ev.second_cp is not None and ev.second_cp <= ev.cp
    only = chess.Board("4k3/8/8/8/8/8/3q4/3RK3 w - - 0 1")  # White must take the queen: Rxd2 or Kxd2
    ev = judge.evaluate(only.fen(), depth=10)
    assert ev.cp > 300 and ev.second_cp > 300  # both win the queen (rook against a lone king)
    lone = chess.Board("4k3/8/8/8/8/8/3q4/4K3 w - - 0 1")  # only Kxd2 doesn't lose: one legal capture
    ev = judge.evaluate(lone.fen(), depth=10)
    assert ev.pv[0] == "e1d2" and (ev.second_cp is None or ev.second_cp < ev.cp)
