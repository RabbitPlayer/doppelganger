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

### imoglosing (Lichess)

- 104 games: learned from the older 94, tested on the newest 10 (Dec 9, 2026 to Dec 9, 2026), 318 of the player's moves.
- Inside the opening book (36 moves): Twin 83.3% vs plain Maia-2 30.6%. Outside the book both play Maia-2's move, so the whole difference comes from here.
- Blitz: 318 moves, Twin 58.8%, Maia-2 52.8%, random 5.1%.
- Small sample (under 1000 moves): these numbers can move a few points either way.

_Measured Dec 10, 2026 with `python -m app.twin.evaluate`._
