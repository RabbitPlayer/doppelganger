import chess
import pytest

from app.twin.evaluate import markdown_report, measure, measure_levels, split_games, your_positions

from .fixtures import FakeJudge, game


class AlphabeticalMaia:
    """Fake Maia whose favourite move is always the alphabetically first legal move (e.g. a2a3),
    which is never what our test player plays. Every other move shares the rest equally."""

    def move_probs_many(self, items, speed):
        out = []
        for fen, _, _ in items:
            legal = sorted(m.uci() for m in chess.Board(fen).legal_moves)
            probs = {legal[0]: 0.5}
            probs.update({m: 0.5 / (len(legal) - 1) for m in legal[1:]})
            out.append(probs)
        return out


def test_newest_tenth_is_held_out():
    games = [game("e4", played_at=t) for t in range(20)]
    train, test = split_games(games)
    assert [g.played_at for g in test] == [19, 18]
    assert len(train) == 18 and all(g.played_at < 18 for g in train)


def test_at_least_one_game_is_held_out():
    train, test = split_games([game("e4", played_at=1), game("d4", played_at=2)])
    assert len(test) == 1 and test[0].played_at == 2


def test_only_your_moves_are_tested():
    positions = your_positions([game("e4 e5 Nf3 Nc6 Bb5", color="black")], [])
    assert [p.actual for p in positions] == ["e7e5", "b8c6"]


def test_move_match_numbers_by_hand():
    # 9 older games: always 1.e4 e5 2.Nf3 Nc6. Newest game (hidden): same, then 3.Bb5.
    train = [game("e4 e5 Nf3 Nc6", played_at=t) for t in range(9)]
    hidden = game("e4 e5 Nf3 Nc6 Bb5", played_at=100)
    result = measure(train + [hidden], AlphabeticalMaia())

    assert (result["train_games"], result["test_games"], result["positions"]) == (9, 1, 3)
    # e4 and Nf3 are in the book and match; Bb5 is past the book and Maia's favourite is a2a3.
    assert result["twin_pct"] == pytest.approx(66.7)
    assert result["maia_pct"] == 0
    assert (result["book_positions"], result["book_twin_pct"], result["book_maia_pct"]) == (2, 100.0, 0.0)
    # Bb5 gets 0.5/(n-1) from Maia, below 2%, so the twin would never sample it.
    assert result["twin_sampled_pct"] == pytest.approx(66.7)
    # Random: average of 1/legal moves in the three positions.
    boards = [chess.Board()]
    for sans in ("e4 e5", "e4 e5 Nf3 Nc6"):
        b = chess.Board()
        for san in sans.split():
            b.push_san(san)
        boards.append(b)
    expected_random = 100 * sum(1 / b.legal_moves.count() for b in boards) / 3
    assert result["random_pct"] == pytest.approx(expected_random, abs=0.05)
    assert result["small_sample"] is True


def test_levels_with_and_without_the_safety_check():
    train = [game("e4 e5 Nf3 Nc6", rating=1500, played_at=t) for t in range(9)]
    hidden = game("e4 e5 Nf3 Nc6 Bb5", rating=1500, played_at=100)

    class Recording(AlphabeticalMaia):
        asked = set()

        def move_probs_many(self, items, speed):
            self.asked |= {(a, b) for _, a, b in items}
            return super().move_probs_many(items, speed)

    maia = Recording()
    quiet = measure_levels(train + [hidden], maia, FakeJudge())
    assert maia.asked == {(1600, 1500), (1700, 1500)}  # your rating +100 / +200, against your rating
    for lv in quiet:
        # e4 and Nf3 from the book match; after the book Maia's favourite a2a3 isn't Bb5.
        assert lv["plain_pct"] == lv["checked_pct"] == pytest.approx(66.7)
        assert (lv["outside_book"], lv["changed"]) == (1, 0)

    # Now a2a3 is a blunder: the check replaces it (with the next likeliest of Maia's top 5).
    flagged = measure_levels(train + [hidden], AlphabeticalMaia(), FakeJudge({"a2a3": -900}))
    assert [(lv["level"], lv["changed"], lv["changed_you_played"]) for lv in flagged] == [("plus100", 1, 0), ("plus200", 1, 0)]


def test_needs_two_games():
    with pytest.raises(ValueError):
        measure([game("e4")], AlphabeticalMaia())


def test_report_has_a_row_per_player():
    result = measure([game("e4 e5 Nf3", played_at=t) for t in range(10)], AlphabeticalMaia())
    text = markdown_report([("lichess", "alice", result), ("chesscom", "bob", result)])
    assert "| alice (Lichess) |" in text and "| bob (Chess.com) |" in text
    assert "Small sample" in text
