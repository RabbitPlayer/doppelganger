"""Plays a real game on the website's play page in a hidden Edge browser, by tapping squares like a
person would (random legal moves for the human side). Checks the twin answers every move with a
badge, promotions work, and the game-over message shows. Then checks the after-game review: the
moment cards, a "Try again" move gets a verdict, and "Play on from here" puts the moment's position back
on the board and the twin answers. Saves screenshots along the way.

Needs the backend and website running, and Microsoft Edge (or Chrome: pass --browser).
Usage (from api/):
    .venv\\Scripts\\python scripts/ui_check.py chesscom Gamersweez --phone --out ../screenshots
Add --lang ru to check the Russian site: the same game, and no English words may be left on the page.
"""

from __future__ import annotations

import argparse
import base64
import json
import random
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

import chess
from websockets.sync.client import connect

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


# What the check looks for on the page, in Russian.
RUSSIAN = {
    "Start game": "Начать партию", "Queen": "Ферзь", "Black": "Чёрные", "Resign": "Сдаться",
    "Tap again to resign": "Нажми ещё раз, чтобы сдаться", "Try again": "Попробовать ещё раз",
    "Play on from here": "Играть дальше отсюда", "Check! Your move": "Шах! Твой ход", "Playing on": "Играем дальше", "Your move": "Твой ход",
    "Checkmate": "Мат.", "Draw": "Ничья", "resigned": "Ты сдаёшься", "from your games": "из твоих партий",
}
LANG = "en"


def say(english: str) -> str:
    return RUSSIAN[english] if LANG == "ru" else english


# Everything a visitor can read (or hear from a screen reader), one text per line.
ALL_TEXT = ("(() => { const out = [document.title]; const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);"
            " while (walk.nextNode()) { const p = walk.currentNode.parentElement;"
            " if (p && !p.closest('script,style,[lang=en]:not(html)') && walk.currentNode.data.trim()) out.push(walk.currentNode.data.trim()); }"
            " for (const e of document.body.querySelectorAll('[title],[aria-label],[placeholder],[alt]'))"
            " for (const a of ['title', 'aria-label', 'placeholder', 'alt'])"
            " if (e.getAttribute(a) && !e.closest('[lang=en]:not(html)')) out.push(e.getAttribute(a)); return [...new Set(out)]; })()")
NAMES_AND_MOVES = re.compile(r"Doppelganger|Maia(-2)?|Chess\.com|Lichess|Stockfish|\bRU\b|\bEN\b|O-O(-O)?"
                             r"|\b[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](=[QRBN])?[+#]?")


def english_left(b: Browser, *names: str) -> list[str]:
    """Texts on a Russian page that still have English words in them."""
    found = []
    for text in b.js(ALL_TEXT):
        if text.startswith("To pick up a draggable item"):  # the chessboard library's hidden hint, can't be changed
            continue
        rest = NAMES_AND_MOVES.sub("", text)
        for name in names:
            rest = re.sub(re.escape(name), "", rest, flags=re.I)
        if re.search(r"[A-Za-z]{2,}", rest):
            found.append(text)
    return found


def check_language(b: Browser, username: str, where: str) -> None:
    assert b.js("document.documentElement.lang") == LANG, f"{where}: the page isn't marked as {LANG}"
    if LANG == "ru":
        left = english_left(b, username)
        assert not left, f"{where}: English left on the Russian page: {left}"
        print(f"{where}: everything is in Russian")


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

    def click_in(self, container_id: str, text: str) -> None:
        """Click the button with this text inside the element with this id."""
        found = self.js(
            f"(() => {{ const c = document.getElementById({json.dumps(container_id)});"
            f" const b = c && [...c.querySelectorAll('button')].find(b => b.textContent.trim() === {json.dumps(text)});"
            " if (b) { b.click(); return true; } return false; })()"
        )
        assert found, f"no button '{text}' in #{container_id}"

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


def read_board(b: Browser, you: chess.Color, board_id: str = "twin-board") -> chess.Board:
    """The position on screen, from the piece ids (e.g. twin-board-piece-wP-e2). No castling rights,
    so every move we pick from it is also legal in the real game."""
    ids = b.js(f"[...document.querySelectorAll('[id^=\"{board_id}-piece-\"]')].map(e => e.id)")
    sizes = b.js(f"(() => {{ const q = document.getElementById('{board_id}-square-a1').getBoundingClientRect().width;"
                 f" return [...document.querySelectorAll('[id^=\"{board_id}-piece-\"] .piece')].map(e => e.getBoundingClientRect())"
                 " .map(r => Math.min(r.width, r.height) / q); })()")
    assert len(sizes) == len(ids) and all(0.95 < s < 1.05 for s in sizes), f"pieces aren't drawn as big as a square: {sizes}"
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
# Badges in the move list (not the coloured dots on the review cards).
TWIN_BADGES = ("[...document.querySelectorAll('ol li span.rounded-full')]"
               ".filter(s => !s.closest('#game-review')).length")
REVIEW_HEADING = ("(() => { const s = document.getElementById('game-review');"
                  " return s && s.getAttribute('role') !== 'status' ? s.querySelector('h2').textContent : ''; })()")


def tap_move(b: Browser, board_id: str, move: chess.Move, container: str | None = None) -> None:
    """Tap the piece, then its target square; pick a queen if the board asks."""
    b.tap(f"{board_id}-square-{chess.square_name(move.from_square)}")
    b.tap(f"{board_id}-square-{chess.square_name(move.to_square)}")
    if move.promotion:
        scope = f"document.getElementById('{container}')" if container else "document"
        b.wait_for(f"[...{scope}.querySelectorAll('button')].some(b => b.textContent.includes('{say('Queen')}'))", 5)
        b.js(f"[...{scope}.querySelectorAll('button')].find(b => b.textContent.includes('{say('Queen')}')).click()")


def check_review(b: Browser, username: str, out: Path, name: str, you: chess.Color, rng: random.Random, smart: bool, phone: bool) -> None:
    """The after-game review: cards, one "Try again" move, then "Play on from here"."""
    heading = b.wait_for(REVIEW_HEADING, 90)
    cards = b.js("[...document.querySelectorAll('#game-review li[id^=moment-]')]"
                 ".map(li => [li.querySelector('h3').textContent, li.querySelector('p.text-base').textContent])")
    print(f"review: {heading}")
    for title, text in cards:
        print(f"  {title}: {text}")
    check_language(b, username, "review")
    b.js("document.getElementById('game-review').scrollIntoView()")
    time.sleep(0.5)
    b.screenshot(out / f"play-{name}-review.png", full_page=not phone)
    if not cards:
        print("no moments in this game: nothing to try again")
        return

    b.click_in("moment-1", say("Try again"))
    b.js("document.getElementById('moment-1').scrollIntoView()")
    time.sleep(0.4)
    fen, played = b.js("[document.getElementById('moment-1').dataset.fen, document.getElementById('moment-1').dataset.played]")
    position = chess.Board(fen)
    others = [m for m in position.legal_moves if m.uci() != played]
    move = rng.choice([m for m in others if not m.promotion] or others)
    tap_move(b, "moment-1-board", move, "moment-1")
    verdict = b.wait_for("document.querySelector('#moment-1 [data-verdict]')?.textContent ?? ''", 30)
    print(f"try again {position.san(move)} -> {verdict}")
    b.screenshot(out / f"play-{name}-try.png", full_page=not phone)

    b.click_in("moment-1", say("Play on from here"))
    expected = say("Check! Your move") if position.is_check() else say("Playing on")
    status = b.wait_for(f"(() => {{ const s = {STATUS}; return s.includes('{expected}') ? s : ''; }})()", 10)
    time.sleep(1.0)  # the page scrolls back up to the board
    shown = read_board(b, you)
    assert shown.board_fen() == position.board_fen(), "play on: the board doesn't show the moment's position"
    start_pos = b.js(BOARD_POS)
    before = b.js(TWIN_BADGES)
    tap_move(b, "twin-board", pick_move(shown, rng, smart))
    b.wait_for(f"{TWIN_BADGES} > {before} || /{say('Checkmate')}|{say('Draw')}/.test({STATUS})", 30)
    time.sleep(0.3)
    pos = b.js(BOARD_POS)
    assert pos == start_pos, f"play on: the board moved from {start_pos} to {pos}"
    b.screenshot(out / f"play-{name}-playon.png", full_page=not phone)
    print(f"play on ok: {status!r}, the twin answered, board stayed at {pos}")


# Live move ratings: every move in the list as [is it yours, its rating or null], and the badges on the board.
LIST_RATINGS = ("[...document.querySelectorAll('ol.divide-y li > span:not(:first-child)')]"
                ".map(m => [!m.querySelector('span.rounded-full'), m.querySelector('[data-rating]')?.dataset.rating ?? null])")
BOARD_RATINGS = ("[...document.querySelectorAll('[data-board-rating]')].map(e => { const r = e.getBoundingClientRect();"
                 " const b = e.parentElement.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;"
                 " const s = b.width / 8; return [e.dataset.boardRating, (x - b.left) / s, (y - b.top) / s,"
                 " r.left >= b.left - 1 && r.right <= b.right + 1 && r.top >= b.top - 1]; })")


# Writes down every sound the page makes, recognised by a pitch only that sound has (see web/src/lib/sounds.ts).
RECORD_SOUNDS = ("window.heard = []; { const names = {330: 'move', 260: 'capture', 587.3: 'check', 1174.7: 'great',"
                 " 1318.5: 'brilliant', 523.3: 'win'}; const set = AudioParam.prototype.setValueAtTime;"
                 " AudioParam.prototype.setValueAtTime = function (value, time) {"
                 " if (names[value]) window.heard.push(names[value]); return set.call(this, value, time); }; }")
MOVE_LIST = "[...document.querySelectorAll('ol.divide-y li > span:not(:first-child) > span:first-child')].map(e => e.textContent)"


def check_sounds(b: Browser, you_won: bool) -> None:
    """Every move made its own sound, in order, and only a win has the win sound. (Chimes: only with ratings on.)"""
    heard = b.js("window.heard")
    expected = ["check" if san[-1] in "+#" else "capture" if "x" in san else "move" for san in b.js(MOVE_LIST)]
    if you_won:
        last = b.js(MOVE_LIST)[-1]
        expected[-1:] = ["capture" if "x" in last else "move", "win"]
    moves = [sound for sound in heard if sound not in ("great", "brilliant")]
    assert moves == expected, f"sounds: heard {moves}, expected {expected}"
    print(f"sounds: every one of the {len(b.js(MOVE_LIST))} moves was heard {dict(Counter(heard))}")


def check_board_badge(b: Browser, you: chess.Color, square: int) -> bool:
    """Your move's badge shows on the board, in the top right corner of the square you moved to."""
    column = chess.square_file(square) if you == chess.WHITE else 7 - chess.square_file(square)
    row = 7 - chess.square_rank(square) if you == chess.WHITE else chess.square_rank(square)
    end = time.time() + 5
    while time.time() < end:
        for _label, x, y, inside in b.js(BOARD_RATINGS):
            if abs(x - (column + 1)) < 0.4 and abs(y - row) < 0.4:
                assert inside, "a rating badge sticks out of the board"
                return True
        time.sleep(0.1)
    return False


def check_ratings(b: Browser, badges_seen: int, my_moves: int) -> None:
    """Every move has a rating, and the review agrees: its best moves carry the same mark in the move list, and
    the moments it picked are inaccuracies, mistakes or blunders."""
    b.wait_for(f"{LIST_RATINGS}.every(m => m[1])", 60)
    ratings = b.js(LIST_RATINGS)
    print(f"move ratings: {len(ratings)} of {len(ratings)} moves; your badge seen on the board after {badges_seen} of {my_moves} moves")
    print("  yours:", dict(Counter(r for mine, r in ratings if mine)), "twin:", dict(Counter(r for mine, r in ratings if not mine)))
    assert badges_seen >= 0.8 * my_moves, "the badge on the board was often missing"
    b.wait_for(REVIEW_HEADING, 90)
    best = b.js("[...document.querySelectorAll('#best-moves [data-highlight]')].map(e => e.dataset.highlight)")
    live = [r for mine, r in ratings if mine and r in ("brilliant", "great")]
    assert best == live, f"the review celebrates {best}, the live ratings said {live}"
    mine = [r for is_mine, r in ratings if is_mine]
    moments = b.js("[...document.querySelectorAll('#game-review li[id^=moment-] h3')].map(h => h.textContent)")
    for title in moments:
        rating = mine[int(title.split()[-1]) - 1]
        assert rating in ("inaccuracy", "mistake", "blunder"), f"{title} is a review moment but was rated {rating}"
    print(f"  the review agrees: {len(best)} best moves and {len(moments)} moments have matching marks")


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
    parser.add_argument("--resign-after", type=int, default=0, metavar="N",
                        help="resign (two taps) after your N-th move instead of playing to the end")
    parser.add_argument("--smart", action="store_true",
                        help="your side looks three moves ahead and likes pushing pawns (to reach a promotion)")
    parser.add_argument("--ratings", action="store_true",
                        help="turn on 'Show move ratings' and check the marks, the badges and that the review agrees")
    parser.add_argument("--lang", choices=["en", "ru"], default="en", help="which language of the site to check")
    parser.add_argument("--theme", help="play in this theme (a name from web/src/lib/look.ts)")
    args = parser.parse_args()
    global LANG
    LANG = args.lang
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # sentences contain "→"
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
        b.send("Network.setCookie", name="lang", value=LANG, url=args.site)  # as the RU / EN switch does
        b.send("Page.enable")  # or the next line does nothing
        b.send("Page.addScriptToEvaluateOnNewDocument", source=RECORD_SOUNDS)
        if args.theme:
            b.send("Page.addScriptToEvaluateOnNewDocument",
                   source=f"localStorage.setItem('look', '{json.dumps({'theme': args.theme, 'effects': True})}')")
        b.send("Page.navigate", url=f"{args.site}/play/{args.platform}/{args.username}")
        # The page streams in: wait until the button is on screen, not just in the page's hidden part.
        b.wait_for(f"[...document.querySelectorAll('button')].some(b => b.textContent.trim() === '{say('Start game')}'"
                   " && b.offsetParent !== null)")
        # A button on screen does nothing until the page's code has loaded and React has taken it over.
        seen = time.time()
        b.wait_for("(() => { const s = [...document.querySelectorAll('[data-switch=ratings]')].find(e => e.offsetParent !== null);"
                   " return !!s && Object.keys(s).some(k => k.startsWith('__reactProps')); })()", 30)
        print(f"buttons work {time.time() - seen:.1f} s after they appear")
        width = b.js("[document.documentElement.scrollWidth, window.innerWidth]")
        print(f"page width {width[0]} for a {width[1]} px screen", "(fits)" if width[0] <= width[1] else "(TOO WIDE)")
        b.screenshot(args.out / f"play-{name}-setup.png")

        check_language(b, args.username, "play page")

        if args.black:
            b.click_button(say("Black"))
        assert b.js(f"{BOARD_RATINGS}.length") == 0 and b.js("document.querySelector('[data-switch=ratings]').ariaChecked") == "false", \
            "move ratings must be off at the start"
        if args.ratings:
            b.js("document.querySelector('[data-switch=ratings]').click()")
        for kind in ("mousePressed", "mouseReleased"):  # a real tap: browsers allow no sound before the first one
            b.send("Input.dispatchMouseEvent", type=kind, x=2, y=2, button="left", clickCount=1)
        b.click_button(say("Start game"))
        # Bring the board into view once; after that, the page must not move it (taps don't scroll).
        b.js(f"window.scrollTo(0, Math.max(0, window.scrollY + {BOARD_POS}[1] - 10))")
        time.sleep(0.3)
        start_pos = b.js(BOARD_POS)
        moved: list[tuple[int, list[float]]] = []
        my_moves = promotions = badges_seen = 0
        ends = [say("Checkmate"), say("Draw"), say("resigned")]
        while True:
            words = json.dumps([say("Your move"), *ends], ensure_ascii=False)
            status = b.wait_for(f"(() => {{ const s = {STATUS}; return {words}.some(w => s.includes(w)) ? s : ''; }})()")
            if any(word in status for word in ends):
                break
            if args.resign_after and my_moves >= args.resign_after:
                b.click_button(say("Resign"))
                b.click_button(say("Tap again to resign"))
                continue
            time.sleep(0.3)  # let the twin's move finish animating
            board = read_board(b, you)
            move = pick_move(board, rng, args.smart)
            before = b.js(TWIN_BADGES)
            b.tap(f"twin-board-square-{chess.square_name(move.from_square)}")
            b.tap(f"twin-board-square-{chess.square_name(move.to_square)}")
            if move.promotion:
                b.wait_for(f"[...document.querySelectorAll('button')].some(b => b.textContent.includes('{say('Queen')}'))", 5)
                b.js(f"[...document.querySelectorAll('button')].find(b => b.textContent.includes('{say('Queen')}')).click()")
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
            b.wait_for(f"{TWIN_BADGES} > {before} || /{say('Checkmate')}|{say('Draw')}/.test({STATUS})", 30)
            time.sleep(0.3)
            if args.ratings:
                # (gone when the twin just took the piece there: then that square has the twin's badge)
                badges_seen += check_board_badge(b, you, move.to_square)
            pos = b.js(BOARD_POS)
            if pos != start_pos:
                moved.append((my_moves, pos))

        badges = b.js("[...document.querySelectorAll('ol li span.rounded-full')].map(s => s.textContent)")
        book = sum(1 for t in badges if t == say("from your games"))
        print(f"game over after {my_moves} of your moves: {status!r}")
        print(f"twin moves with a badge: {len(badges)} ({book} from your games, {len(badges) - book} Maia), "
              f"promotions by you: {promotions}")
        b.screenshot(args.out / f"play-{name}-end.png", full_page=not args.phone)
        if moved:
            print(f"BOARD MOVED: started at {start_pos}, then {len(moved)} times, e.g. after your move "
                  f"{moved[0][0]} it was at {moved[0][1]}")
            raise SystemExit(1)
        print(f"board stayed at {start_pos} (x, y on screen) after every move")
        check_sounds(b, you_won=status in ("Checkmate. You beat your twin!", "Мат. Победа над двойником!"))
        if args.ratings:
            check_ratings(b, badges_seen, my_moves)
        check_review(b, args.username, args.out, name, you, rng, args.smart, args.phone)
    finally:
        b.close()


if __name__ == "__main__":
    main()
