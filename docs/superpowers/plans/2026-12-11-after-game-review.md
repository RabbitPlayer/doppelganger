# After-game Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After every game against the twin, show "3 moments where your better twin played differently", each with
a board, your move, Twin +200's move, the change in winning chances, one plain sentence, and a try-again puzzle that
can continue the game from that position.

**Architecture:** The browser sends the finished game to the Python backend. `review.py` scores every position with
Stockfish (judge only), picks your biggest drops, asks Maia-2 at rating +200 (with the +200 safety check) for the
better move, and `explain.py` writes one sentence from fixed chess rules. A second endpoint judges puzzle tries. The
website shows the moments under the board; the board code is pulled out of `TwinGame.tsx` into a reusable `PlayBoard`.

**Tech Stack:** Python 3.12, FastAPI, python-chess 1.11, Stockfish 19, Maia-2; Next.js 16, react-chessboard 5, chess.js.

**Spec:** `docs/superpowers/specs/2026-12-11-after-game-review-design.md`

## Global Constraints

- Stockfish only judges moves; it never supplies the move shown as "better" (Maia-2 does). No engine "best move" in the UI.
- GPL code (python-chess, Stockfish) stays on the server. No new packages.
- Review depth 12 for every position; minimum drop for a moment 5 points of winning chances; Twin +200's move must be
  different from yours and at least 5 points better; at most 3 moments, biggest first.
- Winning chances = `win_pct()` in `api/app/twin/player.py` (Lichess formula); mate = ±`MATE_SCORE` (100,000) from `judge.py`.
- Twin +200 = Maia-2 at `twin.elo("plus200")` with `guard(board, probs, "plus200", judge)`, then its most likely kept move;
  the opening book is not used in the review.
- Sentences say "your twin" for the opponent; material values pawn 1, knight 3, bishop 3, rook 5, queen 9.
- Every number in the UI gets a one-line plain-English explanation (CLAUDE.md rule). Colours: your move orange
  `#D9480F` (`loss`), Twin +200 blue `#2563C9` (`win`).
- Tests use made-up games, except `REVIEW_GAME` (the friend's game, moves only, no names).
- The board must not move on screen during play (`ui_check.py` fails otherwise). Explain each step simply to the founder.
- Restart the backend after Python changes (`--reload` hangs on Windows).

## Review Focus

- Promotion moves: a review moment or a puzzle try that is a promotion (`e7e8q`, SAN `e8=Q`) must work end to end.
- The game ends with your own move (you checkmate, or stalemate): finished positions are scored without the engine.
- Tiny or resigned-early games, and `from_ply` at or past the end: status `ok` with no moments, never an error.
- Playing Black: your moves are the odd plies, move numbers and winning chances are from Black's view.
- Mate scores: "allows mate in N" and "missed mate" read the right N, and win % stays within 0–100.

---

### Task 0: Save the design and this plan

- [ ] **Step 1: Commit**

```bash
git add docs/superpowers
git commit -m "Design and plan: after-game review"
```

### Task 1: `StockfishJudge.evaluate()`: one position's score and best line

**Files:**
- Modify: `api/app/twin/judge.py`
- Test: `api/tests/test_judge.py`

**Interfaces:**
- Produces: `Evaluation` dataclass `(cp: int, pv: list[str])`, where cp is from the side to move's view (mate = ±100,000 − moves)
  and pv is UCI moves; `StockfishJudge.evaluate(fen: str, depth: int) -> Evaluation | None` (None = no engine or it failed).

- [ ] **Step 1: Write the failing tests** (in `test_judge.py`, which already skips without Stockfish)

```python
def test_evaluate_gives_score_and_best_line():
    ev = judge.evaluate(FEN, depth=10)  # 1.e4 e5 2.Nf3 Nc6, White to move: about equal
    assert -150 < ev.cp < 150
    assert len(ev.pv) >= 2 and chess.Move.from_uci(ev.pv[0]) in chess.Board(FEN).legal_moves

def test_evaluate_sees_mate_for_the_side_to_move():
    board = chess.Board()
    for san in ["f3", "e5", "g4"]:
        board.push_san(san)
    ev = judge.evaluate(board.fen(), depth=8)
    assert ev.cp == 99_999 and ev.pv[0] == "d8h4"

def test_evaluate_without_engine_is_none(tmp_path):
    assert StockfishJudge(path=str(tmp_path / "none.exe")).evaluate(FEN, 8) is None
```

- [ ] **Step 2: Run, expect FAIL** `api\.venv\Scripts\python -m pytest tests/test_judge.py -v` → `AttributeError: ... 'evaluate'`
- [ ] **Step 3: Implement `evaluate`** with `analyse(board, Limit(depth=depth))` (multipv 1), the same lock and error handling as `score_moves`.
- [ ] **Step 4: Run, expect PASS** (same command; all judge tests).
- [ ] **Step 5: Commit** `git commit -m "Judge: score a whole position with its best line"`

### Task 2: `explain.py`: one plain sentence per moment

**Files:**
- Create: `api/app/twin/explain.py`
- Test: `api/tests/test_explain.py`

**Interfaces:**
- Produces: `explain(board: chess.Board, played: str, cp_before: int, cp_after: int, best_line: list[str], reply_line: list[str], better: str | None = None, better_line: list[str] = ()) -> tuple[str, str]` returning `(kind, sentence)`.
  `board` = position before your move (you to move). `cp_*` from your view. `best_line` = Stockfish's line from `board`;
  `reply_line` = its line after your move (twin to move); `better_line` = its line after Twin +200's move.
  Kinds, checked in this order: `allows_mate`, `hanging_moved`, `hanging`, `fork`, `missed_mate`, `missed_win`, `loses_material`, `worse`.
- Helpers (module level, tested through `explain`): `PIECE_VALUES = {PAWN: 1, KNIGHT: 3, BISHOP: 3, ROOK: 5, QUEEN: 9}`;
  `mate_in(cp) -> int | None` (moves; `MATE_SCORE - abs(cp)` when `abs(cp) > MATE_SCORE - 1000`);
  `line_gain(board, line, plies=6) -> tuple[int, chess.PieceType | None]`: material won by the side to move along the line
  (net, in points) and the biggest piece it took, measured at the end of the longest prefix whose next move isn't a capture.

- [ ] **Step 1: Write the failing tests.** Made-up positions for each kind, plus the two friend-game positions:

```python
from app.twin.explain import explain

def test_hanging_moved_piece_friend_game_48_rh7():
    board = chess.Board("2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48")  # before 48.Rh7
    kind, text = explain(board, "g7h7", 579, -591, ["c5b6"], ["b6c5", "d4c4", "f6h7"])
    assert kind == "hanging_moved"
    assert text == "This put your rook on h7 where your twin's knight can take it for free."

def test_other_piece_left_hanging_friend_game_12_bb5():
    board = chess.Board("rnb1kb1r/ppp3pp/5p2/6Nn/8/2NB3P/PPPP2P1/R1B1K2R w KQkq - 0 12")  # before 12.Bb5+
    kind, text = explain(board, "d3b5", 6, -422, ["g5h7"], ["c7c6", "b5c4", "f6g5"])
    assert kind == "hanging"
    assert text == "This leaves your knight on g5 attacked by your twin's pawn, so your twin wins it."

def test_missed_win_of_material_friend_game_8_e5():
    board = chess.Board("rnb1kb1r/ppp1pppp/2q2n2/8/4P3/2NB1Q1P/PPPP2P1/R1B1K1NR w KQkq - 7 8")  # before 8.e5
    kind, text = explain(board, "e4e5", 849, 163, ["d3b5", "e7e5", "b5c6", "b8c6"], ["c6f3", "g1f3", "f6d7"])
    assert kind == "missed_win"
    assert text == "There was a way to win your twin's queen here. Try to find it."
    _, with_better = explain(board, "e4e5", 849, 163, ["d3b5", "e7e5", "b5c6", "b8c6"], ["c6f3", "g1f3"],
                             better="d3b5", better_line=["e7e5", "b5c6", "b8c6"])
    assert with_better == "Twin +200's Bb5 wins your twin's queen."
```
Plus one made-up test each for `allows_mate` ("This lets your twin checkmate you in 2 moves." / "…checkmate you next move."),
`fork` ("This allows Nc2+, which attacks your king and your rook at once (a fork)."), `missed_mate`
("You had checkmate here in 1 move. Try to find it."), `loses_material` ("This loses your bishop within a few moves."),
and `worse` for three bands of (win before → after): ≥70 → <70 "This threw away most of your advantage (99% → 60%).",
40–70 → lower "This turned an even game into a hard one.", <40 → lower "This made a difficult position worse."
Verify each made-up position with python-chess (legal, right side to move) before writing its expected sentence.
Check the friend-game FENs above against `REVIEW_GAME` (Task 3) and correct them if a move counter differs.

- [ ] **Step 2: Run, expect FAIL** `api\.venv\Scripts\python -m pytest tests/test_explain.py -v` → `ModuleNotFoundError`
- [ ] **Step 3: Implement `explain` and helpers.** "Hanging" = attacked by the twin and either undefended ("for free") or attacked
  by a cheaper piece, and the reply line takes it within the twin's first 2 moves. Pieces and squares in words:
  "your rook on h7", "your twin's knight". The `worse` band uses `win_pct` from `player.py`, rounded to whole %.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `git commit -m "Review: explain a mistake in one plain sentence"`

### Task 3: `review.py`: find the moments, Twin +200's move, judge a puzzle try

**Files:**
- Create: `api/app/twin/review.py`
- Modify: `api/tests/fixtures.py` (add `REVIEW_GAME`, `FakeMaia(by_fen=...)`, `ScriptedJudge`)
- Test: `api/tests/test_review.py` (fakes), `api/tests/test_review_stockfish.py` (real Stockfish, `stockfish` marker, skip without it; close the judge at module end like `test_judge.py`)

**Interfaces:**
- Consumes: `Evaluation`, `evaluate()` (Task 1); `explain()` (Task 2); `Twin`, `guard`, `win_pct`, `MoveJudge` (`player.py`); `MoveModel` (`maia.py`).
- Produces:
  - `REVIEW_DEPTH = 12`, `MIN_DROP = 5.0`, `MIN_GAIN = 5.0`, `MAX_MOMENTS = 3`
  - `class PositionJudge(MoveJudge, Protocol)`: adds `evaluate(fen, depth) -> Evaluation | None`
  - `@dataclass MoveScore(uci: str, san: str, cp: int, win: float)`  (cp, win from your view; win rounded to 1 decimal)
  - `@dataclass Moment(ply: int, move_number: int, fen: str, played: MoveScore, better: MoveScore, cp_before: int, win_before: float, drop: float, kind: str, explanation: str)`
  - `@dataclass Review(status: str, better_elo: int, moments: list[Moment])`  (status `"ok"` or `"no_engine"`)
  - `@dataclass TryResult(san: str, verdict: str, win_best: float, win_after: float, message: str)`  (verdict `good|better|mistake|same`)
  - `score_game(moves: list[str], you: chess.Color, judge: PositionJudge, from_ply: int = 0) -> list[Drop] | None`:
    your moves from `from_ply` on with drop ≥ `MIN_DROP`, biggest first (`Drop` = internal dataclass with ply, fen, uci,
    cp_before, cp_after, drop, best_line, reply_line). Scores each position once; finished positions without the engine
    (checkmate: −MATE_SCORE for the side to move; any draw: 0). None when the engine gives None.
  - `better_move(board: chess.Board, twin: Twin, maia: MoveModel, judge: PositionJudge, exclude: str) -> str | None`
  - `review_game(moves, you, twin, maia, judge, from_ply=0) -> Review`
  - `try_move(fen: str, move: str, played: str, judge: PositionJudge) -> TryResult | None`
- Fixtures: `REVIEW_GAME: list[str]` (SAN, from the spec); `FakeMaia(probs=None, by_fen: dict[str, dict[str, float]] | None = None)`
  (by_fen wins when the FEN matches); `ScriptedJudge(cps: dict[str, int] | None = None, lines: dict[str, list[str]] | None = None)`:
  `evaluate` returns `Evaluation(cps.get(fen, 0), lines.get(fen, []))` and records the FENs asked; `score_moves` returns the
  `evaluate` score of each move's resulting position, negated.

- [ ] **Step 1: Write the failing tests** in `test_review.py` (made-up games, `ScriptedJudge`, `FakeMaia`):
  - `test_finds_your_biggest_drops_biggest_first`: a 10-ply made-up game, scores set so your plies 2, 6, 8 drop 30, 60, 10
    and a twin ply drops 90 → moments' plies `[6, 2, 8]`, the twin ply never appears.
  - `test_small_drops_are_not_moments`: a drop of 4 points → no moments, status `ok`.
  - `test_twin_plus200_move_is_maia_most_likely_kept_move`: Maia by_fen `{bad: 0.6, good: 0.3, ok: 0.1}` where the judge
    makes `bad` lose 20 points → `better.uci == good`; asks Maia with `elo_self == twin.rating + 200`.
  - `test_skips_moment_when_plus200_plays_your_move_or_is_not_5_points_better`.
  - `test_from_ply_reviews_only_the_new_part` and `test_from_ply_past_the_end_is_empty`.
  - `test_reviewing_as_black` (your plies odd; `move_number == ply // 2 + 1`; win from Black's view).
  - `test_game_ending_with_your_checkmate_does_not_ask_the_engine_about_the_final_position`.
  - `test_no_engine_gives_status_no_engine`.
  - `test_try_move_verdicts`: `good` (within 5 of best), `better` (≥5 above the game move, not good), `mistake`, `same`;
    a promotion try (`e7e8q`) returns SAN `e8=Q`. Messages (exact copy):
    good `"Good move! Your winning chances stay at 97%."`, better `"Better than Rh7: your winning chances are 60% instead of 22%. There's something even stronger."`,
    mistake `"Still a mistake: your winning chances would drop to 22%."`, same `"That's the move you played in the game. Try something else."`
  In `test_review_stockfish.py`:
  - `test_friend_game_worst_moves`: `score_game(uci(REVIEW_GAME), chess.WHITE, judge)` → first three plies `[94, 22, 14]`.
  - `test_friend_game_review_finds_48_rh7`: `review_game` with `FakeMaia(by_fen={fen_before_48: {"c5b6": 1.0}})` and a
    1800 twin → first moment `ply == 94`, `move_number == 48`, `played.san == "Rh7"`, `better.san == "cxb6"`,
    `kind == "hanging_moved"`, `"rook on h7" in explanation`; finishes in under 10 s.
- [ ] **Step 2: Run, expect FAIL** `api\.venv\Scripts\python -m pytest tests/test_review.py tests/test_review_stockfish.py -v`
- [ ] **Step 3: Implement `review.py`.** `better_move`: `probs = maia.move_probs(fen, twin.elo("plus200"), twin.rating, twin.speed)`,
  `kept = guard(...)[0]` (or `probs` if `guard` returns None), drop `exclude`, return the likeliest or None. Keep a moment only if
  `better.win >= played.win + MIN_GAIN`; the better move's score comes from `evaluate` on the position after it (same depth).
  `try_move` raises `ValueError` for a bad FEN or illegal move.
- [ ] **Step 4: Run, expect PASS** (also the whole suite: `api\.venv\Scripts\python -m pytest`).
- [ ] **Step 5: Commit** `git commit -m "Review: find the 3 moments where Twin +200 played differently"`

### Task 4: API endpoints and an end-to-end check script

**Files:**
- Modify: `api/app/twin/service.py`, `api/app/main.py`
- Create: `api/scripts/review_check.py`
- Test: `api/tests/test_api.py`

**Interfaces:**
- Consumes: `review_game`, `try_move`, `Review`, `TryResult` (Task 3).
- Produces:
  - `TwinService._replay(moves: list[str]) -> chess.Board` (validation moved out of `move()`, same `BadMove` messages).
  - `TwinService.review(platform, username, speed, you: str, moves: list[str], from_ply: int = 0) -> Review`
    (`BadMove` for unknown speed / illegal moves; status `no_engine` when `self.judge` is None).
  - `TwinService.try_move(fen: str, move: str, played: str) -> TryResult` (`BadMove` for bad input; `NoEngine` exception when no judge).
  - `POST /twin/{platform}/{username}/review` body `{speed, you: "white"|"black", moves, from_ply: int ≥ 0 = 0}` → `asdict(review)`.
  - `POST /twin/{platform}/{username}/review/try` body `{fen, move, played}` → `asdict(result)`; 400 bad input, 503 no engine
    (`"The review needs the chess engine on the server."`).

- [ ] **Step 1: Write the failing tests** in `test_api.py` (service built with `FakeMaia` and `ScriptedJudge`):
  `test_review_returns_moments_with_sentences`, `test_review_without_engine_says_so` (status `no_engine`),
  `test_review_rejects_illegal_moves` (400, message names the move), `test_try_move_gives_a_verdict`,
  `test_try_move_without_engine_is_503`, `test_try_move_rejects_bad_fen` (400).
- [ ] **Step 2: Run, expect FAIL** `api\.venv\Scripts\python -m pytest tests/test_api.py -v`
- [ ] **Step 3: Implement** service methods and endpoints (pattern of `twin_move`: `_check_platform`, error mapping).
- [ ] **Step 4: Run, expect PASS** (whole suite).
- [ ] **Step 5: Write `scripts/review_check.py platform username [--speed S]`**: posts `REVIEW_GAME` (as UCI, `you=white`,
  default speed from `GET /twin/...`) to the running API, prints each moment (move, Twin +200 move, win before → after,
  sentence) and the time taken; exits 1 unless a moment has `move_number == 48` and `played.san == "Rh7"`.
- [ ] **Step 6: Restart the backend, run** `api\.venv\Scripts\python scripts/review_check.py chesscom Gamersweez`
  → 48.Rh7 listed, each Twin +200 move differs from the move played, under ~5 s.
- [ ] **Step 7: Commit** `git commit -m "API: review a finished game and judge puzzle tries"`

### Task 5: Pull the board out of `TwinGame` into `PlayBoard` (no visible change)

**Files:**
- Create: `web/src/components/twin/PlayBoard.tsx`
- Modify: `web/src/components/twin/TwinGame.tsx`

**Interfaces:**
- Produces: `PlayBoard({ id, fen, orientation, you, canMove, onMove, lastMove, arrows })` where `id: string` (square ids stay
  `${id}-square-e4`; the main board keeps `"twin-board"`), `orientation: "white" | "black"`, `you: "w" | "b"`,
  `canMove: boolean`, `onMove(from: Square, to: Square, promotion?: string): void` (called only for a legal, complete move),
  `lastMove?: string` (UCI, highlighted), `arrows?: Arrow[]` (react-chessboard `{startSquare, endSquare, color}`).
  It owns tap-to-move, drag, target dots, check highlight and the promotion picker; legality comes from `new Chess(fen)`.

- [ ] **Step 1: Move the board code** (styles, `PROMOTION_PIECES`, selection, `squareStyles`, picker) into `PlayBoard`; `TwinGame.play()` keeps only game logic.
- [ ] **Step 2: Verify** `npm run lint` and `npm run build` (from `web/`) pass.
- [ ] **Step 3: Verify no behaviour change** (backend + website running):
  `api\.venv\Scripts\python scripts/ui_check.py chesscom Gamersweez --out <scratch>` and again with `--phone --smart`
  → game over, promotion checked, "board stayed at …".
- [ ] **Step 4: Commit** `git commit -m "Website: reusable board component"`

### Task 6: Review on the play page: Resign, moment cards, puzzle, play on

**Files:**
- Create: `web/src/lib/review.ts`, `web/src/components/twin/GameReview.tsx`, `web/src/components/twin/MomentCard.tsx`,
  `web/src/app/api/twin/[platform]/[username]/review/route.ts`, `web/src/app/api/twin/[platform]/[username]/review/try/route.ts`
- Modify: `web/src/components/twin/TwinGame.tsx`, `web/src/lib/gameEnd.ts`

**Interfaces:**
- Consumes: the API shapes from Task 4; `PlayBoard` (Task 5); `forwardToApi` (`web/src/lib/twin.ts`).
- Produces: TS types `MoveScore`, `Moment`, `Review`, `TryResult` mirroring Task 3 field names;
  `GameReview({ platform, username, speed, you, moves, fromPly, onPlayOn })` with `onPlayOn(ply: number): void`;
  `MomentCard({ moment, index, platform, username, you, onPlayOn })`; `resigned(): GameEnd` in `gameEnd.ts`
  (`{ title: "You resigned. Your twin wins.", detail: "Let's see where the game turned.", winner: "twin" }`).

- [ ] **Step 1: Proxies + types** (same pattern as `move/route.ts`).
- [ ] **Step 2: Resign button** next to New game while a game runs: first tap shows "Tap again to resign" (3 s), second tap ends the game with `resigned()`.
- [ ] **Step 3: `GameReview`** under the status (left column, above MoveMatch), fetched once when the game ends:
  heading "3 moments where your better twin played differently" (or "2 moments…", "1 moment…"); loading
  "Reviewing your game…"; no moments → "No big mistakes: your better twin wouldn't have changed much.";
  `no_engine` / errors → one plain sentence.
- [ ] **Step 4: `MomentCard`** (per the spec sketch; ids `moment-1`…): `PlayBoard` with `id="moment-{n}-board"`, read-only with the
  two arrows; "You played Rh7 · Twin +200 would play cxb6"; "Your winning chances: 99% → 22%" with the line
  "From a chess engine's score: how often a player in your spot would win."; engine score in pawns small (`+5.8 → −5.9`)
  with "Engine score in pawns: + is good for White."; the sentence; **Try again** → board back to the position, no arrows,
  `canMove`; a try posts to `review/try` and shows the message; buttons **Try another move**, **Show Twin +200's move**
  (shows the blue arrow), **Play on from here** (`onPlayOn(moment.ply)`).
- [ ] **Step 5: Play on** in `TwinGame`: new game from `history.slice(0, ply)` (replay into a fresh `Chess`, keep those
  `PlayedMove`s with their badges), same speed/level/colour, `fromPly = ply`, status "Playing on from move 48. Your move.",
  then `window.scrollTo` so the board is in view (only here).
- [ ] **Step 6: Verify** `npm run lint` and `npm run build` pass; open the play page, play and resign a short game by hand-free check in Task 7.
- [ ] **Step 7: Commit** `git commit -m "Website: after-game review with puzzles and play on"`

### Task 7: Browser check of the review on desktop and phone

**Files:**
- Modify: `api/scripts/ui_check.py`

- [ ] **Step 1: Add `--resign-after N`** (tap Resign twice after your N-th move) and, after any game end, the review checks:
  wait for the review (cards or the "No big mistakes" line, 30 s), print each card's heading and sentence, screenshot
  `play-{name}-review.png`; if a card exists: tap Try again, play a legal move on `moment-1-board` by tapping, wait for a
  verdict message, screenshot `play-{name}-try.png`; tap Play on from here, check the main board shows the moment's position
  (piece placement equals the card's FEN) and that the twin answers after one more move; the board-still check covers the new game too.
- [ ] **Step 2: Run** (backend + website running): desktop and `--phone`, each as White and `--black`, one with `--resign-after 15`.
  Expected: every run prints the review, a verdict, "play on ok", "board stayed at …"; exit code 0.
- [ ] **Step 3: Look at the screenshots** (desktop and 390 px phone): cards fit, arrows visible, text readable, nothing cut off.
- [ ] **Step 4: Commit** `git commit -m "Browser check: after-game review, puzzle and play on"`

### Task 8: Docs and push

**Files:** `CLAUDE.md`, `README.md`

- [ ] **Step 1:** CLAUDE.md: session 4 done list (review, numbers from the friend's game, Resign), MVP item 4 done,
  next steps, decisions log entries (rules-based sentences, 5-point thresholds, from_ply, fair-play gap to fix before the
  live demo), how to run `review_check.py`. README: the review in the feature list.
- [ ] **Step 2: Full verification** `api\.venv\Scripts\python -m pytest` (all pass), `npm run lint`, `npm run build`.
- [ ] **Step 3: Commit and push** `git commit -m "Docs: after-game review"` then `git push`.
