"""Checks the looks (themes, board colours, piece sets) in a hidden Edge browser.

1. Readable: every piece of every set on every board, drawn at phone size (45 points, 90 pixels), on light and dark squares, also with
   the last-move and selected tints. A piece must stand out from its square (its body or its outline, contrast 3:1 or
   more), and White's and Black's pieces must look different from each other.
2. Picking a look in the panel shows at once, also in the middle of a game, leaves the game alone, and is still there
   when the page is loaded again, before anything is drawn. Only the chosen piece set is downloaded.
3. The last move is marked on the board, and pieces really glide (a screenshot in the middle of a move).

Needs the website (and for 2 and 3 the backend) running. Usage (from api/):
    .venv\\Scripts\\python scripts/look_check.py chesscom Gamersweez --out ../screenshots [--phone] [--lang ru]
    ... --contrast              only the table of 1
    ... --shots theme:board:pieces ...   only screenshots of these looks in a game ("-" = the theme's own)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import chess
import ui_check
from ui_check import EDGE, STATUS, Browser, check_language, say

CONTRAST = 3.0
SIDES = 1.8  # White's and Black's pieces: contrast between their bodies

# For one piece set: the light of each piece's body and outline; for one board: the light of each kind of square.
MEASURE = """(async () => {
  const size = 90, boards = %s, sets = %s;
  const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const light = (r, g, b) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  const contrast = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  const el = document.createElement('div'); document.body.append(el);
  const canvas = new OffscreenCanvas(size, size), ctx = canvas.getContext('2d', { willReadFrequently: true });
  const squares = {}, backlit = {};
  for (const board of boards) {
    el.dataset.board = board;
    const css = getComputedStyle(el), v = n => css.getPropertyValue(n).trim();
    squares[board] = {};
    if (v('--backlight-color')) {
      ctx.fillStyle = v('--backlight-color'); ctx.fillRect(0, 0, size, size);
      backlit[board] = light(...[...ctx.getImageData(5, 5, 1, 1).data].slice(0, 3));
    }
    for (const base of ['light', 'dark']) for (const tint of ['', 'from', 'to', 'selected']) {
      ctx.clearRect(0, 0, size, size);
      for (const color of [v('--board-' + base), tint && v('--board-' + tint)]) if (color) { ctx.fillStyle = color; ctx.fillRect(0, 0, size, size); }
      squares[board][base + (tint && '+' + tint)] = [...ctx.getImageData(5, 5, 1, 1).data].slice(0, 3);
    }
  }
  const out = [];
  for (const set of sets) {
    const img = new Image(); img.src = `/pieces/${set}.svg`; img.width = size * 6; img.height = size * 2; await img.decode();
    const sheet = new OffscreenCanvas(size * 6, size * 2), s = sheet.getContext('2d', { willReadFrequently: true });
    s.drawImage(img, 0, 0, size * 6, size * 2);
    const bodies = {};
    for (const [row, side] of [[0, 'w'], [1, 'b']]) for (const [col, p] of [...'KQRBNP'].entries()) {
      const d = s.getImageData(col * size, row * size, size, size).data;
      const solid = (x, y) => x >= 0 && y >= 0 && x < size && y < size && d[4 * (y * size + x) + 3] > 160;
      const deep = (x, y) => [[0, 6], [0, -6], [6, 0], [-6, 0], [4, 4], [-4, 4], [4, -4], [-4, -4]].every(([a, b]) => solid(x + a, y + b));
      const parts = { body: [], rim: [] };
      for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
        if (!solid(x, y)) continue;
        const i = 4 * (y * size + x);
        parts[deep(x, y) ? 'body' : 'rim'].push(light(d[i], d[i + 1], d[i + 2]));
      }
      const part = (list, share) => list.sort((a, b) => a - b)[Math.floor(list.length * share)];
      const body = part(parts.body, 0.5);
      bodies[side + p] = body;
      for (const board of boards) for (const [square, rgb] of Object.entries(squares[board])) {
        // some boards put a light behind Black's pieces (except their own set)
        const l = side === 'b' && backlit[board] && set !== board ? backlit[board] : light(...rgb);
        // a third of the outline, or half of the inside, has to stand out this much
        const rim = part(parts.rim.map(v => contrast(v, l)), 0.67);
        out.push({ set, board, square, piece: side + p, contrast: Math.max(contrast(body, l), rim) });
      }
    }
    for (const p of 'KQRBNP') out.push({ set, board: '', square: 'white/black', piece: p, contrast: contrast(bodies['w' + p], bodies['b' + p]) });
  }
  el.remove();
  return out;
})()"""

ON_PAGE = "JSON.stringify({...document.documentElement.dataset})"


def names(b: Browser) -> tuple[list[str], list[str]]:
    """The boards and piece sets in the Look panel, in order."""
    picks = b.js("[...document.querySelectorAll('#look-panel section')].slice(-2).map(s => [...s.querySelectorAll('[data-look]')].map(e => e.dataset.look))")
    return picks[0], picks[1]


def check_contrast(b: Browser) -> bool:
    boards, sets = names(b)
    rows = b.js(MEASURE % (json.dumps(boards), json.dumps(sets)))
    assert rows, "couldn't measure: is a picture in /pieces missing?"
    print("Weakest piece on any square (contrast, 3 or more is readable):")
    print(f"{'':>12} " + " ".join(f"{board:>10}" for board in boards) + "   White vs Black")
    bad = []
    for piece_set in sets:
        worst = [min((r for r in rows if r["set"] == piece_set and r["board"] == board), key=lambda r: r["contrast"]) for board in boards]
        sides = min((r for r in rows if r["set"] == piece_set and not r["board"]), key=lambda r: r["contrast"])
        print(f"{piece_set:>12} " + " ".join(f"{w['contrast']:>10.1f}" for w in worst) + f"   {sides['contrast']:.1f}")
        bad += [w for w in worst if w["contrast"] < CONTRAST] + [sides] * (sides["contrast"] < SIDES)
    for r in bad:
        print(f"  TOO WEAK: {r['set']} {r['piece']} on {r['board']} {r['square']}: {r['contrast']:.2f}")
    return not bad


def open_page(b: Browser, args, look: dict | None = None) -> None:
    if look is not None:
        b.js(f"localStorage.setItem('look', {json.dumps(json.dumps(look))})")
    b.js("window.__old = true")
    b.send("Page.navigate", url=f"{args.site}/play/{args.platform}/{args.username}")
    b.wait_for("!window.__old")
    b.wait_for("(() => { const s = [...document.querySelectorAll('[data-switch=ratings]')].find(e => e.offsetParent !== null);"
               " return !!s && Object.keys(s).some(k => k.startsWith('__reactProps')); })()", 60)


def play(b: Browser, *moves: str) -> None:
    """Start a game as White and play these moves (or any legal one, if the twin's reply got in the way)."""
    b.click_button(say("Start game"))
    b.js("document.getElementById('twin-board-square-a8').scrollIntoView(); window.scrollBy(0, -10)")
    for uci in moves:
        b.wait_for(f"{STATUS}.includes('{say('Your move')}')", 60)
        time.sleep(0.35)
        board = ui_check.read_board(b, chess.WHITE)
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            move = next(iter(board.legal_moves))
        ui_check.tap_move(b, "twin-board", move)
    b.wait_for(f"{STATUS}.includes('{say('Your move')}')", 60)
    time.sleep(0.35)


def check_picking(b: Browser, args, name: str) -> None:
    open_page(b, args)
    effects = json.loads(b.js(ON_PAGE))["effects"]
    assert json.loads(b.js(ON_PAGE)) == {"theme": "classic", "board": "mist", "pieces": "classic", "effects": effects}, b.js(ON_PAGE)
    play(b, "g1f3", "b1c3")
    marked = b.js("[...document.querySelectorAll('[id^=twin-board-square-]')].filter(e => e.innerHTML.includes('--board-to')).map(e => e.dataset.square)")
    last = b.js("[...document.querySelectorAll('ol li')].at(-1).textContent")
    assert len(marked) == 1, f"last move: {marked} marked"
    print(f"last move marked on {marked[0]} (move list ends with: {last})")
    before = ui_check.read_board(b, chess.WHITE).board_fen()

    b.js("document.querySelector('[popovertarget=look-panel]').click()")
    time.sleep(0.5)
    b.screenshot(args.out / f"look-{name}-panel.png", full_page=False)
    for pick in ("walnut", "celtic"):
        b.js(f"document.querySelector('#look-panel [data-look={pick}]').click()")
    time.sleep(0.5)
    b.screenshot(args.out / f"look-{name}-picked.png", full_page=False)
    now = {"theme": "classic", "board": "walnut", "pieces": "celtic", "effects": effects}
    assert json.loads(b.js(ON_PAGE)) == now, b.js(ON_PAGE)
    assert ui_check.read_board(b, chess.WHITE).board_fen() == before, "changing the look changed the game"
    square = b.js("getComputedStyle(document.getElementById('twin-board-square-e4')).backgroundColor")
    assert square == "rgb(236, 220, 192)", f"e4 is {square}, not walnut"
    check_language(b, args.username, "look panel")
    b.js("document.getElementById('look-panel').hidePopover()")
    print("a new look shows at once and the game goes on")

    # Loading the page again: the look is there before the first paint (read when <body> starts).
    script = b.send("Page.addScriptToEvaluateOnNewDocument", source=(
        "new MutationObserver((_, o) => { if (document.body) { window.__first = JSON.stringify({...document.documentElement.dataset}); o.disconnect(); } })"
        ".observe(document, { childList: true, subtree: true });"))
    open_page(b, args)
    assert json.loads(b.js("window.__first")) == now, f"before the first paint: {b.js('window.__first')}"
    loaded = b.js("performance.getEntriesByType('resource').map(e => e.name).filter(n => n.includes('/pieces/')).map(n => n.split('/').at(-1))")
    assert loaded == ["celtic.svg"], f"downloaded pieces: {loaded}"
    assert not b.js("window.__errors?.length"), b.js("window.__errors")
    b.send("Page.removeScriptToEvaluateOnNewDocument", identifier=script["identifier"])
    print("remembered on the next visit, before anything is drawn; only celtic.svg was downloaded")


def check_gliding(b: Browser) -> None:
    """Halfway through a move the piece must be between its squares, and taps must go through it (or they get lost)."""
    b.click_button(say("Start game"))
    b.wait_for(f"{STATUS}.includes('{say('Your move')}')", 60)
    b.js("document.getElementById('twin-board-square-a8').scrollIntoView(); window.scrollBy(0, -10)")
    places = b.js("""(async () => {
      const at = () => document.querySelector('[id^=twin-board-piece-wP-e]').getBoundingClientRect().y;
      const tap = id => document.getElementById('twin-board-square-' + id).click(), seen = [at()]; let solid = 0;
      tap('e2'); await new Promise(r => setTimeout(r, 50)); tap('e4');
      const end = performance.now() + 450;
      while (performance.now() < end) { await new Promise(requestAnimationFrame); seen.push(at());
        const pawn = document.querySelector('[id^=twin-board-piece-wP-e]').closest('[data-piece]');
        if (pawn.style.transition && seen.at(-1) < seen[0] - 2 && getComputedStyle(pawn).pointerEvents !== 'none') solid++; }
      return [seen, solid]; })()""")
    places, solid = places
    assert not solid, "a gliding piece catches taps: they count for the square it left"
    between = {round(y) for y in places if places[-1] + 2 < y < places[0] - 2}
    assert len(between) >= 4, f"the pawn jumped: {sorted(set(places))}"
    print(f"pieces glide: {len(between)} steps between e2 and e4")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--phone", action="store_true")
    parser.add_argument("--site", default="http://localhost:3000")
    parser.add_argument("--browser", default=EDGE)
    parser.add_argument("--out", type=Path, default=Path("."))
    parser.add_argument("--lang", choices=["en", "ru"], default="en")
    parser.add_argument("--contrast", action="store_true")
    parser.add_argument("--shots", nargs="+", metavar="THEME:BOARD:PIECES")
    args = parser.parse_args()
    ui_check.LANG = args.lang
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args.out.mkdir(parents=True, exist_ok=True)
    name = "phone" if args.phone else "desktop"
    b = Browser(args.browser)
    try:
        if args.phone:
            b.send("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
        else:
            b.send("Emulation.setDeviceMetricsOverride", width=1280, height=900, deviceScaleFactor=1, mobile=False)
        b.send("Network.setCookie", name="lang", value=args.lang, url=args.site)
        b.send("Page.enable")
        open_page(b, args)
        if args.shots:
            for shot in args.shots:
                look = {k: None if v == "-" else v for k, v in zip(("theme", "board", "pieces"), shot.split(":"))} | {"effects": True}
                open_page(b, args, look)
                play(b, "e2e4", "g1f3", "f1c4", "e1g1")
                b.screenshot(args.out / f"{shot.replace(':', '_')}-{name}.png", full_page=False)
                b.send("Page.navigate", url=args.site)
                time.sleep(2)
                b.screenshot(args.out / f"{shot.replace(':', '_')}-{name}-home.png", full_page=False)
                print(f"{shot}: ok")
            return
        ok = check_contrast(b)
        if not args.contrast:
            check_picking(b, args, name)
            check_gliding(b)
        if not ok:
            raise SystemExit(1)
    finally:
        b.close()


if __name__ == "__main__":
    main()
