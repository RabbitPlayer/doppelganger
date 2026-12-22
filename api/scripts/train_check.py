"""Trains real mistakes on the website's "Fix your mistakes" page in a hidden Edge browser, like a person would:
1. the first mistake badly (the same mistake twice, "Show me a move", then five good moves): it must not count as fixed;
2. the second one well: "Fixed!", back in 3 days;
3. the third: a good move, then a blunder, so the run stops; then "Try this part again" and five good moves;
4. the others are skipped. Then the summary, and after a reload the browser must still remember it all.
Fails if the board moves on screen, feedback or buttons are off the screen, the page is too wide, or (with --lang ru) English words are left.
Stockfish picks the test player's moves here, never the bot's.

Needs the backend and website running, Edge and Stockfish. Usage (from api/):
    .venv\\Scripts\\python scripts/train_check.py chesscom Gamersweez --phone --lang ru --out ../screenshots
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.twin.judge import StockfishJudge  # noqa: E402

import ui_check  # noqa: E402
from ui_check import EDGE, Browser, check_language, tap_move  # noqa: E402

WORDS = {"Show me a move": "Покажи ход", "Try this part again": "Попробовать этот шаг ещё раз", "Skip": "Пропустить",
         "Next mistake": "Следующая ошибка", "Finish": "Закончить"}
TRAINER = "document.getElementById('trainer')"
BOARD_POS = ("(() => { const r = document.getElementById('train-board-square-a8').getBoundingClientRect();"
             " const s = document.getElementById('train-board-square-h1').getBoundingClientRect();"
             " return [Math.round(Math.min(r.left, s.left)), Math.round(Math.min(r.top, s.top) + window.scrollY)]; })()")


def say(english: str) -> str:
    return WORDS[english] if ui_check.LANG == "ru" else english


class Trainer:
    def __init__(self, b: Browser, judge: StockfishJudge):
        self.b, self.judge = b, judge

    def state(self) -> tuple[str, str, str]:
        return tuple(self.b.js(f"[{TRAINER}.dataset.phase, {TRAINER}.dataset.fen, {TRAINER}.dataset.mistake]"))

    def ready(self) -> tuple[str, str, str]:
        self.b.wait_for(f"!!{TRAINER} && {TRAINER}.dataset.busy === 'false'", 40)
        time.sleep(0.3)  # the pieces glide
        return self.state()

    def text(self) -> str:
        return self.b.js(f"{TRAINER}.querySelector('[aria-live]').innerText").replace("\n", " ")

    def on_screen(self) -> None:
        """What just happened and the buttons must be visible without scrolling, on a phone too."""
        bottom, height = self.b.js("[document.getElementById('trainer-buttons').getBoundingClientRect().bottom, window.innerHeight]")
        assert bottom <= height, f"the buttons end at {bottom:.0f} px on a {height} px screen: {self.text()}"

    def play(self, pick: str) -> tuple[str, str, str]:
        """One move on the board: the "best", the "worst" or a given one (UCI)."""
        phase, fen, _ = self.state()
        board = chess.Board(fen)
        if pick in ("best", "worst"):
            scores = self.judge.score_moves(fen, [m.uci() for m in board.legal_moves], 12)
            pick = (max if pick == "best" else min)(scores, key=scores.get)
        move = chess.Move.from_uci(pick)
        before = self.b.js(BOARD_POS)
        tap_move(self.b, "train-board", move)
        self.b.wait_for(f"{TRAINER}.dataset.busy === 'true' || {TRAINER}.dataset.fen !== {json.dumps(fen)}", 5)
        after = self.ready()
        assert self.b.js(BOARD_POS) == before, f"the board moved from {before} to {self.b.js(BOARD_POS)}"
        self.on_screen()
        print(f"  {phase}: {board.san(move)} -> {after[0]} | {self.text()}")
        return after

    def click(self, english: str) -> None:
        self.b.click_in("trainer", say(english))

    def hold(self) -> None:
        for _ in range(6):
            if self.state()[0] != "hold":
                break
            self.play("best")
        assert self.state()[0] == "passed", f"five good moves should pass: {self.state()}"

    def fixed(self) -> bool:
        return self.b.js("document.getElementById('trainer-result').dataset.fixed") == "true"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("username")
    parser.add_argument("--phone", action="store_true")
    parser.add_argument("--lang", choices=["en", "ru"], default="en")
    parser.add_argument("--theme")
    parser.add_argument("--site", default="http://localhost:3000")
    parser.add_argument("--browser", default=EDGE)
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    ui_check.LANG = args.lang
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args.out.mkdir(parents=True, exist_ok=True)
    name = f"train-{'phone' if args.phone else 'desktop'}-{args.lang}"

    judge, b = StockfishJudge(), Browser(args.browser)
    try:
        width, height = (390, 844) if args.phone else (1280, 900)
        b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=args.phone)
        b.send("Network.setCookie", name="lang", value=args.lang, url=args.site)
        b.send("Page.enable")
        if args.theme:
            b.send("Page.addScriptToEvaluateOnNewDocument",
                   source=f"localStorage.setItem('look', '{json.dumps({'theme': args.theme, 'effects': True})}')")
        start = time.time()
        url = f"{args.site}/train/{args.platform}/{args.username}"
        b.send("Page.navigate", url=url)

        def page_ok(where: str) -> None:
            check_language(b, args.username, where)
            wide, screen = b.js("[document.documentElement.scrollWidth, window.innerWidth]")
            assert wide <= screen, f"{where}: {wide} px wide on a {screen} px screen"
            b.screenshot(args.out / f"{name}-{where}.png", full_page=not args.phone)

        b.wait_for("!!document.getElementById('start-training')", 180)
        print(f"first mistakes after {time.time() - start:.1f} s:", b.js("document.getElementById('scan-summary').innerText"))
        page_ok("overview")
        b.js("document.getElementById('start-training').click()")

        trainer = Trainer(b, judge)
        trainer.ready()
        page_ok("find")
        done = []
        total = 0
        while b.js(f"!!{TRAINER}"):
            total += 1
            _, fen, mistake = trainer.ready()
            trainer.on_screen()
            print(f"mistake {total}:", b.js(f"{TRAINER}.querySelector('[aria-live] p').innerText"))
            if total == 1:
                played = b.js("(() => { const s = JSON.parse(localStorage.getItem('train') ?? '{}'); return Object.keys(s).length; })()")
                assert played == 0, "nothing is trained yet"
                for _ in range(2):  # the "worst" move twice
                    assert trainer.play("worst")[1] == fen, "a wrong move must go back"
                trainer.click("Show me a move")
                trainer.ready()
                trainer.on_screen()
                page_ok("hint")
                san = b.js("[...document.querySelectorAll('#trainer [aria-live] p')].at(-1).innerText").split(":")[0].split()[-1]
                trainer.play(chess.Board(fen).parse_san(san).uci())
                trainer.hold()
                assert not trainer.fixed(), "with a hint it isn't fixed"
                done.append(mistake)
            elif total == 2:
                trainer.play("best")
                trainer.hold()
                assert trainer.fixed(), "found and proved at the first go: fixed"
                page_ok("fixed")
                done.append(mistake)
            elif total == 3:
                trainer.play("best")
                for _ in range(5):
                    if trainer.state()[0] == "hold":
                        trainer.play("worst")
                assert trainer.state()[0] == "stopped", "a blunder stops the run"
                page_ok("stopped")
                trainer.click("Try this part again")
                b.wait_for(f"{TRAINER}.dataset.phase !== 'stopped'", 20)
                trainer.ready()
                trainer.hold()
                assert not trainer.fixed(), "the second go doesn't count as fixed"
                done.append(mistake)
            last = b.js(f"/(\\d+)\\D+(\\d+)/.exec({TRAINER}.querySelector('h2').innerText).slice(1).join() ").split(",")
            if total <= 3:
                trainer.click("Finish" if last[0] == last[1] else "Next mistake")
            else:
                trainer.click("Skip")
            time.sleep(0.4)

        b.wait_for("!!document.getElementById('session-end')", 5)
        print("end:", b.js("document.getElementById('session-end').innerText").replace("\n", " "))
        page_ok("end")
        b.send("Page.navigate", url=url)
        b.wait_for("!!document.getElementById('scan-summary')", 60)
        saved = b.js("Object.values(JSON.parse(localStorage.getItem('train')))[0]")
        assert sorted(saved) == sorted(done), "the browser must remember exactly what was trained"
        assert [saved[i]["fixed"] for i in done] == [0, 1, 0][: len(done)]
        print("remembered:", {i: saved[i]["due"] for i in done})
        print(f"ok, {total} mistakes in {time.time() - start:.0f} s")
    except BaseException:
        b.screenshot(args.out / f"{name}-failed.png", full_page=False)
        raise
    finally:
        judge.close()
        b.close()


if __name__ == "__main__":
    main()
