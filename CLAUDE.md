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

Feature 1 (in progress): enter a Lichess or Chess.com username → show a **Style Report**
(see "Style Report prototype" in `PLAN.md` for the target output).

Remaining MVP checklist (one at a time, in order):
1. Username import + Style Report + shareable card ← done 2026-12-10
2. Twin bot at your rating (opening book + Maia-2)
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

See `README.md`. Backend: `api\.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload` (from `api/`).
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
