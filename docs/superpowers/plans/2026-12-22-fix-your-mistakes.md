# Fix your mistakes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a page where a player finds a better move for mistakes from their real games, then holds the position for 5 moves.

**Architecture:** a background scan saves each game's mistakes per game id. The server is stateless per attempt: every
mistake and every move of an attempt carries a signature. The browser keeps the training schedule.

**Tech Stack:** FastAPI, python-chess, Maia-2, Stockfish; Next.js 16, react-chessboard. No new packages.

**Spec:** `docs/superpowers/specs/2026-12-22-fix-your-mistakes-design.md`

## Global Constraints
- Every text in English and Russian; «ты»; no past-tense verbs about the player.
- Stockfish only judges. The shown move and the bot's moves come from Maia-2. No answer contains an engine move.
- Newest 20 games, 10+ moves by each side; 3 mistakes per game, 30 in total; session 5; hold 5 moves; 1 / 3 / 10 days; 100 saved.
- An endpoint reading a saved file calls `_check_username`.
- Existing review text and twin play don't change. Nothing goes live without the founder's OK.

## Review Focus
- A saved mistake whose token no longer fits (server secret changed): a clear message, and it leaves the schedule. (Tasks 2, 5)
- The fixing move, or a hold move, ends the game: mate or draw passes, being mated stops. (Task 3)
- Playing Black, and games without ratings. (Task 1)
- The engine stops in the middle of a scan: finished games stay saved, the next visit goes on. (Task 2)
- A lost connection in the middle of an attempt: the move is taken back and can be played again. (Task 5)

### Task 1: Finding mistakes
**Files:** create `api/app/twin/mistakes.py`; modify `api/app/twin/explain.py`; test `api/tests/test_mistakes.py`, `test_explain.py`.
**Produces:** `explain(..., opponent: str = "twin")` ("twin" | "opponent"); `good_idea(board, rating, speed, maia, judge) -> str | None`
(without the played move: `exclude: str`); `scan_game(game, maia, judge) -> list[dict]`; `training_games(games) -> list[Game]`; `pick(per_game) -> list[dict]`.
- [ ] Tests: only mistakes/blunders; 3 per game; no good idea -> left out; Black; no ratings -> 1500; short games skipped; both languages say opponent, never twin.
- [ ] See them fail, implement, see them pass, commit.

### Task 2: The scan and its endpoint
**Files:** create `api/app/twin/training.py`; modify `api/app/main.py`, `signing.py`; test `api/tests/test_training.py`.
**Produces:** `TrainingService(load_games, maia, judge, background=True)`, `.mistakes(platform, username) -> dict`;
`GameSigner.sign_mistake(platform, username, facts)`, `check_mistake`, `sign_attempt(attempt_id, mistake_token, moves)`, `check_attempt`; `GET /train/{platform}/{username}`.
- [ ] Tests: done with tokens; saved; only new games are scanned again; engine stop keeps finished games; no engine; bad names 404; changed facts refused.
- [ ] Fail, implement, pass, commit.

### Task 3: Try, show and prove
**Files:** `training.py`, `main.py`, `test_training.py`.
**Produces:** `POST .../try {mistake, move}` -> `{verdict, message, san, outcome: null|"go"|"passed", reply, token}`;
`POST .../show {mistake}` -> `{uci, san}`; `POST .../move {mistake, moves, token}` -> `{label, outcome: "go"|"passed"|"stopped", kept, message, reply, token}`.
- [ ] Tests: good move gets a reply at the opponent's rating; wrong ones don't; 5 kept moves pass; a mistake stops with a sentence; mate and draw pass; a wrong token is 403; the same attempt gets the same answer.
- [ ] Fail, implement, pass, commit.

### Task 4: The schedule
**Files:** create `web/src/lib/training.ts`; test `web/tests/training.test.mjs`.
**Produces:** types `Mistake`, `Store`; `record(store, mistake, fixed, today) -> Store`, `session(store, found, today) -> Mistake[]`, `dueCount`, `forget`, `dayOf`, `addDays`, `loadStore`, `saveStore`.
- [ ] Tests: tomorrow / 3 / 10 / done; reset; due before new; month end; limit 100; damaged storage.
- [ ] Fail, implement, pass, commit.

### Task 5: The page
**Files:** create `web/src/app/[lang]/train/[platform]/[username]/page.tsx`, `web/src/components/train/{Training,MistakeTrainer}.tsx`,
`web/src/app/api/train/[platform]/[username]/route.ts` and `[step]/route.ts`; modify the report and play pages (links).
- [ ] Build it, lint, `npm run build`, commit.

### Task 6: Real checks
**Files:** create `api/scripts/train_check.py`; modify `CLAUDE.md`, `README.md`.
- [ ] Scan the founder's games and read every sentence; a whole session in a real browser, desktop EN and phone RU; screenshots looked at.
- [ ] A fresh review of the whole branch, fixes, then ask the founder before going live.
