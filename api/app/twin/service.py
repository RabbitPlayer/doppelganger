"""Keeps built twins in memory for the web server, so each move is answered instantly."""

from __future__ import annotations

import random
import threading
import time
from collections import Counter, OrderedDict
from collections.abc import Callable

import chess

from ..importers import Game
from ..lang import t
from ..report import SPEED_ORDER
from .book import MIN_SPEED_GAMES
from .brilliant import find_brilliant, save_brilliant, saved_brilliant, with_sentences
from .evaluate import measure, save_quality, saved_quality
from .maia import MoveModel, model_type
from .move_ratings import MoveRating, ScoreCache, rate_game
from .player import DEFAULT_RATING, LEVELS, Choice, GameOver, Twin, choose_move, level_info, make_twin
from .review import BETTER_LEVEL, PositionJudge, Review, TryResult, review_game, try_move

REFRESH_SECONDS = 60 * 60  # opening the play page rebuilds a twin older than this (new games)
MAX_TWINS = 50  # players kept in memory
MAX_MOVES = 600


class BadMove(ValueError):
    """The game sent by the browser isn't valid (unknown time control, illegal move, ...)."""


class NoEngine(RuntimeError):
    """The review needs Stockfish, and it isn't installed on the server."""


class TwinService:
    def __init__(
        self,
        load_games: Callable[[str, str], list[Game]],
        maia: MoveModel,
        background: bool = True,
        judge: PositionJudge | None = None,
    ):
        self.load_games = load_games
        self.maia = maia
        # Stockfish: the +100 / +200 safety check, the review and the move ratings; None = not installed
        self.judge = ScoreCache(judge) if judge is not None else None
        self.background = background  # tests run the quality check right away instead of in a thread
        self._players: OrderedDict[tuple[str, str], tuple[float, list[Game], dict[str, Twin]]] = OrderedDict()
        self._lock = threading.Lock()
        self._measuring: set[tuple[str, str]] = set()
        self._failed: dict[tuple[str, str], str] = {}  # what went wrong (the error's name)
        self._finding: set[tuple[str, str]] = set()  # brilliant moves being looked for
        self._find_failed: dict[tuple[str, str], str] = {}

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
                "levels": level_info(twin.rating, engine=self.judge is not None),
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
            "safety_check": self.judge is not None,  # +100 / +200 skip blunders (needs Stockfish)
            "quality": self.quality(platform, username),
        }

    def quality(self, platform: str, username: str) -> dict:
        """Move-match result: {"status": "done", ...numbers}, or "measuring", "too_few_games", "failed".
        Starts measuring (about a minute) if there's no result from the last day."""
        key = (platform, username.lower())
        saved = saved_quality(platform, username)
        if saved:
            return {"status": "done", **saved}
        with self._lock:
            if key in self._measuring:
                return {"status": "measuring"}
            if key in self._failed:
                return {"status": "failed", "message": t(f"Couldn't measure move-match ({self._failed[key]}).",
                                                          f"Не получилось измерить сходство ({self._failed[key]}).")}
            cached = self._players.get(key)
            if cached is None:
                return {"status": "not_started"}
            games = cached[1]
            if len(games) < 2:
                return {"status": "too_few_games"}
            self._measuring.add(key)

        def run() -> None:
            try:
                save_quality(platform, username, measure(games, self.maia))
            except Exception as exc:  # shown on the page instead of the numbers
                with self._lock:
                    self._failed[key] = type(exc).__name__
            finally:
                with self._lock:
                    self._measuring.discard(key)

        if self.background:
            threading.Thread(target=run, daemon=True).start()
            return {"status": "measuring"}
        run()
        return self.quality(platform, username)

    def brilliant(self, platform: str, username: str) -> dict:
        """Brilliant moves in your newest games: {"status": "done", "count", "games", "moves"}, or "measuring",
        "no_engine", "failed". Starts looking (in the background) if there's no result from the last day."""
        key = (platform, username.lower())
        saved = saved_brilliant(platform, username)
        if saved:
            return {"status": "done", **with_sentences(saved)}
        if self.judge is None:
            return {"status": "no_engine"}
        with self._lock:
            if key in self._finding:
                return {"status": "measuring"}
            if key in self._find_failed:  # said once; the next visit tries again
                error = self._find_failed.pop(key)
                return {"status": "failed", "message": t(f"Couldn't look for brilliant moves ({error}).",
                                                          f"Не получилось поискать блестящие ходы ({error}).")}
            self._finding.add(key)

        def run() -> None:
            try:
                save_brilliant(platform, username, find_brilliant(self.load_games(platform, username), self.maia,
                                                                  self.judge))
            except Exception as exc:  # the report then just leaves the count out
                with self._lock:
                    self._find_failed[key] = type(exc).__name__
            finally:
                with self._lock:
                    self._finding.discard(key)

        if self.background:
            threading.Thread(target=run, daemon=True).start()
            return {"status": "measuring"}
        run()
        return self.brilliant(platform, username)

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
        board = self._replay(moves)
        twin = self._twin(platform, username, speed)
        try:
            return choose_move(board, twin, level, self.maia, rng or random.Random(), judge=self.judge)
        except GameOver as exc:
            raise BadMove(str(exc)) from exc

    def review(self, platform: str, username: str, speed: str, you: str, moves: list[str], from_ply: int = 0) -> Review:
        """The after-game review of a finished game (`you`: "white" or "black", the human's side)."""
        self._replay(moves)
        twin = self._twin(platform, username, speed)
        if self.judge is None:
            return Review("no_engine", twin.elo(BETTER_LEVEL), [])
        color = chess.WHITE if you == "white" else chess.BLACK
        return review_game(moves, color, twin, self.maia, self.judge, from_ply)

    def rate(self, platform: str, username: str, speed: str, moves: list[str],
             plies: list[int] | None = None) -> dict[int, MoveRating] | None:
        """Live move ratings: a rating for the moves at `plies` (default: all), yours and the twin's, by the review's
        rules and depth. None if the engine stopped (it restarts on the next question)."""
        self._replay(moves)
        twin = self._twin(platform, username, speed)
        if self.judge is None:
            raise NoEngine(t("Move ratings need the chess engine on the server.",
                             "Для оценки ходов на сервере нужен шахматный движок."))
        elos = {chess.WHITE: twin.rating, chess.BLACK: twin.rating}  # as in the review, so they agree
        wanted = None if plies is None else set(plies)
        ratings = rate_game(moves, self.judge, self.maia, twin.speed, elos, plies=wanted)
        if ratings is None:
            return None
        return {ply: r for ply, r in enumerate(ratings) if r is not None}

    def try_move(self, platform: str, username: str, speed: str | None, fen: str, move: str, played: str) -> TryResult:
        """Judge a "Try again" move in a review moment's position, by the winning chances at the player's rating
        (`speed`: the game's time control; a page opened before it was sent gets an average rating)."""
        if self.judge is None:
            raise NoEngine(t("The review needs the chess engine on the server.",
                             "Для разбора на сервере нужен шахматный движок."))
        rating = self._twin(platform, username, speed).rating if speed else DEFAULT_RATING
        try:
            result = try_move(fen, move, played, self.judge, rating)
        except ValueError as exc:
            raise BadMove(str(exc)) from exc
        if result is None:  # installed, but it stopped (crashed); it starts again on the next question
            raise NoEngine(t("The chess engine stopped while checking your move. Please try again.",
                             "Шахматный движок остановился во время проверки хода. Попробуй ещё раз."))
        return result

    def _replay(self, moves: list[str]) -> chess.Board:
        """The position after `moves` (UCI, from the start), checking every move is legal."""
        if len(moves) > MAX_MOVES:
            raise BadMove(t("That game is too long.", "Слишком длинная партия."))
        board = chess.Board()
        for i, uci in enumerate(moves):
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                raise BadMove(t(f"'{uci}' isn't a move.", f"«{uci}» не похоже на ход.")) from None
            if move not in board.legal_moves:
                raise BadMove(t(f"Move {i + 1} ({uci}) isn't legal in that position.",
                                f"Ход {i + 1} ({uci}) в этой позиции невозможен."))
            board.push(move)
        return board

    def _twin(self, platform: str, username: str, speed: str) -> Twin:
        _games, twins = self._player(platform, username, refresh=False)
        if speed not in twins:
            raise BadMove(t(f"No {speed} games for this player.", "У этого игрока нет партий с таким контролем времени."))
        return twins[speed]
