import chess

from app.twin.book import build_book, position_key

from .fixtures import game


def board_after(moves: str) -> chess.Board:
    board = chess.Board()
    for san in moves.split():
        board.push_san(san)
    return board


def test_counts_how_often_you_played_each_move():
    games = [
        game("e4 e5 Nf3", played_at=1),
        game("e4 c5 Nf3", played_at=2),
        game("d4 d5 c4", played_at=3),
    ]
    book = build_book(games)
    assert book.moves(chess.Board()) == {"e2e4": 2, "d2d4": 1}
    assert book.moves(board_after("e4 e5")) == {"g1f3": 1}
    assert book.games == 3


def test_only_your_own_moves_are_in_the_book():
    book = build_book([game("e4 e5 Nf3 Nc6", color="black")])
    assert book.moves(chess.Board()) is None  # White's first move was the opponent's
    assert book.moves(board_after("e4")) == {"e7e5": 1}
    assert book.moves(board_after("e4 e5 Nf3")) == {"b8c6": 1}
    assert len(book) == 2


def test_white_and_black_games_dont_mix():
    book = build_book([game("e4 e5", color="white"), game("e4 c5", color="black")])
    assert book.moves(chess.Board()) == {"e2e4": 1}
    assert book.moves(board_after("e4")) == {"c7c5": 1}  # only the black game's reply


def test_stops_after_the_opening():
    book = build_book([game("e4 e5 Nf3 Nc6 Bb5 a6")], max_ply=4)
    assert book.moves(board_after("e4 e5")) == {"g1f3": 1}
    assert book.moves(board_after("e4 e5 Nf3 Nc6")) is None  # 5th half-move: past the book


def test_different_move_orders_reaching_the_same_position_share_an_entry():
    book = build_book([game("Nf3 Nf6 d4 d5 c4", played_at=1), game("d4 Nf6 Nf3 d5 c4", played_at=2)])
    a, b = board_after("Nf3 Nf6 d4 d5"), board_after("d4 Nf6 Nf3 d5")
    assert position_key(a) == position_key(b)
    assert book.moves(a) == {"c2c4": 2}


def test_uses_only_the_chosen_time_control():
    games = [game("e4 e5", speed="blitz", played_at=i) for i in range(20)]
    games += [game("d4 d5", speed="bullet", played_at=100 + i) for i in range(20)]
    blitz = build_book(games, "blitz")
    assert blitz.moves(chess.Board()) == {"e2e4": 20}
    assert not blitz.all_speeds and blitz.games == 20


def test_falls_back_to_all_games_when_a_time_control_has_few():
    games = [game("e4 e5", speed="blitz", played_at=i) for i in range(20)]
    games += [game("d4 d5", speed="rapid", played_at=100 + i) for i in range(3)]
    rapid = build_book(games, "rapid")
    assert rapid.all_speeds and rapid.games == 23
    assert rapid.moves(chess.Board()) == {"e2e4": 20, "d2d4": 3}


def test_damaged_game_record_is_skipped_safely():
    bad = game("e4 e5 Nf3")
    bad.moves = ["e4", "e5", "Qx9", "Nc6"]
    book = build_book([bad])
    assert book.moves(chess.Board()) == {"e2e4": 1}
    assert len(book) == 1
