"""Keeps built twins in memory for the web server, so each move is answered instantly."""

from __future__ import annotations

import random
import threading
import time
from collections import Counter, OrderedDict
from collections.abc import Callable

import chess

from ..importers import Game
from ..report import SPEED_ORDER
from .book import MIN_SPEED_GAMES
from .maia import MoveModel, model_type
from .player import LEVELS, Choice, GameOver, Twin, choose_move, level_info, make_twin

REFRESH_SECONDS = 60 * 60  # opening the play page rebuilds a twin older than this (new games)
MAX_TWINS = 50  # players kept in memory
MAX_MOVES = 600


class BadMove(ValueError):
    """The game sent by the browser isn't valid (unknown time control, illegal move, ...)."""


class TwinService:
    def __init__(self, load_games: Callable[[str, str], list[Game]], maia: MoveModel):
        self.load_games = load_games
        self.maia = maia
        self._players: OrderedDict[tuple[str, str], tuple[float, list[Game], dict[str, Twin]]] = OrderedDict()
        self._lock = threading.Lock()

    def _player(self, platform: str, username: str, refresh: bool) -> tuple[list[Game], dict[str, Twin]]:
        key = (platform, username.lower())
        with self._lock:
            cached = self._players.get(key)
            if cached and not (refresh and time.time() - cached[0] > REFRESH_SECONDS):
                self._players.move_to_end(key)
                return cached[1], cached[2]
        games = self.load_games(platform, username)  # may download; outside our lock
        speeds = sorted({g.speed for g in games}, key=lambda s: SPEED_ORDER.index(s) if s in SPEED_ORDER else 99)
        twins = {speed: make_twin(games, speed) for speed in speeds}
        with self._lock:
            self._players[key] = (time.time(), games, twins)
            self._players.move_to_end(key)
            while len(self._players) > MAX_TWINS:
                self._players.popitem(last=False)
        return games, twins

    def info(self, platform: str, username: str) -> dict:
        """Everything the play page needs to set up a game."""
        games, twins = self._player(platform, username, refresh=True)
        if not games:
            return {"player": {"platform": platform, "username": username}, "empty": True}
        counts = Counter(g.speed for g in games)
        speeds = [
            {
                "speed": speed,
                "label": speed.title(),
                "rating": twin.rating,
                "games": counts[speed],
                "book_games": twin.book.games,
                "book_uses_all_games": twin.book.all_speeds,
                "model": model_type(speed),
                "levels": level_info(twin.rating),
            }
            for speed, twin in twins.items()
        ]
        default = max(speeds, key=lambda s: s["games"])["speed"]
        self.warm_up(default)
        return {
            "player": {"platform": platform, "username": username},
            "games": len(games),
            "min_speed_games": MIN_SPEED_GAMES,
            "speeds": speeds,
            "default_speed": default,
        }

    def warm_up(self, speed: str) -> None:
        """Load the Maia-2 model in the background while the player sets up the game,
        so the first Maia move doesn't wait for it (a few seconds)."""
        load = getattr(self.maia, "load", None)
        if load is not None:
            threading.Thread(target=load, args=(speed,), daemon=True).start()

    def move(
        self,
        platform: str,
        username: str,
        speed: str,
        level: str,
        moves: list[str],
        rng: random.Random | None = None,
    ) -> Choice:
        """The twin's next move after `moves` (UCI, from the starting position)."""
        if level not in LEVELS:
            raise BadMove(f"Unknown level '{level}'.")
        if len(moves) > MAX_MOVES:
            raise BadMove("That game is too long.")
        board = chess.Board()
        for i, uci in enumerate(moves):
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                raise BadMove(f"'{uci}' isn't a move.") from None
            if move not in board.legal_moves:
                raise BadMove(f"Move {i + 1} ({uci}) isn't legal in that position.")
            board.push(move)
        _games, twins = self._player(platform, username, refresh=False)
        if speed not in twins:
            raise BadMove(f"No {speed} games for this player.")
        try:
            return choose_move(board, twins[speed], level, self.maia, rng or random.Random())
        except GameOver as exc:
            raise BadMove(str(exc)) from exc
