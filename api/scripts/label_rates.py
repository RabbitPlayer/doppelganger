"""Move ratings: how often does each label (Best ... Blunder) appear on real games?

Two steps (from api/; needs Stockfish and the Maia-2 files):

    collect: the newest games of each account, every position scored by Stockfish (both players' moves).
        .venv\\Scripts\\python scripts/label_rates.py collect chesscom:NAME:blitz ... --games 40 --out labels.json

    show: from that file, with no engine time: the labels by the current rules, per 100 of the player's own moves.
        .venv\\Scripts\\python scripts/label_rates.py show labels.json

Account names stay in the output file (keep it outside the repo); the printout only shows ratings.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.importers import load_games  # noqa: E402
from app.twin.judge import Evaluation, StockfishJudge  # noqa: E402
from app.twin.move_ratings import RATING_DEPTH, rate_game, sacrifice, score_position  # noqa: E402
from app.twin.player import DEFAULT_RATING  # noqa: E402

LABELS = ["brilliant", "great", "best", "good", "inaccuracy", "mistake", "blunder"]


class AtDepth:
    """Asks the engine at another depth than the rules' own (to check the scores themselves)."""

    def __init__(self, judge: StockfishJudge, depth: int):
        self.judge, self.depth = judge, depth

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        return self.judge.evaluate(fen, self.depth)


def _boards(sans: list[str]) -> tuple[list[chess.Board], list[str]]:
    board, boards, moves = chess.Board(), [chess.Board()], []
    for san in sans:
        try:
            move = board.parse_san(san)
        except ValueError:
            break
        board.push(move)
        moves.append(move.uci())
        boards.append(board.copy())
    return boards, moves


def collect(accounts: list[str], games_each: int, depth: int, workers: int, out: Path) -> None:
    from app.twin.maia import shared_maia

    maia = shared_maia()
    judges = [StockfishJudge() for _ in range(workers)]
    if not judges[0].available:
        sys.exit("Stockfish isn't installed (api/engines/).")
    done = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    try:
        for account in accounts:
            if account in done:
                continue
            site, user, speed = account.split(":")
            games = [g for g in load_games(site, user) if g.speed == speed and len(g.moves) >= 10]
            games = sorted(games, key=lambda g: g.played_at)[-games_each:]
            start = time.perf_counter()

            def work(job: tuple[int, list]) -> list[dict]:
                judge, rows = AtDepth(judges[job[0]], depth), []
                for game in job[1]:
                    boards, moves = _boards(game.moves)
                    evals = [score_position(b, judge) for b in boards]
                    rows.append({
                        "me": game.my_color, "my_rating": game.my_rating, "opp_rating": game.opp_rating,
                        "speed": speed, "moves": moves, "cp": [e.cp for e in evals],
                        "second": [e.second_cp for e in evals], "judgments": game.my_judgments,
                    })
                return rows

            with ThreadPoolExecutor(workers) as pool:
                rows = [r for part in pool.map(work, [(i, games[i::workers]) for i in range(workers)]) for r in part]
            for row in rows:  # Maia-2's chance, only for the moves that offer material (for Brilliant)
                board, row["probs"] = chess.Board(), {}
                for ply, uci in enumerate(row["moves"]):
                    move = chess.Move.from_uci(uci)
                    if sacrifice(board, move):
                        mine = (board.turn == chess.WHITE) == (row["me"] == "white")
                        a, b = (row["my_rating"], row["opp_rating"]) if mine else (row["opp_rating"], row["my_rating"])
                        row["probs"][str(ply)] = maia.move_probs(board.fen(), a or DEFAULT_RATING, b or DEFAULT_RATING, speed).get(uci, 0.0)
                    board.push(move)
            done[account] = rows
            out.write_text(json.dumps(done), encoding="utf-8")
            positions = sum(len(r["cp"]) for r in rows)
            print(f"{speed}: {len(rows)} games, {positions} positions ({time.perf_counter() - start:.0f}s)", flush=True)
    finally:
        for judge in judges:
            judge.close()


class Saved:
    """Plays the engine and Maia-2 from the saved answers of one game."""

    def __init__(self, row: dict):
        board = chess.Board()
        self.evals, self.probs = {}, {}
        for i, (cp, second) in enumerate(zip(row["cp"], row["second"])):
            self.evals[board.fen()] = Evaluation(cp, [], second)
            if str(i) in row["probs"]:
                self.probs[board.fen()] = {row["moves"][i]: row["probs"][str(i)]}
            if i < len(row["moves"]):
                board.push_uci(row["moves"][i])

    def evaluate(self, fen: str, depth: int) -> Evaluation | None:
        return self.evals[fen]

    def move_probs(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> dict[str, float]:
        return self.probs.get(fen, {})


def labels(row: dict) -> list[str]:
    """The label of every move of a saved game, by the current rules."""
    saved = Saved(row)
    me = chess.WHITE if row["me"] == "white" else chess.BLACK
    mine = row["my_rating"] or DEFAULT_RATING
    elos = {me: mine, not me: row["opp_rating"] or mine}
    return [r.label for r in rate_game(row["moves"], saved, saved, row["speed"], elos)]


def show(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    print("Per 100 of the player's own moves:")
    print(f"{'player':>16} {'games':>5} {'moves':>6} " + " ".join(f"{label:>10}" for label in LABELS) + "  blunders a game")
    for rows in data.values():
        mine = [label for row in rows for i, label in enumerate(labels(row)) if (i % 2 == 0) == (row["me"] == "white")]
        share = {label: 100 * mine.count(label) / len(mine) for label in LABELS}
        name = f"{rows[-1]['speed']} {rows[-1]['my_rating']}"
        print(f"{name:>16} {len(rows):>5} {len(mine):>6} " + " ".join(f"{share[label]:>10.1f}" for label in LABELS)
              + f"  {mine.count('blunder') / len(rows):.1f}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="step", required=True)
    c = sub.add_parser("collect")
    c.add_argument("accounts", nargs="+", metavar="SITE:NAME:SPEED")
    c.add_argument("--games", type=int, default=40)
    c.add_argument("--depth", type=int, default=RATING_DEPTH)
    c.add_argument("--workers", type=int, default=4)
    c.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("show")
    s.add_argument("file", type=Path)
    args = parser.parse_args()
    if args.step == "collect":
        collect(args.accounts, args.games, args.depth, args.workers, args.out)
    else:
        show(args.file)


if __name__ == "__main__":
    main()
