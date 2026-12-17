"""Stockfish as a judge: it scores a few candidate moves so +100 / +200 can skip blunders.
It never suggests moves of its own (see player.py). Stockfish is GPL-3 and only ever runs here, on the server.

The engine lives in api/engines/stockfish/ (git-ignored; official release from
https://github.com/official-stockfish/Stockfish/releases), or set STOCKFISH_PATH.
If it isn't there, the levels still play, just without the safety check.
"""

from __future__ import annotations

import logging
import os
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.engine

ENGINE_DIR = Path(__file__).resolve().parents[2] / "engines" / "stockfish"
MATE_SCORE = 100_000
log = logging.getLogger(__name__)


def find_stockfish() -> str | None:
    if os.environ.get("STOCKFISH_PATH"):
        return os.environ["STOCKFISH_PATH"]
    found = sorted(ENGINE_DIR.glob("stockfish*.exe")) + sorted(p for p in ENGINE_DIR.glob("stockfish*") if p.suffix == "")
    found = [p for p in found if p.is_file()]
    if found:
        return str(found[0])
    return shutil.which("stockfish")


@dataclass
class Evaluation:
    cp: int  # centipawns from the side to move's view (mate = ±100,000 minus the moves to mate)
    pv: list[str]  # Stockfish's best line, in UCI
    second_cp: int | None = None  # the second-best move's score (None: only one legal move)


class StockfishJudge:
    """One Stockfish process, started on first use and shared (one question at a time).
    Every question starts from a cleared memory (a "new game"), so the same question always gets the same answer:
    otherwise earlier searches change the scores, and live move ratings and the review could disagree."""

    def __init__(self, path: str | None = None, threads: int = 1, hash_mb: int = 32):
        self.path = path or find_stockfish()
        self.options = {"Threads": threads, "Hash": hash_mb}
        self._engine: chess.engine.SimpleEngine | None = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self.path is not None

    def _start(self) -> chess.engine.SimpleEngine:
        if self._engine is None:
            self._engine = chess.engine.SimpleEngine.popen_uci(self.path)
            self._engine.configure(self.options)
        return self._engine

    def score_moves(self, fen: str, moves: list[str], depth: int) -> dict[str, int] | None:
        """Centipawns for each move from the side to move's view (mate = ±100,000), or None if the
        engine isn't available or fails (then the twin just plays without the check)."""
        if not self.available or not moves:
            return None
        board = chess.Board(fen)
        root = [chess.Move.from_uci(m) for m in moves]
        with self._lock:
            try:
                infos = self._start().analyse(
                    board, chess.engine.Limit(depth=depth), multipv=len(root), root_moves=root, game=object()
                )
            except (chess.engine.EngineError, chess.engine.EngineTerminatedError, OSError) as error:
                log.warning("Stockfish failed (%s); playing without the safety check", error)
                self.close()
                return None
        scores = {}
        for info in infos:
            if "pv" in info and "score" in info:
                scores[info["pv"][0].uci()] = info["score"].pov(board.turn).score(mate_score=MATE_SCORE)
        return scores or None

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        """How good a whole position is for the side to move, and Stockfish's best line from it
        (used to review a finished game). None if the engine isn't available or fails."""
        if not self.available:
            return None
        board = chess.Board(fen)
        with self._lock:
            try:
                infos = self._start().analyse(board, chess.engine.Limit(depth=depth), multipv=2, game=object())
            except (chess.engine.EngineError, chess.engine.EngineTerminatedError, OSError) as error:
                log.warning("Stockfish failed (%s); no review", error)
                self.close()
                return None
        if not infos or "score" not in infos[0]:
            return None
        cps = [i["score"].pov(board.turn).score(mate_score=MATE_SCORE) for i in infos if "score" in i]
        return Evaluation(cp=cps[0], pv=[m.uci() for m in infos[0].get("pv", [])], second_cp=cps[1] if len(cps) > 1 else None)

    def close(self) -> None:
        if self._engine is not None:
            try:
                self._engine.quit()
            except Exception:
                pass
            self._engine = None


_shared: StockfishJudge | None = None


def shared_judge() -> StockfishJudge:
    global _shared
    if _shared is None:
        _shared = StockfishJudge()
    return _shared
