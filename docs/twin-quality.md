# Twin quality: move-match %

How often does the twin pick the move the player actually played? We hide each player's newest 10%
of games, build the twin only from their older games, and check every position in the hidden games
where it was the player's move. This is the main quality number from PLAN.md.

- **Twin**: the player's own opening book while the position is in it (their most-played move),
  then Maia-2's top move at their rating.
- **Plain Maia-2**: Maia-2's top move at the player's rating everywhere (no opening book).
- **Random**: a random legal move (exact average).
- **Twin, as it plays**: the twin picks moves at random by their weights, so this is the chance its
  actual pick matches. It's lower than the Twin number on purpose: variety makes it feel human.

| Player | Hidden games (your moves) | Twin | Plain Maia-2 | Random | Twin, as it plays | In your book |
| --- | --- | --- | --- | --- | --- | --- |
| Gamersweez (Chess.com) | 66 (2128) | **54.9%** | 49.9% | 4.6% | 45.7% | 11.7% of moves |
| imoglosing (Lichess) | 10 (318) | **58.8%** | 52.8% | 5.1% | 49.2% | 11.3% of moves |

## Details

### Gamersweez (Chess.com)

- 660 games: learned from the older 594, tested on the newest 66 (Nov 29, 2026 to Dec 9, 2026), 2128 of the player's moves.
- Inside the opening book (250 moves): Twin 73.2% vs plain Maia-2 30.0%. Outside the book both play Maia-2's move, so the whole difference comes from here.
- Bullet: 1603 moves, Twin 55.3%, Maia-2 50.1%, random 4.6%.
- Blitz: 525 moves, Twin 53.9%, Maia-2 49.1%, random 4.5%.

| Level | Matches your move, no safety check | With the safety check | Moves the check changed |
| --- | --- | --- | --- |
| Twin +100 (skips blunders) | 55.3% | 55.5% | 105 of 1878 moves after the book (5.6%) |
| Twin +200 (skips mistakes or blunders) | 55.6% | 55.5% | 160 of 1878 moves after the book (8.5%) |

Matching stays about the same at every level: Maia-2's rating setting changes its favourite move only a
little. The safety check (Stockfish looks at Maia-2's top 5 ideas and the level skips the ones that lose
too much) changes only a few moves, so the stronger twins still play like the player; Twin is never checked.

### imoglosing (Lichess)

- 104 games: learned from the older 94, tested on the newest 10 (Dec 9, 2026 to Dec 9, 2026), 318 of the player's moves.
- Inside the opening book (36 moves): Twin 83.3% vs plain Maia-2 30.6%. Outside the book both play Maia-2's move, so the whole difference comes from here.
- Blitz: 318 moves, Twin 58.8%, Maia-2 52.8%, random 5.1%.
- Small sample (under 1000 moves): these numbers can move a few points either way.

| Level | Matches your move, no safety check | With the safety check | Moves the check changed |
| --- | --- | --- | --- |
| Twin +100 (skips blunders) | 56.3% | 54.7% | 10 of 282 moves after the book (3.5%) |
| Twin +200 (skips mistakes or blunders) | 56.3% | 54.7% | 21 of 282 moves after the book (7.4%) |

Matching stays about the same at every level: Maia-2's rating setting changes its favourite move only a
little. The safety check (Stockfish looks at Maia-2's top 5 ideas and the level skips the ones that lose
too much) changes only a few moves, so the stronger twins still play like the player; Twin is never checked.

_Measured Dec 10, 2026 with `python -m app.twin.evaluate`._

## Strength: the levels against each other

Move-match shows the levels still play like the player; this shows they are stronger. Bot against bot,
Gamersweez's bullet twin (rating 1593), 30 games per pairing, colours swapped each game
(`scripts/level_match.py`, wins–draws–losses for the first-named side):

| Pairing | Result | Score |
| --- | --- | --- |
| Twin +200 *without* the safety check vs Twin | 7–6–17 | 33% |
| Twin +200 with the check vs Twin +200 without it | 24–6–0 | 90% |
| Twin +100 with the check vs Twin | 25–4–1 | 90% |
| Twin +200 with the check vs Twin +100 with the check | 17–8–5 | 70% |
| Twin +200 with the check vs Twin | 28–2–0 | 97% |

Without the check, +200 was no stronger than Twin (asking Maia-2 for a higher rating barely changes how
strong it plays). With it, the order is right: Twin < +100 < +200. Bots punish blunders every time, so
the gaps against a human will be smaller than these scores suggest.

## Repeats: going back and forth

Two users saw the twin move a knight back and forth (4 times in one game). Maia-2 looks at one position at a
time and doesn't remember the game, so nothing stopped it from undoing its own moves. Now a likely move that
goes straight back, puts the twin's pieces back where they stood in its last 4 moves, or repeats a position keeps
only 2% of its chance (captures, pawn moves, castling, getting out of check and saving a piece in danger never
count). When Maia-2's own estimate gives the twin under 30%, it may still repeat a position: a draw suits it then.

Each level plays itself, Gamersweez's bullet twin (rating 1580), 60 games per level, same random seed before and
after (`scripts/level_match.py chesscom Gamersweez --compare repeats --games 60 --seed 7`):

| Level | Straight-back moves | Repeated positions | Games with 4+ shuffles by one side | Threefold draws |
| --- | --- | --- | --- | --- |
| Twin, before → after | 262 → 129 | 46 → 7 | 24 → 10 | 8 → 1 |
| Twin +100, before → after | 361 → 165 | 102 → 30 | 27 → 14 | 17 → 6 |
| Twin +200, before → after | 427 → 224 | 127 → 36 | 37 → 17 | 25 → 6 |

Is it still human? In the player's own 356 bullet games, 1.7% of their moves go straight back (174 of 10,501).
The Twin now does it in 2.0% of its moves (before: 4.6%). Move-match doesn't change: it is measured one position
at a time, without the game's history.

_Measured Dec 17, 2026._
