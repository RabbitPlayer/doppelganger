"""The review also celebrates your best moves: Brilliant !! and Great ! (same rules as the live move ratings)."""

import chess

from app.twin.book import build_book
from app.twin.player import Twin
from app.twin.review import review_game

from .fixtures import FakeMaia, ScriptedJudge, fen_after, game, uci_moves

TWIN = Twin(speed="blitz", rating=1600, book=build_book([game("e4 e5")], "blitz"))
# 3.Qxf7+ gives the queen for a pawn; the made-up engine says it's the best move anyway (a brilliant sacrifice),
# and 2.Qh5 was the only good move (every other move would have lost 10+ points).
SANS = ["e4", "e5", "Qh5", "Nc6", "Qxf7+", "Kxf7"]
MOVES = uci_moves(SANS)


def pos(ply):
    return fen_after(SANS[:ply])


def judge():
    return ScriptedJudge({pos(2): 100, pos(3): -100, pos(4): 150, pos(5): -150}, seconds={pos(2): -200})


def maia(prob=0.03):
    return FakeMaia(by_fen={pos(4): {"h5f7": prob, "h5e2": 1 - prob}})  # elsewhere: every legal move alike


def test_brilliant_and_great_moves_are_highlighted_with_a_sentence():
    review = review_game(MOVES, chess.WHITE, TWIN, maia(), judge())
    assert [(h.ply, h.san, h.label, h.symbol) for h in review.highlights] == [
        (2, "Qh5", "great", "!"), (4, "Qxf7+", "brilliant", "!!")]
    brilliant = review.highlights[1]
    assert brilliant.move_number == 3 and brilliant.fen == pos(4)
    # "offered": the other side may decline it (a fork the engine wouldn't take still counts)
    assert "You offered your queen" in brilliant.explanation and "only 3% of players" in brilliant.explanation
    assert "only good move" in review.highlights[0].explanation


def test_a_sacrifice_many_players_would_play_is_not_brilliant():
    review = review_game(MOVES, chess.WHITE, TWIN, maia(prob=0.5), judge())
    assert [h.label for h in review.highlights] == ["great"]


def test_only_your_moves_and_only_the_new_part_are_highlighted():
    assert review_game(MOVES, chess.BLACK, TWIN, maia(), judge()).highlights == []
    assert [h.ply for h in review_game(MOVES, chess.WHITE, TWIN, maia(), judge(), from_ply=3).highlights] == [4]


def test_each_position_is_scored_once():
    j = judge()
    review_game(MOVES, chess.WHITE, TWIN, maia(), j)
    assert len(j.asked) == len(set(j.asked))


def test_a_very_rare_brilliant_move_reads_well():
    from app.twin.move_ratings import MoveRating
    from app.twin.review import brilliant_sentence

    rare = MoveRating("brilliant", "!!", 0.0, 60.0, 61.0, sacrificed="rook", maia_prob=0.001)
    assert "Maia-2 thinks fewer than 1% of players rated" in brilliant_sentence(rare, 1500)
