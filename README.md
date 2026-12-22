# Doppelganger

**Beat the better version of yourself.** A chess app that learns how you play from your own games,
then lets you play stronger copies of yourself.

**Try it live: https://doppelganger-rabbit.vercel.app** (a free demo; if nobody has visited for two days, the
first page takes about half a minute while the server wakes up).

![Playing your twin, then the after-game review](docs/images/live-demo.png)

Enter a Lichess or Chess.com username and you get:

- a free **Style Report**: your openings with scores, results by colour and time control, how your games
  end, how you do against stronger and weaker players, your habits, engine stats (for games analyzed on
  the site), and the three things to train first;
- **your twin**: a bot you can play that opens with *your* moves, taken from your own games, then plays
  like a human at your rating using [Maia-2](https://github.com/CSSLab/maia2) (MIT). Levels: Twin,
  Twin +100, Twin +200. At +100 / +200, Stockfish takes a quick look at Maia-2's top 5 ideas and the twin
  skips blunders (+100) or mistakes and blunders (+200); Stockfish never picks the move. Every twin move is
  labelled "from your games" or "Maia";
- an **after-game review**: "3 moments where your better twin played differently". Stockfish finds the
  moves that cost you the most winning chances, Twin +200 (Maia-2) shows what it would have played, and one
  plain sentence says why ("This put your rook on h7 where your twin's knight can take it for free."). Try
  the position again as a puzzle, then play on from there against your twin. There's also a Resign button;
- **Fix your mistakes**: the moments that cost you the most in your newest 20 real games. Find a better move (any good
  move counts), then keep the position for 5 moves against a bot as strong as your opponent was. Mistakes come back
  after a few days until they're fixed for good;
- **your own look**: the "Look" button has two themes that change the whole site (Velvet and High Voltage), board
  colours and free piece sets. Your choice is remembered. The artists and licences are on the `/credits` page and in
  [`LICENSES.txt`](web/public/pieces/LICENSES.txt).

![The two themes: Velvet and High Voltage](docs/images/themes.png)

**How much does the twin play like you?** We hide a player's newest 10% of games, build the twin from
the rest, and count how often it picks the move they actually played. For the founder's Chess.com account
(2,128 moves): **twin 54.9%**, plain Maia-2 49.9%, random moves 4.6%. Details: [`docs/twin-quality.md`](docs/twin-quality.md).

## How it's built

| Folder | What it is |
| --- | --- |
| `api/` | Python backend (FastAPI + python-chess + Maia-2). Downloads games from Lichess / Chess.com, builds the report and the twin. |
| `api/app/twin/` | The twin: opening book, Maia-2, move picker, levels, move-match measurement, after-game review (`review.py`, `explain.py`). |
| `web/` | Website (Next.js + Tailwind + react-chessboard + chess.js). Shows the report and the play page. |
| `docs/` | Plans and the twin quality report. |

## Run it on your computer

You need **Python 3.12** (exactly: the Maia-2 chess AI doesn't support 3.13+ yet) and Node.js 20+.
On Windows, `py install 3.12` adds it next to any other Python. Open two terminals.

**Terminal 1: backend** (first time only: create the environment and install packages)

```powershell
cd api
py -V:3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

This installs PyTorch (about 240 MB download). The two Maia-2 model files (280 MB each) download
into `api/models/maia2/` the first time a twin plays a move.

For the +100 / +200 safety check, download Stockfish (`stockfish-windows-x86-64-universal.zip`, 81 MB) from
the [official release](https://github.com/official-stockfish/Stockfish/releases) and unzip it into
`api/engines/`, so the program sits in `api/engines/stockfish/`. Or set `STOCKFISH_PATH`. Without it the
levels still play, just without the check.

Then, every time:

```powershell
cd api
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Run the tests with `.venv\Scripts\python -m pytest` (from `api/`).

**Fair play:** the server stamps every game it plays (a signature made with the `GAME_SECRET` setting), and the
after-game review only accepts stamped games, so it can't be used on a game you're playing somewhere else. On your
own computer you can leave `GAME_SECRET` unset (a random one is picked at each start); the live server must set it.

**Terminal 2: website** (first time only: `cd web` then `npm install`)

```powershell
cd web
npm run dev
```

Open http://localhost:3000. A report also has its own link you can share, for example
http://localhost:3000/report/lichess/imoglosing. Play a twin at `/play/{lichess|chesscom}/{username}`,
or press **Play your twin** on a report.

## Tests and checks

From `api/`, with `.venv\Scripts\python`:

- `-m pytest`: unit tests (made-up games; the Maia-2 tests are skipped if the models aren't downloaded).
- `-m app.twin.evaluate chesscom:Gamersweez --levels --doc ../docs/twin-quality.md`: measure move-match %
  (`--levels`: also +100 / +200 with and without the safety check).
- `scripts/level_match.py chesscom Gamersweez`: bot-vs-bot games between levels, to see how much stronger they are.
- `scripts/play_check.py chesscom Gamersweez`: play full games against a twin through the API.
- `scripts/train_check.py chesscom Gamersweez`: train real mistakes in a hidden browser (add `--phone`, `--lang ru`)
- `scripts/review_check.py chesscom Gamersweez`: review a test game (a real game against a twin, moves only)
  through the API; it must find the 48.Rh7 blunder. Start the backend and this script with the same `GAME_SECRET`
  (PowerShell: `$env:GAME_SECRET = "local-check"`), since the review only accepts stamped games.
- `scripts/ui_check.py chesscom Gamersweez --phone --out ../screenshots`: play a full game on the
  website in a hidden Edge browser, then check the after-game review, a "Try again" move and "Play on"
  (backend and website must be running; `--resign-after 15` resigns early, `--black` plays Black).

## Put it online

The live demo runs in two places: the website on **Vercel** (free plan) and the backend on a private
**Hugging Face Docker Space** (free "CPU basic" hardware; creating Docker Spaces needs the PRO plan). Visitors
only talk to Vercel. Vercel's server calls the backend with two keys, so nobody can use the backend directly.

| Where | Setting | What it is |
| --- | --- | --- |
| Space secrets | `API_KEY` | The backend answers only calls carrying it (`X-Api-Key` header); `/health` stays open. |
| Space secrets | `GAME_SECRET` | Signs every game played against a twin (fair play). |
| Vercel variables | `API_URL` | The Space's address, e.g. `https://yourname-doppelganger-api.hf.space`. |
| Vercel variables | `API_KEY` | The same key as the Space's. |
| Vercel variables | `HF_TOKEN` | A Hugging Face token that may only *read* this Space (the Space is private). |
| Vercel variables | `SITE_URL` | Optional: your own domain, for link previews. Without it, Vercel's production address is used. |

Secrets never go into code or git. On the developer's PC they live in `C:\Users\<you>\.doppelganger\live.env`,
outside the project folder (see `api/scripts/live.py`).

- **Backend:** commit, then from `api/` run `.venv\Scripts\python scripts/deploy_space.py`. It sends the committed
  `api/` folder ([`api/README.md`](api/README.md) holds the Space's settings) and the Space rebuilds from
  `api/Dockerfile`: Python 3.12, CPU-only PyTorch, the official Linux Stockfish 19 (checked by its SHA-256) and the
  Maia-2 model files. `--status` and `--logs build` (or `run`) show how it's going.
- **Website:** every push to `main` on GitHub makes Vercel rebuild the site.
- **Checks on the live server:** add `--live` to `scripts/play_check.py` and `scripts/review_check.py`, and run
  `scripts/ui_check.py` with `--site <live link>`.

## Sharing

Every report has a **Download image** button (a 1200×630 card) and a **Copy link** button. Pasting the
link into a chat shows the same card as the preview. When the site is online, set the `SITE_URL`
environment variable (e.g. `https://your-domain.com`) so previews point to the right address.

## Notes

- Game downloads are cached for one hour in `api/cache/`, so reloading a report is fast.
- We send a User-Agent and make one request at a time to respect Lichess and Chess.com rate limits.
- `CLAUDE.md` has the working rules and decisions (the founder's product plan, `PLAN.md`, is private).
