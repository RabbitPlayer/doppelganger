"""The one-sentence explanation of a mistake (rules, no engine, no AI)."""

import chess
import pytest

from app.twin import explain as rules

MASTER = 2800  # at this rating winning chances follow Lichess's formula


def explain(board, played, cp_before, cp_after, best_line, reply_line, rating=MASTER, **better):
    return rules.explain(board, played, cp_before, cp_after, best_line, reply_line, rating, **better)


QUIET = chess.STARTING_FEN  # a calm position for the "worse" sentences: e4 hangs nothing


# Positions from the friend's game (tests/fixtures.py REVIEW_GAME), White to move.
def test_hanging_moved_piece_friend_game_48_rh7():
    board = chess.Board("2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48")  # before 48.Rh7
    kind, text = explain(board, "g7h7", 579, -591, ["c5b6"], ["b6c5", "d4c4", "f6h7"])
    assert kind == "hanging_moved"
    assert text == "This put your rook on h7 where your twin's knight can take it for free."


def test_other_piece_left_hanging_friend_game_12_bb5():
    board = chess.Board("rnb1kb1r/ppp3pp/5p2/6Nn/8/2NB3P/PPPP2P1/R1B1K2R w KQkq - 0 12")  # before 12.Bb5+
    kind, text = explain(board, "d3b5", 6, -422, ["g5h7"], ["c7c6", "b5c4", "f6g5"])
    assert kind == "hanging"
    assert text == "This leaves your knight on g5 attacked by your twin's pawn, so your twin wins it."


def test_missed_win_of_material_friend_game_8_e5():
    board = chess.Board("rnb1kb1r/ppp1pppp/2q2n2/8/4P3/2NB1Q1P/PPPP2P1/R1B1K1NR w KQkq - 7 8")  # before 8.e5
    best = ["d3b5", "e7e5", "b5c6", "b8c6"]
    kind, text = explain(board, "e4e5", 849, 163, best, ["c6f3", "g1f3", "f6d7"])
    assert kind == "missed_win"
    assert text == "There was a way to win your twin's queen here. Try to find it."
    _, with_better = explain(board, "e4e5", 849, 163, best, ["c6f3", "g1f3"],
                             better="d3b5", better_line=["e7e5", "b5c6", "b8c6"])
    assert with_better == "Twin +200's Bb5 wins your twin's queen."


# Made-up positions.
@pytest.mark.parametrize("cp_after, sentence", [
    (-99_999, "This lets your twin checkmate you next move."),
    (-99_998, "This lets your twin checkmate you in 2 moves."),
])
def test_allows_mate(cp_after, sentence):
    board = chess.Board("4r1k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")  # Rd7?? allows ...Re1#
    assert explain(board, "d1d7", 0, cp_after, [], ["e8e1"]) == ("allows_mate", sentence)


def test_fork():
    board = chess.Board("7k/8/8/8/1n6/3B4/8/R3K3 w Q - 0 1")  # the bishop guarded c2; Bf5 lets ...Nc2+ fork
    kind, text = explain(board, "d3f5", 0, -500, [], ["b4c2", "e1d2", "c2a1"])
    assert kind == "fork"
    assert text == "This allows Nc2+, which attacks your king and your rook at once (a fork)."


def test_missed_mate():
    board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")  # Rd8# was there; Rd2 isn't it
    kind, text = explain(board, "d1d2", 99_999, 600, ["d1d8"], [])
    assert kind == "missed_mate"
    assert text == "You had checkmate here in 1 move. Try to find it."


def test_loses_material_later_in_the_line():
    board = chess.Board("7k/8/7r/8/8/8/PP6/K4B2 w - - 0 1")  # the rook comes round to win the bishop
    kind, text = explain(board, "b2b3", 0, -300, [], ["h6f6", "a1b2", "f6f1"])
    assert kind == "loses_material"
    assert text == "This loses your bishop within a few moves."


def test_a_fair_trade_is_not_a_lost_piece():
    board = chess.Board("rnb1kb1r/ppp1pppp/2q2n2/8/4P3/2NB1Q1P/PPPP2P1/R1B1K1NR w KQkq - 7 8")
    kind, _ = explain(board, "e4e5", 200, 100, [], ["c6f3", "g1f3", "f6d7"])  # queens traded
    assert kind == "worse"


@pytest.mark.parametrize("cp_before, cp_after, sentence", [
    (1300, 112, "This threw away most of your advantage (99% → 60%)."),
    (1300, 600, "This gave away some of your advantage (99% → 90%)."),
    (0, -400, "This turned an even game into a hard one."),
    (112, -30, "This made the game harder for you (60% → 47%)."),  # still close to even: no "hard one"
    (-400, -1300, "This made a difficult position worse."),
])
def test_worse_by_winning_chances(cp_before, cp_after, sentence):
    assert explain(chess.Board(QUIET), "e2e4", cp_before, cp_after, [], []) == ("worse", sentence)


def test_explaining_as_black():
    board = chess.Board("4k3/8/4n3/8/1P6/8/8/4K3 b - - 0 1")  # ...Nc5?? walks into the white pawn on b4
    kind, text = explain(board, "e6c5", 0, -250, [], ["b4c5"])
    assert kind == "hanging_moved"
    assert text == "This put your knight on c5 where your twin's pawn can take it for free."


# Your own move's capture counts (final review findings).
def test_an_even_trade_is_not_a_hanging_piece():
    board = chess.Board("rnbqkb1r/pppp1ppp/4p3/3nP3/8/2N5/PPPP1PPP/R1BQKBNR w KQkq - 1 4")  # 4.Nxd5 exd5: knight for knight
    kind, text = explain(board, "c3d5", 50, -50, [], ["e6d5"])
    assert kind == "worse", text


def test_recapturing_with_the_pawn_did_not_miss_a_win():
    board = chess.Board("rn1qkbnr/ppp2ppp/3p4/4P3/4P3/5b2/PPP2PPP/RNBQKB1R w KQkq - 0 5")  # 5.gxf3 vs 5.Qxf3
    kind, text = explain(board, "g2f3", 100, -20, ["d1f3", "d6e5"], ["d6e5"])
    assert kind == "worse", text


def test_fork_of_two_pieces_of_the_same_kind():
    board = chess.Board("7k/8/8/8/1n6/3B4/8/R3R1K1 w - - 0 1")  # Bf5 lets ...Nc2 hit both rooks
    kind, text = explain(board, "d3f5", 0, -500, [], ["b4c2", "e1e2", "c2a1"])
    assert kind == "fork"
    assert text == "This allows Nc2, which attacks both your rooks at once (a fork)."


def test_the_winning_chances_in_the_sentence_fit_your_rating():
    sentence = explain(chess.Board(QUIET), "e2e4", 1300, 112, [], [], rating=300)[1]
    assert sentence == "This threw away most of your advantage (83% → 53%)."  # 99% → 60% for a master


def test_a_traded_queen_is_not_called_lost_when_a_bishop_is():
    # from a real game: after 22...Qh6+ 23.g5 the queens go for each other, and White is a bishop up at the end
    board = chess.Board("r1b2rk1/p3ppbp/2p3p1/4P3/3Q2P1/2N1K1Rq/P3B2P/7R b - - 2 22")
    reply = ["g4g5", "g7e5", "g5h6", "e5d4", "e3d4", "c6c5", "d4e3"]
    assert explain(board, "h3h6", 600, -150, [], reply) == ("loses_material", "This loses your bishop within a few moves.")


def test_a_queen_trade_is_not_a_missed_queen():
    # the best line trades queens and wins a bishop on the way
    board = chess.Board("3qkb2/8/8/8/8/8/8/3QK2R w K - 0 1")
    kind, text = explain(board, "e1e2", 500, 100, ["d1d8", "e8d8", "h1h8", "d8e7", "h8f8", "e7f8"], ["d8d1", "e2d1"])
    assert "queen" not in text
    winning = ["d1d8", "e8d8", "h1h8", "d8c7", "h8f8"]
    kind, text = explain(board, "e1e2", 500, 100, winning, ["d8d1", "e2d1"])
    assert (kind, text) == ("missed_win", "There was a way to win your twin's bishop here. Try to find it.")


def test_a_piece_you_can_simply_take_is_no_fork():
    # ...Qxe6 "attacks" the queen and the knight, but Qxe6 takes it right away. After all the trades a knight is lost.
    board = chess.Board("2r2r1k/p3Np1n/1q2p2Q/b7/1pbP4/PB6/1P3PPP/4R1K1 w - - 3 28")
    kind, text = explain(board, "e1e6", 300, -100, ["b3c2"], ["b6e6", "h6e6", "c4e6", "e7c8", "f8c8", "h2h4"], 1800)
    assert kind != "fork", text
