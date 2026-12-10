# Doppelganger

A chess web app that builds a bot from your own games ("your twin"), then lets you play
stronger versions of yourself (+100, +200 Elo, "Clean Twin" without your blunders).
Tagline: **"Beat the better version of yourself."** Full research brief: `PLAN.md`.

## Goals

- Passion and portfolio project that could grow into a business.
- Public GitHub repo, clear README, live demo from week 3. Payments wait until beta.
- Web app first; must also work well in a phone browser.
- Import from both Lichess and Chess.com from day one.
- Use free tiers only through the Validate and MVP phases.

## Current phase: Validate (weeks 1–2)

Gate to pass before the MVP phase (from PLAN.md): Style Report on real players' games, interview
20 players, and 10 of them say they would pay.

### Done so far (session 1, 2026-12-10)

- Project set up: CLAUDE.md, `.gitignore`, README; git repo + **private** GitHub repo
  (https://github.com/RabbitPlayer/doppelganger), 6 commits, all pushed.
- Backend (`api/`): imports a player's last 1,000 standard games from Lichess or Chess.com,
  normalizes both into one `Game` shape, 1-hour file cache, and builds the Style Report
  (results by colour and time control, openings, how games end, stronger/weaker opponents,
  game length, habits, engine stats where the site analyzed games, top 3 things to train,
  style in 3 sentences). Numbers match the PLAN.md prototype for the founder's accounts.
- Website (`web/`): home page with username form (Lichess / Chess.com), shareable report page
  at `/report/{site}/{username}`, plain-English line under every number, works on phones.
- Shareable card: 1200×630 PNG (download button + copy link), also used as the link preview.

### Next steps (in order)

1. **Founder tests with friends**: try the report on beginner friends' usernames and note what is
   confusing. Fix wording or bugs before building anything new.
2. ~~Open questions for the founder~~: answered 2026-12-10 (see Decisions log).
3. ~~Small polish~~: done 2026-12-10 (card rating switch, long usernames, one-game opening rows
   hidden, Chess.com opening names cleaned and matched to Lichess names).
4. **Live demo** (PLAN.md: from week 3): deploy `web/` to Vercel and `api/` to Railway / Fly.io /
   Modal on free tiers, set `SITE_URL` and `API_URL`. Needs the founder's accounts on those
   services, so ask first. **At the live demo, make the GitHub repo public**, but only after checking
   the code and the whole git history for secrets, and after adding a screenshot and the live link to
   the README.
5. **Next feature: twin bot at your rating** (MVP checklist item 2): opening book from the
   player's own games + Maia-2 at their rating, played on react-chessboard + chess.js.
   Needs new installs (maia2 with PyTorch, which is large; react-chessboard, chess.js), so ask
   before installing.

Remaining MVP checklist (one at a time, in order):
1. Username import + Style Report + shareable card ← done 2026-12-10
2. Twin bot at your rating (opening book + Maia-2) ← next feature
3. +100 / +200 levels
4. Post-game "where your better twin differed" (top 3 moments)
5. Accounts, saved games, progress chart
6. Move-match % on every twin

## Stack (stick to this)

| Layer | Pick |
| --- | --- |
| Web app | Next.js (React, TypeScript) in `web/` |
| Chessboard UI | react-chessboard + chess.js (do NOT use chessground, it is GPL-3) |
| Backend + AI | Python, FastAPI, python-chess, maia2 in `api/` |
| Judge engine | Stockfish, server side only |
| Game import | Lichess API, Chess.com PubAPI |
| Database + login | Supabase (later) |
| Hosting | Vercel (web) + Modal / Railway / Fly.io (Python) |
| Payments | Stripe (later, at beta) |
| Analytics | PostHog (later) |

## Rules for the chess logic

- Stockfish only judges moves; it never picks the twin's moves. An LLM never picks moves.
- GPL-3 code (python-chess, Stockfish) stays on the server only.
- Use Maia-2 (MIT). Never copy the original Maia repo (GPL-3). Check Maia-3's license before using it.
- Lichess: one request at a time; back off on HTTP 429. Cache imports.
- Import only games the user asks for. Never show engine moves for a game in progress elsewhere (fair play).

## Working rules for Claude Code

1. Work in small steps; build one feature at a time and test it.
2. Explain each step in simple language. The founder is a beginner with no coding experience.
3. Ask before installing anything new (packages, tools, services).
4. Commit to git after each working step.
5. Keep this file updated with goals, stack and decisions.

## Test accounts

Lichess `imoglosing`, Chess.com `Gamersweez` (founder, ~1800).

## How to run

See `README.md`. Backend: `api\.venv\Scripts\python -m uvicorn app.main:app --port 8000` (from `api/`;
restart it after changing Python code, since `--reload` can hang on Windows).
Website: `npm run dev` (from `web/`). The website reads the backend address from `API_URL`
(default `http://127.0.0.1:8000`).

## Gotchas

- Lichess returns 404 on the games export without a `User-Agent` header. Always send one.
- `web/` uses Next.js 16 with Cache Components: read `web/node_modules/next/dist/docs/` before
  writing Next.js code; data reads that depend on the URL must sit inside `<Suspense>`.
- `strftime("%-d")` doesn't work on Windows; format dates in Python by hand.
- `uvicorn --reload` can hang on Windows after a file change. If the API serves stale data, stop it
  and start it again.
- Report numbers were checked against the PLAN.md prototype (founder accounts) and match.

## Decisions log

- 2026-12-10: Project set up; CLAUDE.md created from PLAN.md.
- 2026-12-10: GitHub repo is **private** for now (PLAN.md has business research). Make public later.
- 2026-12-10: Style Report v1 built. Last 1,000 standard games per account; 1-hour file cache.
  Report is a server-rendered page at `/report/{lichess|chesscom}/{username}` so it can be shared.
- 2026-12-10: Design: cool chessboard palette (ink `#1B2A41`, paper `#F3F5F7`), Bricolage Grotesque +
  Public Sans, "mirror" reflection of the name as the signature element. Wins blue `#2563C9`,
  losses orange `#D9480F`, draws grey (checked for colour-blind safety; teal/magenta failed).
- 2026-12-10: Report made beginner-friendly: a plain-English line under every number; "Your style in
  3 sentences" (built in `api/app/report.py` → `style_summary`) and "Your top 3 things to train" at the top.
  Rule from now on: every new number in the UI gets a one-line plain-English explanation.
- 2026-12-10: Shareable card: 1200×630 PNG at `/report/{site}/{user}/card` (`?download=1` to save),
  same card as the link preview (`opengraph-image.tsx`). Drawn with `next/og` (no new package);
  fonts are static TTFs in `web/assets/` (Google Fonts, OFL). Set `SITE_URL` when deployed.
- 2026-12-10: Card rating: a time-control switch (Bullet / Blitz / Rapid…) next to the card. Default is
  the most-played time control; the label is always shown ("Bullet 1593"). The card URL takes
  `?speed=blitz`; a shared report link takes `?card=blitz` so its link preview shows that rating.
- 2026-12-10: Repo stays private until the live demo. Then make it public after a secrets check of
  the code and git history, with a screenshot and the live link in the README.
- 2026-12-10: Opening rows need at least 2 games everywhere. Chess.com opening names are cleaned in
  `api/app/importers.py` (`_opening_from_chesscom`): moves removed, apostrophes/accents restored, and
  Lichess names used where the sites differ (Queen's Pawn Game, Indian Defense, Italian Game).
- 2026-12-10: "Things to train" checks every opening family (not just the 6 shown), counting one as a
  weakness only with 8+ games (`MIN_OPENING_GAMES`) and a score 15+ points below overall. At most one
  per colour: the lowest-scoring one.
