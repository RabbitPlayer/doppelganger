"""Make app/twin/theory.txt: the positions of common opening theory, for the move ratings (theory moves are never called
a mistake or a blunder).

Source: https://github.com/lichess-org/chess-openings (a.tsv ... e.tsv; public domain, CC0). Every position on the way
to a named opening counts. The list also names famous traps, and there the victim's losing move is part of the line
(1.f3 e5 2.g4?? Qh4#), so moves that lose 2+ pawns by Stockfish are left out.

From api/, with the five files in a folder (needs Stockfish, ~1 minute):
    .venv\\Scripts\\python scripts/build_theory.py FOLDER
"""

from __future__ import annotations

import csv
import io
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.twin.judge import StockfishJudge  # noqa: E402
from app.twin.move_ratings import THEORY_FILE, score_position  # noqa: E402

TOO_MUCH = 200  # centipawns: a theory move that loses this much is somebody's blunder in a trap
WORKERS = 6
HEADER = """\
# Positions of common opening theory (made by scripts/build_theory.py).
# Source: https://github.com/lichess-org/chess-openings, public domain (CC0 1.0). Thank you!
"""


def main() -> None:
    folder = Path(sys.argv[1])
    steps: dict[tuple[str, str], tuple[str, str]] = {}  # (position, position after the move) -> their full FENs
    for name in "abcde":
        with open(folder / f"{name}.tsv", encoding="utf-8") as file:
            for row in csv.DictReader(file, delimiter="\t"):
                board = chess.Board()
                for move in chess.pgn.read_game(io.StringIO(row["pgn"])).mainline_moves():
                    before, fen = board.epd(), board.fen()
                    board.push(move)
                    steps[before, board.epd()] = (fen, board.fen())
    fens = sorted({fen for pair in steps.values() for fen in pair})
    judges = [StockfishJudge() for _ in range(WORKERS)]
    if not judges[0].available:
        sys.exit("Stockfish isn't installed (api/engines/).")

    def score(worker: int) -> dict[str, int]:
        return {fen: score_position(chess.Board(fen), judges[worker]).cp for fen in fens[worker::WORKERS]}

    try:
        with ThreadPoolExecutor(WORKERS) as pool:
            cps = {fen: cp for part in pool.map(score, range(WORKERS)) for fen, cp in part.items()}
    finally:
        for judge in judges:
            judge.close()
    kept = {after for (_, after), (fen, next_fen) in steps.items() if cps[fen] + cps[next_fen] < TOO_MUCH}
    THEORY_FILE.write_text(HEADER + "\n".join(sorted(kept)) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(kept)} positions from {len(steps)} moves -> {THEORY_FILE}")


if __name__ == "__main__":
    main()
