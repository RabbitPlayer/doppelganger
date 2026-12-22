# Doppelganger

A chess web app that builds a bot from your own games ("your twin"), then lets you play
stronger versions of yourself (+100, +200 Elo, "Clean Twin" without your blunders).
Tagline: **"Beat the better version of yourself."** Full research brief: `PLAN.md` (private: only on the founder's PC, git-ignored, not in the repo).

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

### Done in session 2 (2026-12-10): the twin bot (plan: `docs/plans/2026-12-10-twin-bot.md`)

- Backend moved to **Python 3.12** (Maia-2 needs 3.10–3.12) with python-chess 1.11.2; reports for 8
  cached accounts and a fresh re-import of 764 founder games were identical before/after.
- `api/app/twin/`: `book.py` (your opening book), `maia.py` (Maia-2 wrapper), `player.py` (move picker +
  Twin / +100 / +200 levels), `service.py` (twins kept in memory), `evaluate.py` (move-match %).
- API: `GET /twin/{site}/{user}`, `POST /twin/{site}/{user}/move`, `GET /twin/{site}/{user}/quality`.
- Website: `/play/{site}/{user}` (board, settings, badges, game end, move-match card) and a
  "Play your twin" button on the report page.
- Quality (`docs/twin-quality.md`): Chess.com Gamersweez, 2,128 hidden moves: **Twin 54.9%**, plain
  Maia-2 49.9%, random 4.6% (inside the book: Twin 73% vs Maia-2 30%). Lichess imoglosing (318
  moves, small sample): Twin 58.8%, Maia-2 52.8%, random 5.1%. PLAN.md gate "twin beats base Maia
  on move-match" is met for the founder.
- Tests: 46 pytest tests in `api/tests/` (made-up games only). Scripts: `api/scripts/play_check.py`
  (full games through the API) and `api/scripts/ui_check.py` (full game in a hidden Edge browser, by
  tapping squares: desktop and 390 px phone both fit; promotion picker checked; fails if the board moves
  on screen during the game).

### Done in session 3 (2026-12-10): founder's test feedback

- Bug fixed: the page scrolled after every move (the move list used `scrollIntoView`). `ui_check.py` now fails
  if the board moves on screen.
- **Safety check for +100 / +200** (`api/app/twin/judge.py`, `guard()` in `player.py`): Stockfish 19 (depth 10)
  scores Maia-2's top 5 ideas; +100 skips blunders, +200 skips mistakes and blunders; Maia's probabilities
  still pick among the rest. Twin is never checked. Book moves aren't checked. Bot matches (Gamersweez
  bullet, 30 games each): old +200 *lost* to Twin 7–6–17 (Maia-2's rating setting barely changes strength,
  which is why the founder beat +200 easily); checked +200 beat Twin 28–2–0, +100 beat Twin 25–4–1, +200
  beat +100 17–8–5. Move-match barely moved (Gamersweez +200: 55.6% → 55.5%; Twin unchanged at 54.9%;
  Lichess imoglosing +100/+200: 56.3% → 54.7%, small sample). Full numbers in `docs/twin-quality.md`.
- Stockfish 19 installed (81 MB, founder approved) in `api/engines/` (git-ignored). The play page explains
  the safety check; a move's note says when the check skipped Maia ideas. Replies stay under 0.2 s.
- New: `api/scripts/level_match.py` (bot vs bot between levels), `evaluate.py --levels`. Tests: 62 pytest
  tests (Stockfish tests skip if the engine is missing). All commits pushed.
- Workflow: the founder installed the **superpowers** plugin; this session used its systematic-debugging
  (reproduce first, then fix) and test-first steps.
- At the end of the session Claude Code stopped the backend because the PC ran low on memory (Maia-2 +
  PyTorch use ~1 GB+). Nothing broken; start it again with the command in "How to run".

### Done in session 4 (2026-12-11): after-game review (MVP item 4)

Spec `docs/superpowers/specs/2026-12-11-after-game-review-design.md`, plan `docs/superpowers/plans/2026-12-11-after-game-review.md`
(superpowers workflow: brainstorm → design → plan → test-first tasks; branch `after-game-review`).
- Friend feedback that started it: a friend played their twin, was winning, played 48.Rh7?? (...bxc5+ and ...Nxh7)
  and lost. That game is the test case (`REVIEW_GAME` in `api/tests/fixtures.py`, moves only, no names).
- `api/app/twin/review.py`: Stockfish (depth 12) scores every position; your moves that lost 5+ points of winning
  chances, biggest first; Twin +200 = Maia-2 at rating +200 with the +200 safety check, its most likely move (no
  book); a moment needs that move to be different and 5+ points better; max 3. Also judges "Try again" moves.
- `api/app/twin/explain.py`: one plain sentence by fixed rules (allows mate, piece left hanging, fork, missed
  mate, missed win of material, loses material, or by winning chances). No AI.
- API: `POST /twin/{site}/{user}/review` (`{speed, you, moves, from_ply}`) and `POST .../review/try`
  (`{fen, move, played}`). Stateless.
- Website: Resign button (two taps), review under the board after every game ("3 moments where your better twin
  played differently"), cards with board + arrows (orange = yours, blue = Twin +200), winning-chances bar, sentence,
  **Try again** (puzzle on the card's board: good / better / still a mistake) and **Play on from here** (the game
  continues against the twin from that position; the next review covers only the new part). Board code moved
  into `web/src/components/twin/PlayBoard.tsx`.
- Friend's game with the real Maia-2 (Gamersweez bullet 1593 twin as stand-in): 48.Rh7 ("This put your rook on h7
  where your twin's knight can take it for free."), 12.Bb5+, 8.e5 ("Twin +200's Bb5 wins your twin's queen.").
  2.3 s per review (9 s the first time, while Maia-2 loads).
- Tests: 114 pytest tests. `scripts/review_check.py` (friend's game through the API) and `ui_check.py` now also
  check the review, a Try again move and Play on (desktop + 390 px phone, White + Black, `--resign-after N`).
- 2026-12-12: final review of the whole branch (fresh Opus reviewer) found 3 wrong-sentence bugs, all fixed test-first:
  an even trade (Nxd5 exd5) was called "can take it for free" and a recapture a "missed win" (sentences now count
  what your own move captured); a draw a player could only *claim* was scored as a finished draw (now only real
  threefold / 50-move draws); a fork of two rooks said "your rook and your rook" (now "both your rooks").
  Friend's game still gives 48.Rh7, 12.Bb5+, 8.e5. Branch merged into main and pushed.
- Workflow: the founder also installed the **ECC** plugin (everything-claude-code: many skills, agents and hooks)
  on 2026-12-12; not used yet. One of its hooks asks Claude to state the request before its first shell command.

### Done in session 5 (2026-12-17): small leftover bugs

- Stockfish crashing mid-review now says "The chess engine stopped while checking your game" with a Try again button
  (review status `engine_failed`; `no_engine` now only means it isn't installed). A failed "Try again" move says
  "Please try again" (the engine restarts on the next question).
- Engine-score line says "+ is good for you, − is good for your twin"; mate scores read "mate for you" / "mate for
  your twin".
- Resign: only the newest "Tap again to resign" can time out (an older 3-s timer no longer cancels it).
- Promotion picker sizes itself to the board (container-query units), so it fits the 200 px review-card board.
  Checked by build only, not yet seen in a browser on a card.
- Tests: 115 pytest tests.

### Session 6 (2026-12-17): live demo, in progress

Plan approved by the founder (steps: secrets check → fair-play fix → backend lock → Dockerfile → accounts → backend
live → website live → live tests → README). Founder's choices: backend on a Hugging Face Docker Space (its docs say
Docker Spaces need PRO, $9/month; if so, pay for PRO rather than Fly.io / Railway / Render); website on Vercel (free).
- Step 1, secrets check: all 40 commits and their messages scanned for keys, tokens, passwords, private keys and
  database URLs: none. `.env`, `api/cache/` (other players' games), models and Stockfish were never committed.
  Only the founder's own accounts and made-up test names appear.
- Step 2, fair play (signed games), done test-first: `api/app/twin/signing.py`. Every twin move returns a `token`
  (HMAC with `GAME_SECRET` over game id, player, time control, level and moves). The next move must bring the token
  for the game before your last move (your first move needs none); the review accepts a token for the whole game
  or for the game before your last move; each review moment carries `play_on_token` and `try_token`, and
  `/review/try` needs the latter. Inside one game the twin's random choices are fixed by the game id and moves
  (`signer.rng`), so re-asking can't re-roll the twin into copying a real opponent's move. Without `GAME_SECRET`
  the server picks a random secret at each start (games in progress end at a restart); the live server must set
  it. The website keeps the token in `TwinGame.tsx`. Checked: 137 pytest tests, `play_check.py` (18 full games),
  `review_check.py` (still 48.Rh7, 12.Bb5+, 8.e5) and `ui_check.py` (desktop White + 390 px phone Black: review,
  Try again and Play on all work).
- Commits now use the GitHub no-reply email (repo-local `git config user.email`). Before the repo goes public:
  rewrite the history to that email and remove PLAN.md from it (keep PLAN.md only on the founder's PC,
  git-ignored), then ask the founder once more before the force push.
- Step 3, backend lock (test-first, `api/tests/test_lock.py`): with `API_KEY` set, every call except `/health` needs
  the `X-Api-Key` header (else 401 "This server only answers the Doppelganger website."); without `API_KEY` (your PC)
  nothing changes. The website's server adds `X-Api-Key` (env `API_KEY`) and `Authorization: Bearer` (env `HF_TOKEN`,
  for the private Space) in `apiHeaders()` (`web/src/lib/report.ts`). Checked on the PC: no key / wrong key 401, right
  key 200; `ui_check.py --phone` full game through the locked setup. 153 pytest tests.
- Step 4, server package: `api/Dockerfile` (python:3.12-slim; torch 2.8.0 from the CPU-only index; Stockfish sf_19
  `stockfish-linux-x86-64-universal.tar.gz`, SHA-256 `9defc0d4…611f` from GitHub's asset digest, to
  `/usr/local/bin/stockfish`; Maia-2 files downloaded at build time before the code is copied; user 1000; port 7860),
  `api/.dockerignore`, `api/README.md` (the Space's settings block). Hugging Face builds it (no Docker on the PC).
- Live settings on the founder's PC: `C:\Users\Home\.doppelganger\live.env` (outside the repo: SPACE, API_URL,
  API_KEY, GAME_SECRET, HF_DEPLOY_TOKEN, HF_TOKEN). Never print, read aloud or commit its values. `api/scripts/live.py`
  reads it; `deploy_space.py` sends the committed `api/` tree to the Space as one new commit (git commit-tree, no project
  history), passing the token to git through environment config; `--status`, `--logs build|run`. `play_check.py` and
  `review_check.py` take `--live`.
- Step 5 part 1 + step 6 (backend live): the founder bought HF PRO and made the Space `Rabb1tmills/doppelganger-api`
  (private, Docker, CPU basic), address `https://rabb1tmills-doppelganger-api.hf.space`, plus two fine-grained tokens
  limited to it (deploy = write, website = read). First build ~1 min (Google Drive downloads worked). Cloud checks: no
  token -> 404 (private), HF token only -> `/health` 200 but API 401, both keys -> Lichess imoglosing (104 games) and
  Chess.com Gamersweez (679 games) import fine, Stockfish on; `review_check.py --live` still gives 48.Rh7, 12.Bb5+,
  8.e5 (12.4 s, first load); `play_check.py --live` 18 games all finished, replies 0.25-0.45 s from the PC (one 4.6 s).
- Sleep: the Space's runtime says `gcTimeout` 172800 s (48 h without visitors), not adjustable on CPU basic. Cold start
  measured with pause -> restart: server answers after 5 s, Chess.com import 6 s, first Maia-2 move 5 s (~17 s). While
  it's down, HF answers with its own 503 HTML page. `callApi()` (`web/src/lib/report.ts`) retries such answers every
  3 s for up to 2 minutes, then shows "The twin server is waking up…"; the loading screens mention the wake-up. Checked
  with the site on the PC against the paused Space: woke 10 s later -> twin page in 38 s; stayed paused -> message
  after 2 min. A real wake after 48 h asleep hasn't been seen yet: check it once.
- Step 5 part 2 + step 7 (website live): the founder made the Vercel project (Hobby, root `web`, env `API_URL`,
  `API_KEY`, `HF_TOKEN`): **https://doppelganger-rabbit.vercel.app**. Every push to main redeploys it. `SITE_URL` isn't
  set: link previews use `VERCEL_PROJECT_PRODUCTION_URL` (the first build still pointed at the project's first address,
  doppelganger-sable.vercel.app, which no longer exists; the next deploy fixed it).
- Step 8 (live tests): `ui_check.py --site <live>` desktop as White and 390 px phone as Black both pass (review, Try
  again, Play on; board stays still). Report, play page and the 1200×630 link-preview card load on the live address.
  Nothing sent to browsers (15 pages and script files) contains a secret or the Space's address. Screenshot:
  `docs/images/live-demo.png`.
- Step 9 (2026-12-17, founder's OK): history rewritten with `git filter-branch` (all 49 commits now use the no-reply
  email; PLAN.md removed from every commit, kept on the founder's PC and git-ignored). Backup of the old history:
  `C:\Users\Home\.doppelganger\repo-backup-2026-12-17.git`. After the force push GitHub still served old commits by
  their codes, so the old repo was renamed `RabbitPlayer/doppelganger-old` (private archive; can be deleted later) and a
  fresh **public** https://github.com/RabbitPlayer/doppelganger got the clean history (checked logged out: old commit
  codes 422, PLAN.md 404). Vercel must be reconnected to the new repo (Settings > Git), or pushes won't redeploy.

### Session 7 (2026-12-17 to 18): feedback from 3 users, done (all 5 items, fonts and sounds live)

Founder's list (order 1, 2, 3, 5, 4; plan approved): 1 twin shuffles pieces back and forth, 2 twin too strong for
low ratings, 3 brilliant moves (!!), 5 live move ratings toggle, 4 Russian (RU / EN).
- Item 1, repeats (done, test-first, `tests/test_repeats.py`): `repeats()` / `repeats_to_avoid()` in `player.py`. A likely
  move that goes straight back, puts the twin's pieces back where they stood in its last 4 moves, or repeats a position
  keeps 2% of its chance (`REPEAT_FACTOR`), only when other likely moves exist. Never counted: captures, pawn moves,
  castling, out of check, moving a piece in danger. Under 30% by Maia-2's own estimate (`Maia2.win_chance`, the value
  head; no engine) it may repeat a *position* (a draw suits it). Self-play, 60 games a level, seed 7: Twin shuffles
  262 -> 129, repeated positions 46 -> 7, threefold draws 8 -> 1 (+100 / +200 similar). The Twin now goes straight
  back in 2.0% of its moves; the founder does in 1.7% (bullet). Numbers in `docs/twin-quality.md`.
  `level_match.py --compare repeats` (`--no-repeat-rule` for the old twin).
- Item 2, low ratings (done, test-first, `tests/test_beginner.py`): `beginner_chance()` / `mistake_on_purpose()` in
  `player.py`. Calibration (`scripts/low_rating_check.py collect|fit`, 16 public Chess.com players 217-1045, names only
  in the scratchpad): measured in balanced positions (within 3 pawns; win-% drops saturate in lopsided games), Maia-2's
  under-1100 group makes as many mistakes as players ~750-1100, fewer than lower ones. So below 750 (`BEGINNER_BELOW`)
  the twin, with chance 0.02 per 100 points under 750 (220 -> 0.11), plays one of Maia-2's top 8 ideas that Stockfish
  (depth 10) says loses 10+ points, picked by Maia-2's probabilities; Stockfish is asked only when a mistake is due.
  Needs Stockfish (else unchanged); every level uses its own rating; deliberate mistakes pass the +100/+200 check.
  Move note says "on purpose" (`Choice.on_purpose`); `level_info(engine=)` gives `beginner_chance`, and the play page
  explains it ("about 1 of every N moves"). Pooled bands now match (217-298: players 30.1 mistakes per 100 balanced
  moves, twin 24.9 -> 30.9); 5 unseen players: 25.5 vs 22.9 -> 26.8. Ladder at 235: +100 vs Twin 100% -> 55%, +200 vs
  +100 75% -> 57%. Move-match -1 point. Single players vary more than any rating rule (one makes 40 per 100): a
  per-player mistake rate would fit better (not built). Founder's question about using the 220 user's games: not asked
  yet; calibrated without them.
- Items 1 + 2 are live (Space commit `a6848cf`, Vercel ok). Live checks: `play_check.py --live` (founder: 18/18 games,
  0 mistakes on purpose; a 146-rated public account: 18/18, mistakes on purpose happen, it now counts them),
  `ui_check.py --site` desktop with that account (level text shown; review, Try again, Play on ok).
- Item 3, brilliant moves (done, test-first, `tests/test_move_ratings.py`, `test_review_highlights.py`, `test_brilliant.py`):
  rules in `app/twin/move_ratings.py` (`rate_move`, `rate_game`, `sacrifice`; Brilliant / Great / Best / Good / Inaccuracy /
  Mistake / Blunder; details and numbers in `docs/twin-quality.md`). Stockfish analyses now start with a fresh hash
  (`game=object()`): before, answers depended on earlier searches. `evaluate` also returns the second-best score (multipv 2).
  Review: `highlights` (your !! and ! moves) shown above the moments, with a short CSS spark burst (none with reduced motion);
  `HighlightCard.tsx`. Style Report: `GET /report/{site}/{user}/brilliant` (`app/twin/brilliant.py`, background job, saved
  a day in `cache/brilliant-*.json`; newest 20 games; only material-offering moves Maia-2 finds unlikely go to the engine),
  `BrilliantMoves.tsx` section, and the share card says "!! N brilliant moves in my last 20 games" once known (the page
  redraws the card then). Founder: 9 in 300 Chess.com games, 6 in 104 Lichess games, none in the newest 20. A review now
  takes ~6 s instead of ~2.3 s (depth 12 + the highlight checks).
  Live since 2026-12-18 (Space commit `42fe0d6`, Vercel ok): `review_check.py --live` still 48.Rh7, 8.e5, 12.Bb5+ (19 s the
  first time while Maia-2 loads, then 5.8 s); `ui_check.py --site` desktop White + phone Black pass; the live report shows
  the section (first scan on the Space ~1 min, then 1-2 s from the saved result). Cards and the card line were checked on the
  PC with a made-up saved result (the founder's newest 20 games have no brilliant move).
- Item 5, live move ratings (done and live 2026-12-18, Space and website commit `bf11c36`): "Show move ratings" switch under the
  board (off by default) with a key of what each mark means. `POST /twin/{site}/{user}/rate` (`{speed, moves, plies?, token}`;
  same stamp rules as the review; labels only, never a better move) -> `useMoveRatings.ts` (each rating is stored under the
  game up to that move, so New game / Play on need no reset; failed questions are asked again after the next move) ->
  `RatingMark.tsx` (mark in the move list, badge on the last two moves' squares; laid over the board, no library hook).
  Looks and one-line meanings: `lib/ratings.ts`. `ScoreCache` (20,000 positions) keeps it fast. `ui_check.py --ratings` checks
  every move is rated, badges sit on the right squares and the review's best moves / moments carry matching marks: passes on
  the PC and live (desktop White, phone Black). `ui_check.py` now also waits until the buttons work (right after a deploy
  it clicked Start before the page's code had loaded).
- Fonts (2026-12-18, live, commit `9e94f96`): Unbounded + Onest, see the decisions log.
- Item 2 checked on two friends with their OK (2026-12-18; usernames stay out of the repo). Blitz 287: player 35.9 mistakes per
  100 balanced moves, twin 23.8 -> 29.5; rapid 502: 27.9, twin 25.4 -> 28.8; rapid 809: 16.3, twin 18.5 (no fix above 750).
  New twin vs old twin, 100 games: 32% at 287, 38.5% at 502. Strength estimate: before ~745 for all; now ~220-615 (287) and
  ~440-665 (502), the two methods disagree. The 287 friend will play their twin; if it still feels too strong, tune
  `BEGINNER_*` more (founder, 2026-12-18).
- `deploy_space.py` fix: after the history rewrite the local repo shares no commit with the Space, and HF's server hung
  up on git's long "have" list; it now fetches with `fetch.negotiationAlgorithm=noop`.
- Item 4, Russian (**live** since 2026-12-18, Space and website commit `7e3bac3`; the founder checked the text: no corrections):
  - Every text stands next to its translation in the code: `t("English", "Русский")`, on the backend (`api/app/lang.py`,
    language set per request from `?lang=ru`) and the website (`web/src/lib/i18n.ts`; `useT()` in client components,
    `getT()` from `lib/serverLang.ts` in server ones). **Every new text needs both.** English is the default everywhere.
    Opening names: `api/app/openings_ru.py`. Counted words go through `count()` / `plural()` (1 ход, 2 хода, 5 ходов).
  - Pages live in `web/src/app/[lang]/`; addresses didn't change: `web/src/proxy.ts` picks the language (cookie `lang` from the
    EN / RU switch, else the browser's language, else English; link-preview bots follow the link's `?lang=`).
  - Changing language in the middle of a game asks first, because the game on the board is lost.
  - Also fixed in English: the report's first sentence named replies wrongly (1.d4 c5 was "the Sicilian").
  - Checks: 229 pytest tests; `ui_check.py` in both languages; all Russian pages fit on desktop and 390 px phone with no
    English left; English reports for 34 saved accounts unchanged except that first sentence.
  - The founder's check list (private page with all 502 texts and screenshots): claude.ai artifact "Doppelganger in Russian".
- Sounds (founder's request, **live** since 2026-12-18, commit `7e3bac3`; the founder listened, asked for softer ones and
  approved those: sine tones only, gentle starts, keep them that way): `web/src/lib/sounds.ts` makes all of them in code (Web Audio; no files, nothing from other sites): move, capture,
  check, great, brilliant (0.7 s, with the sparks), win. Every move taps; the chimes are only for *your* great / brilliant
  moves: live when move ratings are on, and when their card comes into view (review, report). A blunder only has the ordinary tap
  of its move; draws and losses have no end sound. `SoundButton.tsx` (🔊 / 🔇, under the board and at the report's brilliant
  moves) is remembered in the browser (`localStorage` key `sounds`), on by default, quiet (`VOLUME`). Browsers allow no sound
  before the first tap. Tests: `npm test` in `web/` (Node's own test runner, no package); `ui_check.py` listens too: every
  move in the game must have made its own sound.

### Session 8 (2026-12-19): username bug, fixed and live (Space commit `6cd25b0`)

- `GET /twin/{site}/{user}/quality` built a file name from an unchecked username. On Windows a name with backslashes could
  read a `.json` file outside `api/cache/`; on the live (Linux) server a very long name gave a 500. Now `quality_file`
  refuses such names and the endpoint answers 404 "Unknown player." (`_check_username` in `main.py`, shared with the
  brilliant-move endpoint).
- `USERNAME_RE` ended in `$`, which in Python also allows a line break at the end of the name; it now ends in `\Z`.
- **Rule**: an endpoint that reads a saved file without importing games first must call `_check_username`.
- Checks: 248 pytest tests; strange names checked on the live server before and after the deploy.

### Session 9 (2026-12-19): fairer move ratings, looks and two themes (all live)

- The 287-rated friend: twin strength is OK ("still smart, but fine"). **Keep it as it is.**
- Part 1, move ratings (**live**, commit `97ca8ad`): labels use winning chances *at the player's own rating* (`win_chances(cp, rating)`,
  fitted on 2,721 real games; the twin's own checks keep the old `win_pct`, so the twins play as before). One rule for badges, review
  and Try again: `question_mark()` in `move_ratings.py`: inaccuracy 5+, mistake 10+, blunder 20+ points; in a decided game (5+ pawns) and
  for known theory (`theory.txt`, built by `scripts/build_theory.py`) at most an inaccuracy. Blunders per game: 2-4 -> about 1.
  Numbers in `docs/twin-quality.md`; `scripts/label_rates.py` measures them.
- Parts 2 + 3, looks and themes (**live**, merged into main 2026-12-19; website only, the Space didn't change):
  - `web/src/lib/look.ts` lists boards, piece sets and themes; `looks.css` / `themes.css` hold their colours; `<html>` gets
    `data-theme / data-board / data-pieces / data-effects` from a small script in `<head>`, so nothing flashes. Saved in `localStorage` key `look`.
  - Pieces: one picture per set (`npm run pieces`; originals in `web/assets/pieces/`), theme pictures: `npm run art`. **Only sets that allow
    any use** (BSD, MIT, Apache, CC0; no non-commercial, no GPL); authors in `public/pieces/LICENSES.txt` and on `/credits`.
  - Themes: Classic, **Velvet** (`velvet`, crimson) and **High Voltage** (`voltage`, neon blue): the founder's picks out of six. The other four
    were deleted; they are still in git history (commit "Six themes to choose from"). A new theme needs: look.ts, themes.css (its rule must
    come after the shared `[data-theme]:where(...)` rule, which is kept weak on purpose), build-pieces.mjs, build-art.mjs, its font in
    layout.tsx, LICENSES.txt; `npm test` fails if a set or theme has a missing or leftover file.
  - Live checks 2026-12-19: High Voltage on desktop, Velvet on a 390 px phone in Russian (full games, review, Try again, Play on), look_check
    on both. Once, on the first visit right after the deploy, the play page's buttons didn't react for 60 s; not seen again in 32 fresh
    visits (1.4-11 s) and not explained. Keep an eye on it.
  - Fixed on the way: a tap on a piece that was still gliding got lost (it counted for the square the piece had left).
  - `api/scripts/look_check.py`: every piece on every board has contrast 3+ at phone size, picking, remembering, gliding; `--shots
    theme:board:pieces` takes pictures. `ui_check.py --theme NAME` plays a game in a theme. `npm test` checks text contrast (4.5+).
  - Colours in components: use the names (`bg-card`, `bg-action text-on-action`, `var(--arrow-better)`...), never fixed colours, and don't
    name a colour in a text ("the blue arrow"): themes change them.

### Session 10 (2026-12-22): Fix your mistakes (**live**, Space and website commit `3d47a84`)

Why: personal bots now exist elsewhere (Chessiverse, free Chessrank clones), so the value has to be getting better. Founder chose
"find it, then prove it". Spec and plan: `docs/superpowers/{specs,plans}/2026-12-22-fix-your-mistakes*`.
- Page `/train/{site}/{user}` (buttons on the report and play pages): mistakes from your newest 20 games. Step 1: find a better move
  (any move without a question mark; after 2 wrong tries "Show me a move"). Step 2: keep the position for 5 moves against Maia-2 at
  your real opponent's rating. Up to 5 per session; back tomorrow, or after 3 and 10 days when fixed; saved in the browser
  (`localStorage` key `train`, `web/src/lib/training.ts`).
- Backend: `api/app/twin/mistakes.py` (which mistakes; a position where Twin +200 has no good idea of 5%+ is left out),
  `training.py` (background scan saved per game in `cache/mistakes-*.json`, players take turns game by game; the two steps),
  `signing.py` (tokens for mistakes and attempts), endpoints `/train/...` (`GET`, `/try`, `/show`, `/move`). If the rules for finding
  mistakes change, raise `RULES_VERSION`.
- `explain(opponent="opponent")` says "your opponent" instead of "your twin". Bug fixed for the review too: a traded piece is no longer
  called lost or won (only what's won or lost on balance is named).
  And a piece you can simply take back is no longer called a fork.
- Founder's accounts: 41 and 47 mistakes in 20 games each; a scan takes about 110 s on the PC; on the live server the first
  mistake came after 15 s (31 s when two players scanned at once) and 10 of 20 games took 74 s.
- Check: `scripts/train_check.py chesscom Gamersweez [--phone --lang ru --theme velvet]` trains real mistakes in a hidden browser; it
  fails if the feedback or buttons are off the screen.
- **Next, chosen by the founder:** a really good game review that shows the best move that fits *your* style. Maia-2 only knows your
  rating, so test on hidden games that adding your openings and habits predicts your moves better before calling it "your style".
- Before charging money: read Chess.com's API terms and ask for written permission (its help pages speak of non-commercial tools).

### What's live now (2026-12-22)

https://doppelganger-rabbit.vercel.app (Vercel, redeployed by every push to main) + the private Space on CPU basic (app code from
commit `3d47a84`; deployed by hand with `deploy_space.py`). No open branches; nothing half-finished.
- **Fix your mistakes** (`/train/...`): checked live on 2026-12-22 on desktop (EN) and a 390 px phone (RU), plus a normal twin game.
- Style Report (Lichess + Chess.com) with brilliant moves and the share card; twin bot (Twin / +100 / +200) with fewer repeats
  and weaker play under 750; live move ratings switch; after-game review with Try again and Play on.
- The whole site in Russian and English (EN / RU switch), the new fonts, and sounds with a 🔊 / 🔇 button.
- The Look button: themes Velvet and High Voltage, 7 boards, 8 piece sets, gliding pieces, a clear last move.
- Checked live on 2026-12-18 with a simulated phone and desktop: full games in RU and EN (review, Try again, Play on, a sound for
  every move), home and both report pages. Not yet checked: the sounds on a real phone.

### Next steps (in order)

1. **User feedback on the Russian version**: show the live site to the 3 users again; is any Russian text confusing or
   unnatural? Also ask about the sounds (on a real phone), Twin +200 (fair, too hard, still human?) and the review (are the
   sentences right, is "Try again" useful?). Fix wording and bugs before building anything new.
2. **Next feature (founder, 2026-12-22): a better game review with the best move that fits your style** (see Session 10; design it first).
3. **Then: accounts, saved games, progress chart** (MVP item 5).

Keep an eye on:
- The first real wake-up of the Space after 48 h without visitors (not seen yet).
- **Known twin issues** (not fixed yet):
   - +100 / +200 don't check opening-book moves (they play the founder's own openings as-is). If a book
     blunder shows up at +200, consider checking book moves there too.
   - Bot-vs-bot scores overstate the level gaps for humans (bots punish every blunder). If +200 feels too
     strong or too weak, tune `GUARD` in `player.py` (15 / 10 points of winning chances) or the depth.
   - The backend needs a lot of memory (~1 GB+); on the founder's PC Claude Code may stop it when memory
     is low. Close other big programs while playing.
   - Players over ~1900, and 750-1100: Twin / +100 / +200 pick moves alike (Maia-2 has one group for under 1100
     and one for 2000+); only the safety check separates them. Under 750 they differ since 2026-12-17 (mistakes
     on purpose, see "Session 7"). The page explains both.
   - Chess.com ratings run lower than Lichess ratings (Maia-2 learned from Lichess), so a Chess.com twin
     may play a bit weaker than its owner. Could test rating offsets with `evaluate.py`.
   - Against random moves the twin sometimes stalemates instead of mating (sampling): 3 of 18 API games,
     and 2 of 4 browser games against a pawn-pushing test player. Watch real games; if it shows up
     against people, add a "don't stalemate when winning" check (a rule, not an engine picking moves).
- **Known review gaps**: the explanation rules don't know pins, skewers or trapped pieces (they fall back to "This loses
  your bishop within a few moves" or the winning-chances sentence); a review holds the shared Stockfish for several
  seconds, so other players' +100/+200 moves wait.

Remaining MVP checklist (one at a time, in order):
1. Username import + Style Report + shareable card ← done 2026-12-10
2. Twin bot at your rating (opening book + Maia-2) ← done 2026-12-10
3. +100 / +200 levels ← done 2026-12-10 (Maia-2 rating + 100/200 + Stockfish safety check; Clean Twin not yet)
4. Post-game "where your better twin differed" (top 3 moments) ← done 2026-12-11
5. Accounts, saved games, progress chart ← after the better game review
6. Move-match % on every twin ← done 2026-12-10 (measured in the background when a twin is opened)

## Stack (stick to this)

| Layer | Pick |
| --- | --- |
| Web app | Next.js (React, TypeScript) in `web/` |
| Chessboard UI | react-chessboard + chess.js (do NOT use chessground, it is GPL-3) |
| Backend + AI | Python **3.12**, FastAPI, python-chess 1.11, maia2 0.11 + torch 2.8 (CPU) in `api/` |
| Judge engine | Stockfish 19, server side only (`api/engines/`, git-ignored); judges +100/+200 candidates |
| Game import | Lichess API, Chess.com PubAPI |
| Database + login | Supabase (later) |
| Hosting | Vercel (web, free Hobby) + Hugging Face Docker Space (Python, CPU basic, private; needs PRO) |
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
Tests: `api\.venv\Scripts\python -m pytest` (from `api/`) and `npm test` (from `web/`, the sounds). Move-match report:
`api\.venv\Scripts\python -m app.twin.evaluate chesscom:Gamersweez lichess:imoglosing --doc ../docs/twin-quality.md`.
Level strength (bot vs bot): `api\.venv\Scripts\python scripts/level_match.py chesscom Gamersweez --games 30`
(`--compare ladder` for +100 vs Twin and +200 vs +100). Add `--levels` to the move-match command to measure
+100 / +200 with and without the safety check (needs Stockfish, ~4 min).
Browser check: `api\.venv\Scripts\python scripts/ui_check.py chesscom Gamersweez --phone --out <folder>`
(backend + website running; `--black` to play Black, `--smart` for a test player that reaches promotions,
`--resign-after N` to resign early; `--lang ru` plays in Russian and fails if English words are left; every run also checks the after-game review, Try again and Play on).
Training check: `api\.venv\Scripts\python scripts/train_check.py chesscom Gamersweez --phone --lang ru --out <folder>` (backend + website
running, Stockfish needed for the test player).
Review check: `api\.venv\Scripts\python scripts/review_check.py chesscom Gamersweez` (backend running; the friend's
game must give 48.Rh7 as a moment). The review only accepts stamped games, so start the backend *and* the script
with the same `GAME_SECRET` (PowerShell: `$env:GAME_SECRET = "local-check"` in both windows).

## Gotchas

- Lichess returns 404 on the games export without a `User-Agent` header. Always send one.
- `web/` uses Next.js 16 with Cache Components: read `web/node_modules/next/dist/docs/` before
  writing Next.js code; data reads that depend on the URL must sit inside `<Suspense>`.
- `strftime("%-d")` doesn't work on Windows; format dates in Python by hand.
- `uvicorn --reload` can hang on Windows after a file change. If the API serves stale data, stop it
  and start it again.
- Report numbers were checked against the PLAN.md prototype (founder accounts) and match.
- **Backend must be Python 3.12** (`py install 3.12`, venv via `py -V:3.12 -m venv .venv`): maia2 refuses
  3.13+ and pins torch 2.8 and python-chess < 2. Python 3.14 is still the system default.
- Maia-2 model files (2 × 280 MB) live in `api/models/maia2/` (git-ignored); they download from Google
  Drive on first use and are checked against fixed SHA-256 fingerprints.
- react-chessboard v5: `boardStyle` *replaces* the default style, so spread `defaultBoardStyle(8)` first.
  It has no promotion dialog (we built one) and pieces are named like `wP`.
- The React lint (react-hooks v7) flags `performance.now()` / `Math.random()` in components even inside
  click handlers: put them in small helpers outside the component.
- python-chess runs Stockfish on a non-daemon thread: a judge that isn't `.close()`d keeps Python from
  exiting (tests and scripts hang at the end). The server closes it on shutdown (FastAPI lifespan).
  On Windows, start the engine with an absolute path.
- Stockfish: official `stockfish-windows-x86-64-universal.zip` from the sf_19 GitHub release (81 MB,
  SHA-256 `3c8bf1f9…48a7`), unzipped into `api/engines/` (gives `api/engines/stockfish/*.exe`). Or set
  `STOCKFISH_PATH`. Without it, +100 / +200 still play, unchecked.
- `scrollIntoView` scrolls the whole page too, not just the nearest box: it made the board jump after
  every move. To scroll inside a box, set that box's `scrollTop`.
- Pages stream in (Suspense): the finished part sits hidden in the page before it's shown. Browser checks must wait
  for a *visible* element (`offsetParent !== null`), or they click a hidden copy.
- The Windows console (cp1251) can't print "→": check scripts call `sys.stdout.reconfigure(encoding="utf-8")`.
- Next.js 16 `next dev` writes to `.next/dev`, so `npm run build` can run while the dev server is up.
- Hugging Face Spaces: git's v2 fetch fails there ("expected 'acknowledgments'"), so `deploy_space.py` uses protocol v1;
  the Space README's `short_description` must be 60 characters or fewer; a private Space answers 404 without a token;
  a restart through the API keeps the old copy answering until the new one is up (pause first to test a cold start).
- Next.js memoizes identical GET `fetch` calls within one render: a retry loop gets the first answer back unless each
  retry passes its own `AbortController` signal (see `callApi`).
- Headless Edge screenshots can't go below ~500 px wide (pages look cut off). For phone checks use
  `scripts/ui_check.py --phone`, which emulates a real 390 px screen.

## Decisions log

- 2026-12-10: Project set up; CLAUDE.md created from PLAN.md.
- 2026-12-10: GitHub repo is **private** for now (PLAN.md has business research). Make public later. (Public since 2026-12-17.)
- 2026-12-10: Style Report v1 built. Last 1,000 standard games per account; 1-hour file cache.
  Report is a server-rendered page at `/report/{lichess|chesscom}/{username}` so it can be shared.
- 2026-12-10: Design: cool chessboard palette (ink `#1B2A41`, paper `#F3F5F7`), Bricolage Grotesque +
  Public Sans (replaced 2026-12-18, see below), "mirror" reflection of the name as the signature element. Wins blue `#2563C9`,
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
- 2026-12-10: Twin bot design (session 2). Opening book = positions before *your* moves in the first 30
  half-moves of your games for that time control (fewer than 20 games: all time controls), matched by
  position so transpositions merge; book moves are picked weighted by how often you played them. After
  the book: Maia-2 (blitz model for bullet/blitz, rapid model otherwise) at your current rating
  (+100/+200 for the levels), sampled from its probabilities ignoring moves under 2%. Your book is used
  at every level. The browser keeps the game; the server is stateless per move.
- 2026-12-10: No clock in v1 (founder's choice): the time control only picks games, rating and model.
- 2026-12-10: Move-match: newest 10% of games hidden, twin built from the rest; top-1 match for Twin,
  plain Maia-2 and random (exact 1/legal moves); also "as it plays" (sampled) and the inside-book split.
  Results cached a day in `api/cache/quality-*.json`.
- 2026-12-10: Safety check for +100 / +200 (founder's request after beating +200 easily). Stockfish judges
  Maia-2's top 5 candidates at depth 10 (~0.1 s); a candidate is skipped if it drops winning chances
  (Lichess formula) vs the best candidate by 15+ points (+100, "blunder") or 10+ points (+200, "mistake").
  The twin samples the rest by Maia probability (if only <2% moves pass, the likeliest of them). Twin
  stays pure; book moves unchecked. The move detail says how many ideas the check skipped.
- 2026-12-11: After-game review (founder's request after friend feedback). "Try again" = puzzle on the moment's
  position, then "Play on from here" (founder's choice). Sentences by fixed rules, not an AI (free, can't invent
  chess facts). A moment = your move lost 5+ points of winning chances and Twin +200's most likely move (Maia-2
  +200 with the +200 safety check, no book) is different and 5+ points better; max 3, biggest first. Winning
  chances (%) are the main number; the engine score in pawns is shown small, from your side. After "Play on",
  the review covers only the moves after the restart point. Resign needs two taps.
- 2026-12-17: Live demo hosting: website on Vercel (free Hobby plan, non-commercial until payments); backend on a
  Hugging Face Docker Space with the Linux Stockfish 19 build (`stockfish-linux-x86-64-universal.tar.gz`); HF PRO
  ($9/month) is OK if free accounts can't create Docker Spaces. Cheaper-looking options were weaker: Fly.io ~$13/month
  (shared CPU, slow wake-ups), Railway ~$20, Render $25 (prices checked 2026-12-17).
- 2026-12-17: Fair play: signed games (see "Session 6"), fixed before the live demo as CLAUDE.md required. Same game +
  same moves = same twin move, so the twin can't be re-asked until it copies a real opponent.
- 2026-12-17: Privacy before going public: commits use the GitHub no-reply email; the history will be rewritten to it,
  and PLAN.md (business research) stays private (removed from the public history, kept on the founder's PC).
- 2026-12-18: Fonts (founder's choice from side-by-side screenshots, EN and RU): **Unbounded** for headings and the logo,
  **Onest** for body text; both OFL with full Cyrillic. Replaces Bricolage Grotesque + Public Sans. Unbounded is wide, so
  headings use our own `heading-lg/xl/2xl/3xl` classes (`globals.css`), smaller than Tailwind's sizes, and names are sized
  from measured letter widths (`web/src/lib/displayWidth.ts`, used by `Mirror` and the card) so they stay on one line.
  Digits line up only where needed (`tabular-nums`). The Russian version says «ты».
- 2026-12-18: Russian: no i18n package, both languages side by side in the code; «ты»; no past-tense verbs about the player
  (the site doesn't know their gender): "Твой ход: Nf3", not "ты сыграл"; move notation stays Nf3.
- 2026-12-19: Themes: the founder picked Velvet (Crimson) and High Voltage (Neon Blue) from six variations. Classic stays the default.
