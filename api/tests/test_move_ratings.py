"""Move ratings: Brilliant !!, Great !, Best, Good, Inaccuracy ?!, Mistake ?, Blunder ??. One set of rules for the
after-game review, the Style Report and the live badges, so they always agree. Made-up engine scores here."""

import chess

from app.twin.judge import Evaluation
from app.twin.move_ratings import rate_move, sacrifice
from app.twin.player import win_chances, win_pct

# A Greek gift: White's Bxh7+ gives up the bishop for a pawn (the king takes it).
GREEK = "r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 8"


def board(fen=chess.STARTING_FEN, *sans):
    b = chess.Board(fen)
    for san in sans:
        b.push_san(san)
    return b


MASTER = 2800  # at this rating winning chances follow Lichess's formula (win_pct)
QUIET = "4k3/pppp1ppp/8/8/8/8/PPPP1PPP/4K3 w - - 0 1"  # not an opening position: the theory rule stays out of it


def rate(b, uci, cp_before, cp_after, second=None, prob=None, rating=MASTER):
    return rate_move(b, chess.Move.from_uci(uci), Evaluation(cp_before, [], second), cp_after, rating, prob)


def label(cp_before, cp_after, rating):
    return rate(chess.Board(QUIET), "a2a3", cp_before, cp_after, rating=rating).label


def test_losing_winning_chances_gives_the_question_marks():
    b = chess.Board(QUIET)
    # 0 cp = 50% winning chances; -100 cp ~ 41%, -200 ~ 32%, -300 ~ 25%
    assert rate(b, "a2a3", 0, -60).label == "inaccuracy"  # ~5.5 points
    assert rate(b, "a2a3", 0, -120).label == "mistake"  # ~11 points
    assert rate(b, "a2a3", 0, -200).label == "mistake"  # ~18 points: a blunder loses 20+
    assert rate(b, "a2a3", 0, -300).label == "blunder"  # ~25 points
    assert [rate(b, "a2a3", 0, cp).symbol for cp in (-60, -120, -300)] == ["?!", "?", "??"]


def test_winning_chances_depend_on_the_rating():
    # Measured on 2,721 real games: a lead of 3-5 pawns scores 53-58% under 500, 81% over 2000.
    assert win_chances(0, 300) == win_chances(0, 2000) == 50
    assert 58 <= win_chances(400, 300) <= 64
    assert 75 <= win_chances(400, 2000) <= 79
    assert round(win_chances(400, MASTER), 6) == round(win_chances(400, 3500), 6) == round(win_pct(400), 6)  # never steeper than Lichess's
    assert win_chances(100_000, 300) > 99.9 and win_chances(-100_000, 300) < 0.1  # mate is mate at every rating


def test_the_same_slip_costs_a_beginner_less():
    assert [label(0, -150, rating) for rating in (300, 1100, 2000)] == ["good", "inaccuracy", "mistake"]
    assert [label(0, -900, rating) for rating in (300, 1100, 2000)] == ["blunder"] * 3  # a whole queen: always


def test_a_game_that_is_already_decided_has_no_mistakes_or_blunders():
    for rating in (300, 1500, MASTER):
        assert label(1500, 550, rating) in ("best", "good", "inaccuracy")  # still winning easily
        assert label(99_990, 900, rating) in ("best", "good", "inaccuracy")  # missed a mate, still winning easily
        assert label(-600, -99_990, rating) in ("best", "good", "inaccuracy")  # was lost anyway
    assert label(99_990, 900, 300) == "inaccuracy"  # but a big slip is still pointed out
    assert label(1500, 0, 1500) == "blunder"  # throwing the win away is a blunder
    assert label(1500, -900, 300) == "blunder"


def test_opening_theory_is_never_a_mistake_or_blunder():
    englund = board(chess.STARTING_FEN, "d4")
    assert rate(englund, "e7e5", 0, -130).label == "inaccuracy"  # 1.d4 e5, a known gambit: ~12 points
    assert rate(englund, "e7e5", 0, -400).label == "inaccuracy"
    assert rate(englund, "g7g5", 0, -400).label == "blunder"  # not theory


def test_the_blunder_inside_a_famous_trap_is_not_theory():
    fools_mate = board(chess.STARTING_FEN, "f3", "e5")
    assert rate(fools_mate, "g2g4", -70, -99_999).label == "blunder"
    noahs_ark = board(chess.STARTING_FEN, "e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6", "O-O", "Be7", "Re1", "b5",
                      "Bb3", "d6", "d4", "Nxd4", "Nxd4", "exd4")
    assert rate(noahs_ark, "d1d4", -50, -550).label == "blunder"  # 10.Qxd4? c5 and ...c4 traps the bishop


def test_close_to_the_best_move_is_best_or_good():
    b = board()
    assert rate(b, "e2e4", 30, 25).label == "best"  # under 2 points lost
    assert rate(b, "e2e4", 30, -10).label == "good"  # ~3.7 points
    assert rate(b, "e2e4", 30, 25).symbol == "" and rate(b, "e2e4", 30, 25).drop < 2


def test_the_only_good_move_is_great():
    b = board(chess.STARTING_FEN, "e4", "e5", "Nf3", "Nc6", "Bc4", "Nd4")
    # pretend: every move but the best loses 10+ points
    assert rate(b, "f3e5", 100, 100, second=-150).label == "great"
    assert rate(b, "f3e5", 100, 100, second=-150).symbol == "!"
    assert rate(b, "f3e5", 100, 100, second=60).label == "best"  # another move is about as good


def test_no_great_when_the_game_is_already_decided():
    b = board(chess.STARTING_FEN, "e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6")
    assert rate(b, "h5f7", 2000, 100_000, second=500).label == "best"  # Qxf7#: the game was won anyway
    assert rate(b, "h5f7", -2000, -2000, second=-3000).label == "best"  # lost anyway


def test_an_obvious_recapture_is_not_great():
    b = board(chess.STARTING_FEN, "e4", "d5", "exd5", "Qxd5", "Nc3", "Qe5+", "Be2", "Bg4", "d4", "Bxe2")
    assert rate(b, "g1e2", 0, 0, second=-800).label == "best"  # Nxe2 / Qxe2 / Kxe2 take back the bishop
    assert rate(b, "d1e2", 0, 0, second=-800).label == "best"


def test_a_good_sacrifice_few_would_find_is_brilliant():
    b = board(GREEK)
    assert sacrifice(b, chess.Move.from_uci("d3h7")) == (chess.BISHOP, chess.H7)
    r = rate(b, "d3h7", 150, 150, second=40, prob=0.06)
    assert (r.label, r.symbol) == ("brilliant", "!!")


def test_a_sacrifice_most_players_would_find_is_only_best():
    assert rate(board(GREEK), "d3h7", 150, 150, prob=0.40).label == "best"


def test_a_sacrifice_that_loses_chances_is_not_brilliant():
    assert rate(board(GREEK), "d3h7", 150, -150, prob=0.06).label == "blunder"


def test_no_brilliancy_when_already_winning_easily_or_losing_after_it():
    assert rate(board(GREEK), "d3h7", 1500, 1500, prob=0.06).label == "best"  # already ~100%
    assert rate(board(GREEK), "d3h7", -150, -150, prob=0.06).label == "best"  # still losing after it


def test_what_counts_as_a_sacrifice():
    start = board()
    assert sacrifice(start, chess.Move.from_uci("e2e4")) is None  # nothing given up
    trade = board(chess.STARTING_FEN, "e4", "d5", "Nc3", "Nf6", "Nf3", "Nc6")
    assert sacrifice(trade, chess.Move.from_uci("e4d5")) is None  # takes a pawn, pawn can be taken back: even
    knight_for_knight = board(chess.STARTING_FEN, "e4", "e5", "Nf3", "Nc6", "Nc3", "Nd4")
    assert sacrifice(knight_for_knight, chess.Move.from_uci("f3d4")) is None  # Nxd4 exd4: even trade
    pawn = board(chess.STARTING_FEN, "e4", "d5")
    assert sacrifice(pawn, chess.Move.from_uci("c2c4")) is None  # a pawn is too small to count
    queen = board(chess.STARTING_FEN, "e4", "e5", "Qh5", "Nc6")
    assert sacrifice(queen, chess.Move.from_uci("h5f7")) == (chess.QUEEN, chess.F7)  # Qxf7+ Kxf7: queen for a pawn
    mate = board(chess.STARTING_FEN, "e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6")
    assert sacrifice(mate, chess.Move.from_uci("h5f7")) is None  # Qxf7# : checkmate, nothing can be taken


# --- rating a whole game (same evaluations as the review) ---

from app.twin.move_ratings import rate_game  # noqa: E402

from .fixtures import FakeMaia, ScriptedJudge, fen_after, uci_moves  # noqa: E402

SANS = ["e4", "e5", "Nf3"]
ELOS = {chess.WHITE: 1500, chess.BLACK: 1600}


def scripted():
    # scores for the side to move: start +30; after 1.e4 Black is -30; after 1...e5 White is +450 (pretend 1...e5 was a slip)
    return ScriptedJudge({fen_after([]): 30, fen_after(SANS[:1]): -30, fen_after(SANS[:2]): 450,
                          fen_after(SANS): -450})


def test_rate_game_rates_every_move_from_the_movers_side():
    ratings = rate_game(uci_moves(SANS), scripted(), FakeMaia(), "blitz", ELOS)
    assert [r.label for r in ratings] == ["best", "inaccuracy", "best"]  # 1...e5 is theory: never worse


def test_rate_game_can_rate_only_some_moves():
    judge = scripted()
    ratings = rate_game(uci_moves(SANS), judge, FakeMaia(), "blitz", ELOS, plies={1})
    assert ratings[0] is None and ratings[1].label == "inaccuracy" and ratings[2] is None
    assert sorted(judge.asked) == sorted([fen_after(SANS[:1]), fen_after(SANS[:2])])


def test_rate_game_asks_maia_only_about_sacrifices():
    maia = FakeMaia()
    rate_game(uci_moves(SANS), scripted(), maia, "blitz", ELOS)
    assert maia.calls == []
    queen = ["e4", "e5", "Qh5", "Nc6", "Qxf7+"]  # gives the queen for a pawn
    rate_game(uci_moves(queen), ScriptedJudge(), maia, "blitz", ELOS)
    assert [(fen, elo) for fen, elo, _, _ in maia.calls] == [(fen_after(queen[:4]), 1500)]


def test_rate_game_without_an_engine_is_none():
    class NoEngine:
        def evaluate(self, fen, depth):
            return None

    assert rate_game(uci_moves(SANS), NoEngine(), FakeMaia(), "blitz", ELOS) is None


def test_leaving_a_piece_that_was_already_attacked_is_not_a_sacrifice():
    # Found in real games: a knight attacked for several moves, and every quiet move "gave it up" again.
    hanging = chess.Board("4k3/8/8/8/6p1/5N2/8/Q3K3 w - - 0 1")  # the g4 pawn already attacks the knight on f3
    assert sacrifice(hanging, chess.Move.from_uci("a1a2")) is None  # a queen move elsewhere: nothing new given up
    two_pawns = chess.Board("4k3/8/8/6p1/6p1/5N2/8/Q3K3 w - - 0 1")
    assert sacrifice(two_pawns, chess.Move.from_uci("f3h4")) is None  # from one attacked square to another
    # but newly offering something else still counts, even with that knight hanging
    pawn_d6 = chess.Board("4k3/8/3p4/8/6p1/5N2/8/Q3K3 w - - 0 1")
    assert sacrifice(pawn_d6, chess.Move.from_uci("a1e5")) == (chess.QUEEN, chess.E5)  # Qe5+ dxe5
