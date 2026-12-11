"""Plays a real game on the website's play page in a hidden Edge browser, by tapping squares like a
person would (random legal moves for the human side). Checks the twin answers every move with a
badge, promotions work, and the game-over message shows. Saves screenshots along the way.

Needs the backend and website running, and Microsoft Edge (or Chrome: pass --browser).
Usage (from api/):
    .venv\\Scripts\\python scripts/ui_check.py chesscom Gamersweez --phone --out ../screenshots
"""

from __future__ import annotations

import argparse
import base64
import json
import random
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import chess
from websockets.sync.client import connect

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Browser:
    def __init__(self, exe: str):
        self.profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        port = free_port()
        self.proc = subprocess.Popen(
            [exe, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={self.profile.name}",
             "--no-first-run", "--disable-gpu", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list"))
                page = next(p for p in pages if p["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        self.ws = connect(page["webSocketDebuggerUrl"], max_size=50_000_000, legacy=True)
        self.next_id = 0

    def send(self, method: str, **params):
        self.next_id += 1
        self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == self.next_id:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message.get("result", {})

    def js(self, expression: str):
        result = self.send("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        return result.get("result", {}).get("value")

    def wait_for(self, expression: str, timeout: float = 60):
        end = time.time() + timeout
        while time.time() < end:
            value = self.js(expression)
            if value:
                return value
            time.sleep(0.1)
        raise TimeoutError(expression)

    def tap(self, element_id: str) -> None:
        box = self.js(
            f"(() => {{ const el = document.getElementById({json.dumps(element_id)});"
            " const r = el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()"
        )
        x, y = box
        height = self.js("window.innerHeight")
        assert 0 < y < height, f"{element_id} is off the screen (y={y:.0f}): the page moved the board"
        for kind in ("mousePressed", "mouseReleased"):
            self.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)

    def click_button(self, text: str) -> None:
        found = self.js(
            "(() => { const b = [...document.querySelectorAll('button')]"
            f".find(b => b.textContent.trim() === {json.dumps(text)} && b.offsetParent !== null);"
            " if (b) { b.click(); return true; } return false; })()"
        )
        assert found, f"no visible button '{text}'"

    def screenshot(self, path: Path, full_page: bool = True) -> None:
        params = {"format": "png"}
        if full_page:
            params["captureBeyondViewport"] = True
        path.write_bytes(base64.b64decode(self.send("Page.captureScreenshot", **params)["data"]))

    def close(self) -> None:
        self.ws.close()
        self.proc.terminate()
        self.proc.wait(timeout=10)
        self.profile.cleanup()


def read_board(b: Browser, you: chess.Color) -> chess.Board:
    """The position on screen, from the piece ids (e.g. twin-board-piece-wP-e2). No castling rights,
    so every move we pick from it is also legal in the real game."""
    ids = b.js("[...document.querySelectorAll('[id^=\"twin-board-piece-\"]')].map(e => e.id)")
    board = chess.Board(None)
    for element_id in ids:
        piece_code, square = element_id.split("-")[-2:]
        color = chess.WHITE if piece_code[0] == "w" else chess.BLACK
        board.set_piece_at(chess.parse_square(square), chess.Piece(chess.PIECE_SYMBOLS.index(piece_code[1].lower()), color))
    board.turn = you
    return board


PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def material(board: chess.Board) -> float:
    """Score for the side to move: material, plus a bonus for pawns close to promoting."""
    if not any(board.generate_legal_moves()):
        return -1000 if board.is_check() else 0
    score = 0.0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUES[piece.piece_type]
        if piece.piece_type == chess.PAWN:
            steps = chess.square_rank(square) - 1 if piece.color == chess.WHITE else 6 - chess.square_rank(square)
            value += 0.05 * steps * steps
        score += value if piece.color == board.turn else -value
    return score


def search(board: chess.Board, depth: int, alpha: float, beta: float) -> float:
    if depth == 0:
        return material(board)
    moves = sorted(board.legal_moves, key=lambda m: not (board.is_capture(m) or m.promotion))
    if not moves:
        return -1000 if board.is_check() else 0
    best = -float("inf")
    for move in moves:
        board.push(move)
        score = -search(board, depth - 1, -beta, -alpha)
        board.pop()
        best = max(best, score)
        alpha = max(alpha, score)
        if alpha >= beta:
            break
    return best


def pick_move(board: chess.Board, rng: random.Random, smart: bool) -> chess.Move:
    """A random legal move, or with smart=True a small three-move-deep search (material, and it likes
    pushing pawns) so games reach a promotion more often. This only drives the test, never the twin."""
    moves = list(board.legal_moves)
    if not smart:
        return rng.choice(moves)
    scored = []
    for move in moves:
        board.push(move)
        scored.append((-search(board, 2, -float("inf"), float("inf")), move))
        board.pop()
    best = max(score for score, _ in scored)
    return rng.choice([move for score, move in scored if score >= best - 0.01])


# Where the board's top-left corner is on screen (rounded to whole pixels).
BOARD_POS = ("(() => { const r = [...document.querySelectorAll('[id^=\"twin-board-square-\"]')]"
             ".map(e => e.getBoundingClientRect()); return [Math.round(Math.min(...r.map(b => b.left))),"
             " Math.round(Math.min(...r.map(b => b.top)))]; })()")
STATUS = "document.querySelector('[aria-live=polite] p')?.textContent ?? ''"
TWIN_BADGES = "document.querySelectorAll('ol li span.rounded-full').length"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--phone", action="store_true", help="390×844 phone screen instead of a desktop")
    parser.add_argument("--black", action="store_true", help="play Black (the twin moves first)")
    parser.add_argument("--site", default="http://localhost:3000")
    parser.add_argument("--browser", default=EDGE)
    parser.add_argument("--out", type=Path, default=Path("."))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--smart", action="store_true",
                        help="your side looks three moves ahead and likes pushing pawns (to reach a promotion)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    name = "phone" if args.phone else "desktop"
    you = chess.BLACK if args.black else chess.WHITE

    b = Browser(args.browser)
    try:
        if args.phone:
            b.send("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
        else:
            b.send("Emulation.setDeviceMetricsOverride", width=1280, height=900, deviceScaleFactor=1, mobile=False)
        b.send("Page.navigate", url=f"{args.site}/play/{args.platform}/{args.username}")
        # The page streams in: wait until the button is on screen, not just in the page's hidden part.
        b.wait_for("[...document.querySelectorAll('button')].some(b => b.textContent.trim() === 'Start game'"
                   " && b.offsetParent !== null)")
        width = b.js("[document.documentElement.scrollWidth, window.innerWidth]")
        print(f"page width {width[0]} for a {width[1]} px screen", "(fits)" if width[0] <= width[1] else "(TOO WIDE)")
        b.screenshot(args.out / f"play-{name}-setup.png")

        if args.black:
            b.click_button("Black")
        b.click_button("Start game")
        # Bring the board into view once; after that, the page must not move it (taps don't scroll).
        b.js(f"window.scrollTo(0, Math.max(0, window.scrollY + {BOARD_POS}[1] - 10))")
        time.sleep(0.3)
        start_pos = b.js(BOARD_POS)
        moved: list[tuple[int, list[float]]] = []
        my_moves = promotions = 0
        while True:
            status = b.wait_for(f"(() => {{ const s = {STATUS}; return s.includes('Your move') || s.includes('Checkmate')"
                                " || s.includes('Draw') ? s : ''; })()")
            if "Checkmate" in status or "Draw" in status:
                break
            time.sleep(0.3)  # let the twin's move finish animating
            board = read_board(b, you)
            move = pick_move(board, rng, args.smart)
            before = b.js(TWIN_BADGES)
            b.tap(f"twin-board-square-{chess.square_name(move.from_square)}")
            b.tap(f"twin-board-square-{chess.square_name(move.to_square)}")
            if move.promotion:
                b.wait_for("[...document.querySelectorAll('button')].some(b => b.textContent.includes('Queen'))", 5)
                b.js("[...document.querySelectorAll('button')].find(b => b.textContent.includes('Queen')).click()")
                queen = f"twin-board-piece-{'w' if you == chess.WHITE else 'b'}Q-{chess.square_name(move.to_square)}"
                assert b.wait_for(f"!!document.getElementById('{queen}')", 5), "promoted pawn didn't become a queen"
                promotions += 1
            my_moves += 1
            pos = b.js(BOARD_POS)
            if pos != start_pos:
                moved.append((my_moves, pos))
            if my_moves == 6:
                b.screenshot(args.out / f"play-{name}-game.png", full_page=not args.phone)
            # Wait for the twin's reply (a new badge) unless our move ended the game.
            b.wait_for(f"{TWIN_BADGES} > {before} || /Checkmate|Draw/.test({STATUS})", 30)
            time.sleep(0.3)
            pos = b.js(BOARD_POS)
            if pos != start_pos:
                moved.append((my_moves, pos))

        badges = b.js("[...document.querySelectorAll('ol li span.rounded-full')].map(s => s.textContent)")
        book = sum(1 for t in badges if t == "from your games")
        print(f"game over after {my_moves} of your moves: {status!r}")
        print(f"twin moves with a badge: {len(badges)} ({book} from your games, {len(badges) - book} Maia), "
              f"promotions by you: {promotions}")
        b.screenshot(args.out / f"play-{name}-end.png", full_page=not args.phone)
        if moved:
            print(f"BOARD MOVED: started at {start_pos}, then {len(moved)} times, e.g. after your move "
                  f"{moved[0][0]} it was at {moved[0][1]}")
            raise SystemExit(1)
        print(f"board stayed at {start_pos} (x, y on screen) after every move")
    finally:
        b.close()


if __name__ == "__main__":
    main()
