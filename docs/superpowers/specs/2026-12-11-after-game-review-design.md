# After-game review: "3 moments where your better twin played differently"

## Context

MVP item 4 (CLAUDE.md, PLAN.md). A friend played their twin, reached a winning position, played
48.Rh7?? (allowing ...bxc5+ and ...Nxh7), went from about +6 to −6 and lost. They had to work out the
turning point themselves. After every game against the twin, the page should show the 3 moments where
the player's move lost the most, what **Twin +200** would have played instead, how much the move cost,
one sentence a beginner understands, and a way to try the position again.
**First test case:** the friend's game. The review must list 48.Rh7 as one of the 3 moments.

Recon (Stockfish 19, depth 12, the friend's game, White = the player): analysing all 125 positions took
**1.6 s**. Biggest drops in winning chances: **48.Rh7 −77 points** (+5.8 → −5.9), 12.Bb5+ −36 (the knight on
g5 is still attacked by the f6 pawn and is lost), 8.e5 −30 (missed 8.Bb5, which pins and wins the queen).

The friend's game (White = the player; stored in tests as `REVIEW_GAME`, moves only, no names):
`e4 d5 f3 dxe4 fxe4 Qd7 h3 Qe6 Bd3 Qg6 Qf3 Qc6 Nc3 Nf6 e5 Qxf3 Nxf3 Nh5 Ng5 f6 exf6 exf6 Bb5+ c6 a4 cxb5
Nge4 f5 Nf2 b4 Nd5 Na6 g4 Ng3 Rg1 Ne4 Nxe4 fxe4 c3 bxc3 dxc3 Bd6 Bf4 Bxf4 Nxf4 Rf8 Rf1 Nc5 Kd2 e3+ Kxe3
Nb3 Rad1 g5 Nd5 Rxf1 Rxf1 Be6 Nc7+ Ke7 Nxa8 Na5 b4 Nc4+ Kd4 Nb2 a5 Bc4 Re1+ Kd8 Re5 Bf1 Rxg5 Bxh3 Rg7 Kc8
Nc7 Na4 b5 h6 g5 b6 a6 hxg5 Nd5 g4 c4 Nc5 Nf4 Nd7 Nxh3 Nf6 c5 gxh3 Rh7 bxc5+ Ke5 Nxh7 Kd5 h2 Kxc5 h1=Q b6
Qh5+ Kc6 axb6 a7 Qe8+ Kxb6 Qe4 Ka6 Qb7+ Ka5 Qxa7+ Kb5 Qb7+ Ka4 Kc7 Ka5 Kc6 Ka4 Kc5 Ka5 Qb5#`
We don't know the friend's account, rating or time control, so the end-to-end check uses the founder's
twin (Chess.com Gamersweez, default time control) as a stand-in for "the twin's rating".

### Founder decisions (2026-12-11)
- "Try again" = **puzzle, then play on**: try a different move on the moment's board and get told at once
  if it's good or still a mistake (try again, or reveal Twin +200's move), plus **Play on from here**,
  which continues the game against the twin from that position.
- Use the superpowers workflow: design → plan → test-first steps → commit after each step → push at the end.

## Approaches
1. **Server-side review (chosen).** The browser sends the finished game. Python finds the moments
   (Stockfish judges), Maia-2 +200 picks the better move, and rules write the sentences. The puzzle check
   is a second small endpoint. All chess logic stays in Python, where it's tested and the GPL engine stays.
2. Stockfish in the browser (WASM): ruled out. GPL-3 code must stay on the server.
3. Score every move during the game so the review is instant: more moving parts for a 2-second saving.

## Design

### What the player sees (left column, under the board and game status; phone: right under the board)
```
3 moments where your better twin played differently
┌───────────────────────────────────────────────┐
│ 1 · Move 48 · biggest swing                   │
│ [board, your move = orange arrow,             │
│         Twin +200's move = blue arrow]        │
│ You played Rh7 · Twin +200 would play Kc4     │
│ Your winning chances: 99% → 22%               │
│   (from a chess engine's score: how often a   │
│    player in your spot would win)             │
│ "This put your rook on h7 where your twin's   │
│  knight can take it for free."                │
│ [Try again]                                   │
└───────────────────────────────────────────────┘
(cards 2 and 3 the same)
```
- Moments are shown biggest first. Fewer than 3 cards if the game had fewer real mistakes; none → "No big
  mistakes: your better twin wouldn't have changed much." No engine on the server → say the review needs it.
- While it's working: "Reviewing your game…" (2–5 s).
- **Try again:** the card's board goes back to the position (no arrows) and you play a move on it (tap or
  drag, promotion picker). Answer (judged by Stockfish, no engine move shown): **good** (within 5 points
  of the best: "Your winning chances stay at 97%"), **better** (5+ points better than your game move, but
  not best), **still a mistake**, or **the move you played**. Buttons: Try another move · Show Twin +200's
  move · **Play on from here**.
- **Play on from here:** the main game restarts from that position (the game's moves up to that point,
  same time control, level and colour), you to move; the page scrolls up to the board (only this deliberate
  jump; the board must still stay still during play).
- **New: Resign button** during a game (needs a second tap to confirm: phones). Today games only end by
  checkmate or a draw. A resigned game is reviewed too.

### How the moments are found (`api/app/twin/review.py`)
- Stockfish (depth 12) scores every position of the game once. For each of **your** moves:
  drop = winning chances before (best play) − winning chances after your move, in your view
  (`win_pct`, Lichess's formula, already in `player.py`). Finished positions: checkmate = mate score, draw = 0.
- Candidates: drop ≥ 5 points (Lichess's "inaccuracy"), biggest first.
- **Twin +200's move** for a candidate: Maia-2 at the twin's rating +200 (same model/speed as the game),
  with the +200 safety check (`guard()` in `player.py`), then the **most likely** remaining move (no
  randomness, so a review is repeatable), skipping your own move. The opening book is not used here: the
  book would replay your own habits, including the mistake.
- A candidate becomes a moment only if Twin +200's move is different from yours **and** at least 5 points
  better (scored by Stockfish). Stop at 3.
- Stockfish only judges (which moves cost the most, how good a move is). It never supplies the move shown
  as "better". Maia-2 does. (CLAUDE.md rule kept.)

### The one-sentence explanation (`api/app/twin/explain.py`, rules with python-chess, no AI)
The first rule that fits wins. "Your twin" is the opponent. Inputs: the position, your move, Stockfish's
best line after your move (the twin's reply) and the best line before it, plus Twin +200's move and its line.
1. **Allows mate:** "This lets your twin checkmate you in N moves."
2. **Moved piece left hanging:** the piece you moved can be taken (undefended, or by a cheaper piece) and
   the line takes it → "This put your rook on h7 where your twin's knight can take it for free." (48.Rh7)
3. **Other piece left hanging:** a piece of yours taken within the twin's first 2 moves of the line,
   undefended or attacked by a cheaper piece → "This leaves your knight on g5 attacked by your twin's pawn,
   so your twin wins it." (12.Bb5+)
4. **Fork:** the twin's first move attacks your king and a piece, or two pieces, and wins material →
   "This allows ...e5, which attacks your knight and bishop at once (a fork)."
5. **Missed mate:** "You had checkmate here in N moves. Try to find it."
6. **Missed win of material:** Twin +200's move wins material → "Twin +200's Bb5 wins your twin's queen.";
   otherwise, if the best line did → "There was a way to win your twin's queen here. Try to find it." (8.e5)
7. **Loses material:** net loss of 2+ points within the line → "This loses your bishop within a few moves."
8. **Fallback by winning chances:** "This threw away most of your advantage (99% → 60%)." / "This turned an
   even game into a hard one." / "This made a difficult position worse."
Material values 1/3/3/5/9. Exact line length and how to settle a line that ends mid-capture: builder's call.

### API (stateless, like `/move`)
- `POST /twin/{platform}/{username}/review` body `{speed, you: "white"|"black", moves: [uci…], from_ply: 0}` →
  (`from_ply`: only your moves from this half-move on are reviewed; after "Play on from here" the website
  sends the restart point, so the moments come from the part you just played, not the earlier mistakes again)
  `{status: "ok"|"no_engine", better_elo, moments: [{ply, move_number, fen, played:{uci, san, win, cp},
  better:{uci, san, win, cp}, win_before, cp_before, drop, kind, explanation}]}`. 400 for bad moves.
- `POST /twin/{platform}/{username}/review/try` body `{fen, move, played}` →
  `{san, verdict: "good"|"better"|"mistake"|"same", win_best, win_after, message}`.
- Website proxies: `web/src/app/api/twin/[platform]/[username]/review/route.ts` and `review/try/route.ts`
  (same pattern as `move/route.ts`, `forwardToApi` in `web/src/lib/twin.ts`).

### Files
- `api/app/twin/judge.py`: add `evaluate(fen, depth) -> (cp, pv)` (one best line) next to `score_moves`.
- `api/app/twin/explain.py` (new), `api/app/twin/review.py` (new: moments, better move, try verdict).
- `api/app/twin/service.py`: `review()` / `try_move()` (reuse `_player`, move validation from `move()`).
- `api/app/main.py`: the two endpoints.
- `web/src/components/twin/PlayBoard.tsx` (new, extracted from `TwinGame.tsx`: board, tap/drag,
  promotion picker, highlights, arrows), `GameReview.tsx`, `MomentCard.tsx` (new), `web/src/lib/review.ts`
  (types), `TwinGame.tsx` (Resign, show review at game end, play on from a position).
- `api/scripts/ui_check.py`: `--resign-after N`; check the review cards, a try-again move, play on.
- `api/scripts/review_check.py` (new): sends the friend's game to the running API, prints the 3 moments.
- Tests: `api/tests/test_explain.py`, `test_review.py` (FakeMaia + a material-counting fake judge),
  `test_review_stockfish.py` (real Stockfish, skipped without it: the friend's game → 48.Rh7 is a moment,
  sentence mentions the rook on h7), additions to `test_judge.py`, `test_api.py`.
- Docs: `docs/superpowers/specs/2026-12-11-after-game-review-design.md` (this design),
  `docs/superpowers/plans/2026-12-11-after-game-review.md` (step plan), CLAUDE.md, README.

### Calls I made (founder can overrule)
- Explanations by fixed rules, not an AI: free, can't invent chess facts, testable.
- Biggest moment first; minimum drop 5 points; Twin +200's move is its most likely (not random) move; no book.
- The friend's game is stored in the tests as moves only, with no names, as `REVIEW_GAME`.
- After "Play on from here", the next review covers only the moves played after the restart point.
- The end-to-end check uses your twin (Gamersweez) as a stand-in for the friend's twin. The unit tests use
  real Stockfish to find the moments and a fake Maia-2, so they don't depend on anyone's rating.
- Show winning chances (%) as the main number and the engine score in pawns as a small extra, each with
  a plain-English line.
- Orange arrow = your move (loss colour), blue arrow = Twin +200 (win colour), from the existing palette.

### Non-goals / known risks
- No saved games or accounts (MVP item 5). No review for a game abandoned with "New game".
- No AI-written text. No engine "best move" shown anywhere.
- Fair-play gap: the server is stateless, so someone could send moves from a live game elsewhere and get a
  review. Acceptable while private; revisit before the live demo (e.g. signed games).
- A review holds the shared Stockfish for ~2–5 s, so other players' +100/+200 moves wait that long.

## Build steps (each step: tests first, then code, then commit)
1. Commit the design doc and the detailed step plan (`docs/superpowers/plans/2026-12-11-after-game-review.md`).
2. `judge.evaluate()` + tests (real Stockfish, skipped without it).
3. `explain.py` + tests: one made-up position per rule, plus the 48.Rh7 and 12.Bb5+ positions.
4. `review.py` + tests (fakes), and the real-Stockfish test on the friend's game.
5. Service + API endpoints + `test_api.py` cases; `review_check.py` against the running API (real Maia-2).
6. Web: extract `PlayBoard` with no behaviour change; `ui_check.py` desktop + phone still pass.
7. Web: Resign, `GameReview`, `MomentCard` (puzzle, reveal, play on), proxy routes; lint + build.
8. `ui_check.py` review checks; run desktop and phone, as White and as Black; look at the screenshots.
9. Update CLAUDE.md (done list, next steps, decisions) and README; push to GitHub.

## Verification
- `api\.venv\Scripts\python -m pytest` (from `api/`): all old tests (62) + new ones pass.
- `api\.venv\Scripts\python scripts/review_check.py chesscom Gamersweez` (backend running): the friend's game
  gives 3 moments, 48.Rh7 among them, each with a sentence and a Twin +200 move different from the move played.
- `npm run lint` and `npm run build` in `web/`.
- `scripts/ui_check.py chesscom Gamersweez --out …` and the same with `--phone`, `--black`, `--resign-after 15`:
  the game ends, review cards appear, a try-again move gets a verdict, Play on restores the position and the
  twin replies, the board stays still during play. Look at the desktop and 390 px phone screenshots.
- Review time for a 60-move game under ~5 s on the founder's PC.
