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

## Low ratings: mistakes on purpose

A 220-rated user said the twin's moves felt like his, but it was much stronger. Maia-2 has one group for all
players under 1100, so every low-rated twin played the same. How strong is that group? I measured 16 public
Chess.com players rated 217–1045 (newest 20 games each, outside the opening book; Stockfish depth 10 scores their
move and Maia-2's ideas in every position; `scripts/low_rating_check.py`). A mistake loses 10+ points of winning
chances, the same scale as the review. Only roughly balanced positions count (within 3 pawns): once a game is
lopsided, even losing a piece barely moves the winning chances, and low-rated games turn lopsided early.

Result: Maia-2's under-1100 group already makes as many mistakes as players rated ~750–1100, but fewer than
lower-rated players. So below 750 the twin now plays one of Maia-2's weaker ideas on purpose (one of its top 8
ideas that Stockfish says loses 10+ points, picked by Maia-2's own probabilities), with a chance of 0.02 per 100
points under 750 (220 → 0.11, about 1 move in 9). Stockfish only labels Maia-2's ideas; it never picks a move.

| Rating band | Players | Balanced moves | Players' mistakes per 100 moves | Twin before | Twin now |
| --- | --- | --- | --- | --- | --- |
| 217–298 | 5 | 830 | 30.1 | 24.9 | 30.9 |
| 310–419 | 3 | 513 | 25.0 | 21.3 | 26.0 |
| 500–621 | 3 | 598 | 28.3 | 23.5 | 25.7 |
| 802–815 | 3 | 756 | 20.9 | 22.5 | 22.5 (unchanged) |
| 945–1045 | 2 | 582 | 21.0 | 23.5 | 23.5 (unchanged) |

The twin's numbers are exact expected values over its move choices (not samples). Individual players vary a lot
(two players rated 217 and 338 make fewer mistakes than the twin), so the bands are steadier than single players.
Playing like the player's own moves drops by about 1 point (217–298: 37.4% → 36.3% of moves).

The chance was fitted on those 16 players, so it was also checked on 5 players it had never seen (rated 261–531):

| Unseen players | Balanced moves | Players' mistakes per 100 moves | Twin before | Twin now |
| --- | --- | --- | --- | --- |
| 261 | 129 | 40.3 | 27.7 | 34.0 |
| 304 | 167 | 21.6 | 20.4 | 26.7 |
| 492–531 (3 players) | 679 | 23.7 | 22.6 | 25.5 |
| All 5 | 975 | 25.5 | 22.9 | 26.8 |

On average the twin moved from a bit too clean to a bit too sloppy, with a smaller gap (2.6 → 1.3 mistakes per
100 moves), and both are within the noise of ~1,000 moves. Players differ more than any rating rule can follow:
the 261-rated player makes 40 mistakes per 100 balanced moves. Matching each player's own mistake rate (measured
from their games, like move-match) would fit better; that is a possible next step.

The levels: a 235-rated rapid twin, bot against bot, 30 games per pairing (`scripts/level_match.py --compare ladder`;
"before" = the same run with the mistakes on purpose switched off):

| Pairing | Before | Now |
| --- | --- | --- |
| Twin +100 vs Twin | 30–0–0 (100%) | 15–3–12 (55%) |
| Twin +200 vs Twin +100 | 21–3–6 (75%) | 15–4–11 (57%) |

Before, every low-rated level was Maia-2's under-1100 group, and the safety check alone made +100 unbeatable for
the Twin. Now each level makes mistakes on purpose at its own rating (+100 at 335 a bit less often than the Twin
at 235), so the steps are closer to real 100-point gaps (a 100-point gap means about a 64% score; 30 games can
move these numbers by about ±9 points). Lichess: its ratings rarely go below 750, so Lichess twins are almost never
affected; the calibration used Chess.com players only.

_Measured Dec 17, 2026._

## Brilliant and great moves

The after-game review and the Style Report celebrate your best moves, by fixed rules in `api/app/twin/move_ratings.py`
(the live move ratings use the same rules, so they always agree). Winning chances come from Stockfish at depth 12,
with a fresh engine memory for every position (otherwise the same question got a different answer depending on what
the engine had looked at before: 18 of 20 test positions differed).

- **Great !**: the only good move. The second-best move would cost 10+ points of winning chances, the game was still
  open (5-95%), you had more than one legal move, and it isn't simply taking back a piece that was just taken.
- **Brilliant !!**: a good sacrifice few would find. Your move newly offers 2+ pawns of material (a piece the other
  side can take for free, or with a cheaper piece, counted one capture ahead), is within 2 points of the best move,
  Maia-2 gives it under 15% at your rating, you weren't already winning (under 95%) and still have 40%+ after it.

A first version also counted pieces that were *already* attacked before the move. On the founder's newest games it
found 5 "brilliant" moves, all of them a quiet move that left an attacked piece where it was (one knight was "given
up" three moves in a row). Now only new risk counts. What it finds on the founder's games (Stockfish depth 12):

| Account | Games | Brilliant moves | One every | Time to look |
| --- | ---: | ---: | --- | ---: |
| Chess.com Gamersweez (newest) | 300 | 9 | 33 games | 20 s |
| Lichess imoglosing (all) | 104 | 6 | 17 games | 6 s |
| Either account, newest 20 games | 20 | 0 | | 1-5 s |

Checked by hand: 24...Rxd5 (exchange sacrifice, ...Rxd5 cxd5 Bxe3+) and 16.Bb5+ (...Kxb5 Rxd7) are real sacrifices;
17.Nxc7 is a fork the engine doesn't take, which is why the sentence says "You offered your knight", not "gave up".
The Style Report looks at your newest 20 games in the background (only moves that offer material *and* that Maia-2
finds unlikely go to Stockfish) and keeps the result for a day; the share card shows the count once it's known.

_Measured Dec 18, 2026._

## Move ratings: how often each label appears

Users found the labels too harsh. They already used winning chances (Lichess's formula and limits, 5 / 10 / 15 points)
and matched Lichess's own labels on the founder's analysed games, so the engine wasn't the problem. The formula was: it
fits strong players. Real results of 2,721 games between players of similar rating (Lichess and Chess.com, 26,125
positions, Stockfish depth 10):

| Rating | Real score when 3-5 pawns ahead | Lichess's formula says |
| --- | ---: | ---: |
| under 300 | 53% | 75-86% |
| 300-500 | 58% | 75-86% |
| 500-950 | 62-64% | 75-86% |
| 1700-2000 (116 positions) | 59% | 75-86% |
| over 2000 | 81% | 75-86% |

New rules (`win_chances` in `player.py`, `question_mark` in `move_ratings.py`; the live badges, the review's moments and
"Try again" all use them):

- Winning chances fit the player's rating: 50% at 0.00, steeper for stronger players (steepness 0.0009 + 0.001 per 1000
  rating points, never more than Lichess's 0.00368). This predicts the real results better in every rating band.
- A blunder loses 20+ points, a mistake 10+, an inaccuracy 5+ (Chess.com's published limits; it also adjusts to the
  rating, but doesn't publish how).
- In a decided game (still 5+ pawns ahead after the move, or already 5+ behind before it) at most an inaccuracy, and
  only for losing 10+ points.
- Moves of common opening theory (7,917 positions, `app/twin/theory.txt`) are at most an inaccuracy. The list also
  holds famous traps; the losing moves in them (2+ pawns) are left out.

Per 100 of the player's own moves, newest games, depth 12:

| Player | Games | Inaccuracy | Mistake | Blunder | Blunders a game |
| --- | ---: | ---: | ---: | ---: | ---: |
| blitz 277 | 40 | 8.4 -> 10.5 | 4.7 -> 5.6 | 12.7 -> **4.0** | 3.8 -> **1.2** |
| rapid 502 | 40 | 7.9 -> 7.9 | 4.4 -> 5.4 | 13.1 -> **4.8** | 3.6 -> **1.3** |
| rapid 803 | 33 | 10.5 -> 8.9 | 3.8 -> 5.0 | 10.5 -> **4.3** | 3.0 -> **1.2** |
| blitz 1700 | 40 | 10.2 -> 9.8 | 4.2 -> 4.4 | 6.4 -> **3.1** | 2.2 -> **1.1** |
| blitz 1920 (Lichess) | 40 | 10.8 -> 9.5 | 5.4 -> 6.9 | 7.8 -> **3.6** | 2.8 -> **1.3** |
| rapid 1911 (Lichess) | 20 | 9.6 -> 9.0 | 5.1 -> 5.4 | 4.5 -> **2.4** | 1.5 -> **0.8** |

On 16 of those games Lichess's own labels are known (533 moves): blunders 5.3 per 100 by Lichess, 5.6 by the old rules,
2.4 by the new ones; mistakes 4.3 / 4.9 / 5.8; inaccuracies 9.9 / 11.8 / 10.5. Depth 12 is good enough: of 56 blunders
in 24 games, 47 are still blunders at depth 18.

The twin's own checks (+100 / +200 safety check, mistakes on purpose under 750) keep the old formula, so the twins play
exactly as before. Measure again with `scripts/label_rates.py`; rebuild the theory list with `scripts/build_theory.py`.

_Measured Dec 19, 2026._
