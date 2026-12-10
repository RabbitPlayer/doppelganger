"""Your opening book: every position from your games where it was your turn (early in the game),
and how often you played each move there.

Positions are matched by the pieces, side to move, castling rights and en-passant square
(python-chess `epd()`), not by move order, so different move orders that reach the same position
("transpositions") share one entry.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import chess

from ..importers import Game

BOOK_MAX_PLY = 30  # only the first 30 half-moves: 15 moves each
MIN_SPEED_GAMES = 20  # fewer games than this in a time control: use games from all time controls


def position_key(board: chess.Board) -> str:
    return board.epd()


@dataclass
class OpeningBook:
    positions: dict[str, Counter[str]] = field(default_factory=dict)  # position -> {uci move: times played}
    games: int = 0  # games the book was built from
    speed: str | None = None  # the time control asked for
    all_speeds: bool = False  # True when there were too few games and all time controls were used

    def moves(self, board: chess.Board) -> Counter[str] | None:
        """Your moves in this position and how often you played each, or None if it's not in your book."""
        counts = self.positions.get(position_key(board))
        if not counts:
            return None
        legal = {m.uci() for m in board.legal_moves}
        counts = Counter({uci: n for uci, n in counts.items() if uci in legal})
        return counts or None

    def __len__(self) -> int:
        return len(self.positions)


def build_book(
    games: list[Game],
    speed: str | None = None,
    max_ply: int = BOOK_MAX_PLY,
    min_games: int = MIN_SPEED_GAMES,
) -> OpeningBook:
    """Build the book from the games of one time control (or all games if speed is None)."""
    chosen = [g for g in games if g.speed == speed] if speed else list(games)
    all_speeds = speed is None or len(chosen) < min_games
    if all_speeds:
        chosen = list(games)

    positions: dict[str, Counter[str]] = {}
    for game in chosen:
        board = chess.Board()
        my_turn = chess.WHITE if game.my_color == "white" else chess.BLACK
        for san in game.moves[:max_ply]:
            try:
                move = board.parse_san(san)
            except ValueError:
                break  # damaged game record: keep what we read so far
            if board.turn == my_turn:
                positions.setdefault(position_key(board), Counter())[move.uci()] += 1
            board.push(move)
    return OpeningBook(positions=positions, games=len(chosen), speed=speed, all_speeds=all_speeds)
