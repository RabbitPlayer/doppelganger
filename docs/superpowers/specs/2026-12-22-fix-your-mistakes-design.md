# Fix your mistakes: find the better move, then prove it

## Why
Bots built from your own games now exist elsewhere (Chessiverse, Chessrank), so the twin alone doesn't set us apart.
The value has to be in getting better. Players ask to train on their own mistakes, and complain that other tools
pick old mistakes, call everything but the best move a blunder, and don't explain why.

**Goal:** a player opens one page, trains on up to 5 mistakes from their real recent games, and has a reason to
come back when those mistakes are due again.

**It has failed if** it feels like a random puzzle page, rejects good moves, or makes people wait at an empty screen.

**Not in this version:** accounts, syncing between devices, reminders, a streak, proof that mistakes get rarer in real
games (needs accounts), PGN upload, AI-written text. The better game review with a move in your style is the **next**
project, with its own design.

## Approaches
- **A. Puzzle only:** find a better move, next one. Quick, but common elsewhere.
- **B. Play the whole game out:** feels real, but only one or two mistakes per session.
- **C. Find it, then prove it (founder's choice, 2026-12-22):** find a better move, then play 5 more moves without
  a new mistake. Short, and it shows the player can handle the position, not just one move.

## What the player sees
New page `/train/{site}/{username}`, reached by a "Fix your mistakes" button on the report and play pages.

```
Fix your mistakes
14 mistakes in your last 20 games. 5 of them left a piece where it could be taken.
[Start: 5 mistakes]                         (2 are back for a check today)

Mistake 2 of 5 · Blitz · 14 Dec · move 23 · you lost this game (see the game)
[ board ]   You played Rd1. This leaves your knight on e4 attacked by your opponent's pawn...
            1. Find a better move
            2. Keep it for 5 moves   ●●●○○   against a bot rated 1650, like your opponent
            Fixed! We'll check it again in 3 days.
```

1. **Find it.** The board shows the position before the mistake, with your old move and one sentence on what went wrong.
   - *Good move:* go to step 2. Any move without a question mark counts, not just the engine's favourite.
   - *Better, but not good yet:* "There's something even stronger." Doesn't count against you.
   - *Still a mistake* or *the same move:* counts as a wrong try. After 2 wrong tries you can press "Show me a move";
     you then play it yourself and go on to step 2.
2. **Prove it.** The bot answers and you play 5 more moves. A mistake or blunder stops the run, says why in one sentence,
   and offers "Try this part again". Inaccuracies are fine. Winning, or a draw reached without a mistake, passes early.
3. **Result.** *Fixed* = no "Show me", at most one wrong try, and step 2 passed the first time. Otherwise it's
   *practised* and comes back tomorrow. You can always skip a mistake.
4. **End of session:** how many you fixed, how many come back and when.

Empty states, each in plain words: still scanning, no mistakes found, too few games, engine missing or stopped.
All text in English and Russian (`t()`). Every number gets a one-line explanation.

## When a mistake comes back
- Not fixed: tomorrow. Fixed once: in 3 days. Fixed twice in a row: in 10 days. Fixed three times: done.
- A failed check starts again at "tomorrow". Days follow the player's own calendar.
- A session is up to 5: due ones first, then new ones, biggest loss of winning chances first.
- Saved in the browser (`localStorage` key `train`, per site and username, at most 100 mistakes). The page says that
  another device or cleared browser data starts fresh.
- The browser keeps each started mistake whole, so it can return after its game leaves the newest 20.

## Finding the mistakes (`api/app/twin/mistakes.py`)
- The newest 20 finished standard games with at least 10 moves by each side, all time controls.
- Each of your moves is graded by the existing rules (`score_game`, `question_mark`, depth 12) at your rating **in that
  game**. Only mistakes and blunders are kept, so opening theory and already decided games are left out.
- **Fairness filter:** Twin +200's ideas (Maia-2 at your rating +200, after the +200 safety check) must include a move
  graded good, with at least a 5% chance (`MIN_IDEA`). The most likely such move is what "Show me a move" shows. If there is none, the position is too hard to
  be fair training and is dropped. So the shown move still comes from Maia-2, and Stockfish only judges.
- At most 3 mistakes per game, 30 in total.
- Runs in the background, newest game first. Mistakes appear as games finish, so nobody has to wait for all 20.
  One game at a time on the server, players taking turns, so nobody waits for somebody else's 20 games.
- Results are saved per game id in `cache/mistakes-{site}-{user}.json`. Finished games don't change, so a later visit
  only scans new games. A version number in the file forces a rescan if the rules change.
- The endpoint reads a saved file, so it must call `_check_username`.

## Sentences (`explain.py`)
- `explain()` gets an `opponent` setting: "your twin" (default, today's text unchanged) or "your opponent"
  ("двойник" / "соперник").
- The mistake's sentence is sent in both languages, because the browser may keep it after the player switches language.

## The bot
- Maia-2 at **your opponent's rating in that game**, same time control, no opening book and no safety check. It uses the
  existing repeat rule and, under 750, the existing mistakes on purpose. If the rating is missing, yours is used.
- Each new attempt gets a new id, so the bot can answer differently and you can't just memorise the line. Within one
  attempt, the same moves always get the same answer.

## API
- `GET /train/{site}/{user}` -> `{status: "scanning"|"done"|"no_engine"|"failed", games_done, games_total, mistakes: [...]}`.
  The page asks every 3 seconds while scanning. A mistake has: id (game id + half-move), game link, date, time control,
  colour, result, both ratings, moves up to the position, position, your move, win chances before and after, kind,
  sentence (en, ru), and a token.
- `POST /train/{site}/{user}/try` `{mistake, move}` -> verdict and message; if good, also the bot's first reply and an
  attempt token.
- `POST /train/{site}/{user}/show` `{mistake}` -> Twin +200's move.
- `POST /train/{site}/{user}/move` `{mistake, moves, token}` -> your move's label, then either the bot's reply with a new
  token, "passed", or "stopped" with a sentence.
- The server stores no training progress.

## Fair play
- Only finished games are imported, and only positions from the scan can be trained. Tokens (`signing.py`) cover the
  mistake's facts, ratings and moves, and every move of an attempt, so nobody can send a position from a live game.
- Mistake tokens must survive a restart, so they depend on `GAME_SECRET` (already set on the live server).
- The answers never contain an engine move.

## Website
- `web/src/app/[lang]/train/[platform]/[username]/page.tsx`, `components/train/` (overview, one mistake, end of session),
  proxies under `web/src/app/api/train/`, and the schedule as plain functions in `web/src/lib/training.ts`.
- Reuses `PlayBoard`, the themes and the existing sounds. No new package.
- The board must not move on screen while playing; works at 390 px.

## Tests and checks
- Python, test first: which mistakes are kept, the fairness filter, caps, saved scans and new games only, sentences in
  both languages with "opponent", tokens refused when anything is changed, passing, stopping, early win and draw,
  bot rating.
- Website (`npm test`): the schedule (tomorrow / 3 / 10 / done, reset, due order, day change, the 100 limit).
- `scripts/train_check.py`: a full session through the API. `ui_check.py`-style browser check on desktop and phone, EN and RU.
- On real games: scan the founder's account and **read every mistake and sentence by hand** before going live. Measure
  the scan time on the live server and correct the waiting text if needed.
- Existing tests, review text and twin play must not change.

## Build order
1. Finding mistakes, with the sentence change. 2. The scan and its endpoint. 3. Try, show and prove. 4. The schedule.
5. The page. 6. Buttons, Russian, phone. 7. Real-game check, then live after the founder's OK.

## Calls made here (the founder can change any)
20 games; 5 mistakes per session; 5 moves to prove it; one wrong try allowed; 1 / 3 / 10 days; at most 3 per game;
positions that even Twin +200 wouldn't solve are left out.

## Known limits
- We have no usage numbers yet, so whether people return has to be asked, not measured.
- Scan time on the live server is unknown until measured.
- The sentence rules don't know pins, skewers or trapped pieces and then fall back to a general sentence.
