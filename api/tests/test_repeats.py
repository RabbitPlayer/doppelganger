"""The twin avoids going back and forth (user feedback: a knight shuffled 4 times in one game), unless it's
clearly worse and a repetition draw would suit it."""

import random
from collections import Counter

import chess
import pytest

from app.twin.book import build_book
from app.twin.player import Twin, choose_move, repeats

from .fixtures import FakeMaia, game

DRAWS = 2000


def board_after(*moves: str) -> chess.Board:
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    return board


def twin(rating=1600):
    return Twin(speed="blitz", rating=rating, book=build_book([game("e4 e5")], "blitz"))  # book: only 1.e4


def share(board, maia, move, **options) -> float:
    rng = random.Random(3)
    picks = Counter(choose_move(board, twin(), "twin", maia, rng, **options).uci for _ in range(DRAWS))
    return picks[move] / DRAWS


def test_moving_a_piece_straight_back_is_a_repeat():
    board = board_after("g1f3", "a7a6")  # the twin (White) just played Nf3
    assert repeats(board, ["f3g1", "d2d4", "f3e5"]) == {"f3g1"}


def test_going_back_to_where_your_pieces_stood_a_few_moves_ago_is_a_repeat():
    # Nf3, Nc3, Ng1: now Nb1 puts all White's pieces back where they started (Black only moved pawns)
    board = board_after("g1f3", "a7a6", "b1c3", "a6a5", "f3g1", "h7h6")
    assert repeats(board, ["c3b1", "c3d5", "e2e4"]) == {"c3b1"}


def test_a_position_that_already_happened_is_a_repeat():
    board = board_after("g1f3", "g8f6", "f3g1", "f6g8")  # back to the start position
    assert "g1f3" in repeats(board, ["g1f3", "e2e4"])


def test_the_twin_rarely_moves_a_piece_straight_back():
    board, maia = board_after("g1f3", "a7a6"), FakeMaia({"f3g1": 0.6, "d2d4": 0.4})
    assert share(board, maia, "f3g1", avoid_repeats=False) == pytest.approx(0.6, abs=0.04)  # the old twin
    assert share(board, maia, "f3g1") < 0.06


def test_the_move_still_shows_maias_real_probability():
    board, maia = board_after("g1f3", "a7a6"), FakeMaia({"f3g1": 0.6, "d2d4": 0.4})
    choice = choose_move(board, twin(), "twin", maia, random.Random(1))
    assert choice.uci == "d2d4" and choice.probability == 0.4 and "40%" in choice.detail


def test_when_only_repeats_are_likely_the_twin_repeats_rather_than_play_an_odd_move():
    board = board_after("g1f3", "a7a6")
    maia = FakeMaia({"f3g1": 0.97, "a2a3": 0.01, "h2h3": 0.01, "b2b3": 0.01})  # nothing else a human would play
    assert share(board, maia, "f3g1") == 1.0


def test_when_clearly_worse_the_twin_may_repeat_a_position_for_a_draw():
    board = board_after("e2e3", "e7e6", "g1f3", "g8f6", "f3g1", "f6g8")  # Nf3 again repeats a position: towards a draw
    maia = FakeMaia({"g1f3": 0.6, "d2d4": 0.4}, win=0.2)  # Maia-2: the twin wins only 20% from here
    assert share(board, maia, "g1f3") == pytest.approx(0.6, abs=0.04)


def test_when_clearly_worse_a_shuffle_that_gets_no_draw_is_still_avoided():
    board = board_after("g1f3", "a7a6")  # Black keeps making progress: going back gets the twin nothing
    maia = FakeMaia({"f3g1": 0.6, "d2d4": 0.4}, win=0.2)
    assert share(board, maia, "f3g1") < 0.06


def test_moving_a_piece_straight_back_counts_even_after_the_opponent_took_something():
    board = board_after("e2e4", "d7d5", "b1c3", "d5e4")  # Nc3, ...dxe4: Nb1 goes straight back
    assert repeats(board, ["c3b1", "g1f3"]) == {"c3b1"}


def test_a_piece_in_danger_may_go_back():
    board = board_after("a2a3", "e7e5", "g1f3", "e5e4")  # Black's pawn now attacks the knight on f3
    assert "f3g1" not in repeats(board, ["f3g1", "f3d4"])
    maia = FakeMaia({"f3g1": 0.6, "f3d4": 0.4})
    assert share(board, maia, "f3g1") == pytest.approx(0.6, abs=0.04)


def test_moving_out_of_check_is_never_a_repeat():
    board = board_after("e2e4", "e7e5", "e1e2", "d8g5", "e2f3", "g5f4")  # Kf3, then ...Qf4+: Ke2 escapes
    assert board.is_check() and chess.Move.from_uci("f3e2") in board.legal_moves
    assert "f3e2" not in repeats(board, ["f3e2"])


def test_taking_a_piece_is_never_a_repeat():
    # 1.Nf3 d5 2.Ne5 Bf5 3.Nc3 Bg4 4.Nb1 Bf3: Nxf3 puts White's pieces back as after move 1, but it takes a bishop
    board = board_after("g1f3", "d7d5", "f3e5", "c8f5", "b1c3", "f5g4", "c3b1", "g4f3")
    assert "e5f3" not in repeats(board, ["e5f3"])
