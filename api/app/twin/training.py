"""Fix your mistakes: finds them in the background, and plays the two steps of training one.

Step 1, find it: a better move in the position before your mistake (any move without a question mark counts).
Step 2, prove it: keep the position for HOLD_MOVES more moves without a mistake or blunder, against a bot that plays like
a human with your opponent's rating in that game (Maia-2: no opening book, no safety check).

The server stores no training progress. Each mistake and each move of an attempt carries a token (signing.py), so only
positions from finished games can be trained here (fair play).
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable

import chess

from ..importers import CACHE_DIR, USERNAME_RE, Game
from ..lang import t
from .book import OpeningBook
from .explain import explain
from .maia import MoveModel
from .mistakes import EngineStopped, good_idea, pick, scan_game, training_games
from .move_ratings import question_mark, score_position
from .player import Twin, choose_move
from .review import PositionJudge
from .review import try_move as judge_try
from .service import BadMove, NoEngine
from .signing import GameSigner

HOLD_MOVES = 5  # moves to keep the position after the fix
RULES_VERSION = 1  # raise it when the rules for finding mistakes change: saved scans are then done again
FRESH_SECONDS = 60 * 60  # a finished scan is trusted this long before we look for new games
FACTS = ("speed", "my_rating", "opp_rating", "moves", "uci")  # what a mistake's token covers


class NotFromHere(Exception):
    """This mistake or attempt wasn't made by this server (or something in it was changed)."""


def _facts(mistake: dict) -> dict:
    return {key: mistake[key] for key in FACTS}


def _scan_file(platform: str, username: str):
    if not USERNAME_RE.match(username):  # the name becomes part of a file name
        raise ValueError("bad username")
    return CACHE_DIR / f"mistakes-{platform}-{username.lower()}.json"


def _read_scan(platform: str, username: str) -> dict:
    """{"games": {game id: its mistakes}, "order": [ids, newest first], "finished_at": seconds or 0}"""
    empty = {"version": RULES_VERSION, "games": {}, "order": [], "finished_at": 0}
    try:
        saved = json.loads(_scan_file(platform, username).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    return saved if saved.get("version") == RULES_VERSION else empty


def _write_scan(platform: str, username: str, scan: dict) -> None:
    path = _scan_file(platform, username)
    path.parent.mkdir(exist_ok=True)
    fresh = path.with_suffix(".tmp")  # written aside first, so nobody ever reads half a file
    fresh.write_text(json.dumps(scan), encoding="utf-8")
    fresh.replace(path)


class Turns:
    """A lock that lets waiting threads in by order of arrival. With an ordinary lock, the scan that just finished a
    game could take the next turn again and again, and a second player would wait for all 20 of the first one's games."""

    def __init__(self):
        self._condition = threading.Condition()
        self._next, self._now = 0, 0

    def __enter__(self):
        with self._condition:
            mine = self._next
            self._next += 1
            self._condition.wait_for(lambda: self._now == mine)

    def __exit__(self, *_error):
        with self._condition:
            self._now += 1
            self._condition.notify_all()


class TrainingService:
    def __init__(self, load_games: Callable[[str, str], list[Game]], maia: MoveModel, judge: PositionJudge | None,
                 signer: GameSigner, background: bool = True):
        self.load_games = load_games
        self.maia = maia
        self.judge = judge
        self.signer = signer
        self.background = background  # tests scan right away instead of in a thread
        self._lock = threading.Lock()
        self._turns = Turns()  # one game at a time, so live games still get quick answers; players take turns
        self._scanning: dict[tuple[str, str], dict] = {}  # the scan so far
        self._failed: set[tuple[str, str]] = set()

    # ---------------------------------------------------------------- finding them

    def mistakes(self, platform: str, username: str) -> dict:
        """{"status": "scanning" / "done" / "failed" / "no_engine", "games_done", "games_total", "mistakes"}.
        Starts a scan if the last one is older than an hour; only games not scanned before are looked at."""
        if self.judge is None:
            return {"status": "no_engine", "games_done": 0, "games_total": 0, "mistakes": []}
        key = (platform, username.lower())
        running = self._running_or_failed(key)
        if running:
            return self._answer(platform, username, *running)
        scan = _read_scan(platform, username)
        if time.time() - scan["finished_at"] < FRESH_SECONDS:
            return self._answer(platform, username, "done", scan)

        games = training_games(self.load_games(platform, username))  # may download; outside our lock
        ids = [g.id for g in games]
        scan = {"version": RULES_VERSION, "order": ids, "finished_at": 0,
                "games": {i: found for i, found in scan["games"].items() if i in ids}}
        with self._lock:
            if key in self._scanning:  # another visit started it meanwhile
                return self._answer(platform, username, "scanning", self._scanning[key])
            self._scanning[key] = scan
        if self.background:
            threading.Thread(target=self._scan, args=(platform, username, games), daemon=True).start()
            return self._answer(platform, username, "scanning", scan)
        self._scan(platform, username, games)
        running = self._running_or_failed(key)
        return self._answer(platform, username, *(running or ("done", _read_scan(platform, username))))

    def _running_or_failed(self, key: tuple[str, str]) -> tuple[str, dict] | None:
        with self._lock:
            if key in self._scanning:
                return "scanning", self._scanning[key]
            if key in self._failed:  # said once; the next visit goes on where it stopped
                self._failed.discard(key)
                return "failed", _read_scan(*key)
        return None

    def _scan(self, platform: str, username: str, games: list[Game]) -> None:
        key = (platform, username.lower())
        with self._lock:
            scan = self._scanning[key]
        try:
            for game in games:
                if game.id in scan["games"]:
                    continue
                with self._turns:
                    found = scan_game(game, self.maia, self.judge)
                # a new dict each time: a visit may be reading the old one right now
                scan = {**scan, "games": {**scan["games"], game.id: found}}
                _write_scan(platform, username, scan)
                with self._lock:
                    self._scanning[key] = scan
            _write_scan(platform, username, {**scan, "finished_at": time.time()})
        except Exception:  # the page offers to try again; finished games stay saved
            with self._lock:
                self._failed.add(key)
        finally:
            with self._lock:
                self._scanning.pop(key, None)

    def _answer(self, platform: str, username: str, status: str, scan: dict) -> dict:
        found = pick([scan["games"][i] for i in scan["order"] if i in scan["games"]])
        return {
            "status": status, "games_done": len(scan["games"]), "games_total": len(scan["order"]),
            "mistakes": [{**m, "token": self.signer.sign_mistake(platform, username, _facts(m))} for m in found],
        }

    # ---------------------------------------------------------------- training one

    def known(self, platform: str, username: str, mistake: dict) -> dict:
        """The mistake the browser sent back, if this server found it for this player and nothing was changed."""
        if not self.signer.check_mistake(mistake["token"], platform, username, _facts(mistake)):
            raise NotFromHere
        return mistake

    def _engine(self) -> PositionJudge:
        if self.judge is None:
            raise NoEngine(t("Training needs the chess engine on the server.",
                             "Для тренировки на сервере нужен шахматный движок."))
        return self.judge

    def try_move(self, mistake: dict, move: str) -> dict:
        """Step 1. "outcome": None (not good yet), "go" (good: the bot has answered) or "passed" (it ended the game)."""
        judge, board = self._engine(), _board(mistake["moves"])
        try:
            result = judge_try(board.fen(), move, mistake["uci"], judge, mistake["my_rating"])
        except ValueError as exc:
            raise BadMove(str(exc)) from exc
        if result is None:
            raise _stopped()
        answer = {"verdict": result.verdict, "message": result.message, "san": result.san, "outcome": None,
                  "reply": None, "token": None}
        if result.verdict != "good":
            return answer
        board.push_uci(move)
        if _over(board):
            return {**answer, "outcome": "passed"}
        return {**answer, **self._bot_answers(mistake, board, self.signer.new_game_id())}

    def show(self, mistake: dict) -> dict:
        """"Show me a move": the good move Twin +200 would most likely play."""
        board = _board(mistake["moves"])
        try:
            uci = good_idea(board, mistake["my_rating"], mistake["speed"], self.maia, self._engine(), mistake["uci"])
        except EngineStopped as exc:
            raise _stopped() from exc
        if uci is None:  # can't happen with the same rules; if they changed since, don't invent a move
            raise BadMove(t("There's no move to show here any more. Skip this one.",
                            "Для этой позиции больше нет подсказки. Пропусти её."))
        return {"uci": uci, "san": board.san(chess.Move.from_uci(uci))}

    def move(self, mistake: dict, moves: list[str], token: str | None) -> dict:
        """Step 2: your newest move (the last of `moves`). "outcome": "go" (the bot has answered), "passed" or
        "stopped" (a mistake, or you were checkmated). "kept": how many of the HOLD_MOVES are done."""
        judge = self._engine()
        attempt = self.signer.check_attempt(token, mistake["token"], moves[:-1]) if moves else None
        if attempt is None:
            raise NotFromHere
        board = _board(moves[:-1])
        try:
            move = chess.Move.from_uci(moves[-1])
        except ValueError:
            move = None
        if move not in board.legal_moves:
            raise BadMove(t("That move isn't legal here.", "Такой ход здесь невозможен."))
        after = board.copy()
        after.push(move)
        before_ev, after_ev = score_position(board, judge), score_position(after, judge)
        if before_ev is None or after_ev is None:
            raise _stopped()
        rating, cp_after = mistake["my_rating"], -after_ev.cp
        label = question_mark(board, move, before_ev.cp, cp_after, rating)
        # the game before, the fix and the bot's answer, then pairs: your move, its answer
        kept = (len(moves) - len(mistake["moves"]) - 1) // 2
        answer = {"label": label, "san": board.san(move), "kept": kept, "message": None, "reply": None, "token": None}
        if label in ("mistake", "blunder"):
            _, sentence = explain(board, moves[-1], before_ev.cp, cp_after, before_ev.pv, after_ev.pv, rating,
                                  opponent="opponent")
            return {**answer, "outcome": "stopped", "kept": kept - 1, "message": sentence}
        if kept >= HOLD_MOVES or _over(after):
            return {**answer, "outcome": "passed"}
        return {**answer, **self._bot_answers(mistake, after, attempt)}

    def _bot_answers(self, mistake: dict, board: chess.Board, attempt: str) -> dict:
        """The bot's move in `board`, with the token for your next one. It can also end the game."""
        rating = mistake["opp_rating"]
        bot = Twin(speed=mistake["speed"], rating=rating, book=OpeningBook())
        moves = [m.uci() for m in board.move_stack]
        rng = self.signer.attempt_rng(attempt, mistake["token"], moves)
        choice = choose_move(board, bot, "twin", self.maia, rng, judge=self.judge)
        board.push_uci(choice.uci)
        reply = {"uci": choice.uci, "san": choice.san}
        if board.is_checkmate():
            return {"outcome": "stopped", "reply": reply,
                    "message": t("Your opponent checkmated you.", "Соперник ставит тебе мат.")}
        if _over(board):  # a draw, and you made no mistake
            return {"outcome": "passed", "reply": reply}
        return {"outcome": "go", "reply": reply,
                "token": self.signer.sign_attempt(attempt, mistake["token"], [*moves, choice.uci])}


def _board(moves: list[str]) -> chess.Board:
    """Only used for moves this server has signed, so they're all legal."""
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    return board


def _over(board: chess.Board) -> bool:
    """The game has really ended (not a draw someone could only claim), as in the review and on the website."""
    return board.is_game_over() or board.is_repetition(3) or board.is_fifty_moves()


def _stopped() -> NoEngine:
    return NoEngine(t("The chess engine stopped while checking your move. Please try again.",
                      "Шахматный движок остановился во время проверки хода. Попробуй ещё раз."))
