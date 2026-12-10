# Doppelganger

**Beat the better version of yourself.** A chess app that learns how you play from your own games,
then lets you play stronger copies of yourself.

Right now it does step one: enter a Lichess or Chess.com username and get a free **Style Report**:
your openings with scores, results by colour and time control, how your games end, how you do
against stronger and weaker players, your habits, engine stats (for games analyzed on the site),
and the three things to train first.

## How it's built

| Folder | What it is |
| --- | --- |
| `api/` | Python backend (FastAPI + python-chess). Downloads games from Lichess / Chess.com and counts the stats. |
| `web/` | Website (Next.js + Tailwind). Asks the backend for a report and shows it. |

## Run it on your computer

You need **Python 3.12** (exactly: the Maia-2 chess AI doesn't support 3.13+ yet) and Node.js 20+.
On Windows, `py install 3.12` adds it next to any other Python. Open two terminals.

**Terminal 1: backend** (first time only: create the environment and install packages)

```powershell
cd api
py -V:3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Then, every time:

```powershell
cd api
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Run the tests with `.venv\Scripts\python -m pytest` (from `api/`).

**Terminal 2: website** (first time only: `cd web` then `npm install`)

```powershell
cd web
npm run dev
```

Open http://localhost:3000. A report also has its own link you can share, for example
http://localhost:3000/report/lichess/imoglosing.

## Sharing

Every report has a **Download image** button (a 1200×630 card) and a **Copy link** button. Pasting the
link into a chat shows the same card as the preview. When the site is online, set the `SITE_URL`
environment variable (e.g. `https://your-domain.com`) so previews point to the right address.

## Notes

- Game downloads are cached for one hour in `api/cache/`, so reloading a report is fast.
- We send a User-Agent and make one request at a time to respect Lichess and Chess.com rate limits.
- See `PLAN.md` for the full product plan and `CLAUDE.md` for working rules.
