"""Download a player's games from Lichess or Chess.com and turn them into one common shape.

Both sites are free and need no key, but they ask us to be polite:
- send a User-Agent that names the app (Lichess refuses requests without one),
- make one request at a time, and wait and retry when we get HTTP 429 ("too many requests").
"""

from __future__ import annotations

import io
import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import chess.pgn
import httpx

from .lang import t

USER_AGENT = "Doppelganger/0.1 (chess style report; https://github.com/RabbitPlayer/doppelganger)"
CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_SECONDS = 60 * 60  # reuse a download for one hour
MAX_GAMES = 1000  # newest games only, keeps the first look fast

USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{2,30}\Z")  # \Z, not $: $ also lets a line break at the end through


class PlayerNotFound(Exception):
    pass


class SiteError(Exception):
    pass


@dataclass
class Game:
    """One finished game, seen from the player's side ("me")."""

    platform: str
    id: str
    url: str
    played_at: int  # unix seconds
    speed: str  # bullet / blitz / rapid / classical / daily
    rated: bool
    my_color: str  # "white" or "black"
    my_rating: int | None
    opp_rating: int | None
    opp_name: str
    score: float  # 1 win, 0.5 draw, 0 loss
    ended_by: str  # mate / resign / time / abandoned / draw-agreed / repetition / stalemate / ...
    eco: str
    opening: str
    moves: list[str]  # SAN, both sides, in order
    # Engine data, only when the game was analyzed on the site
    accuracy: float | None = None
    acpl: int | None = None
    blunders: int | None = None
    mistakes: int | None = None
    inaccuracies: int | None = None
    # For each of MY moves (in order): "Blunder", "Mistake", "Inaccuracy" or "" (Lichess only)
    my_judgments: list[str] | None = field(default=None)


# ---------------------------------------------------------------- HTTP helpers


def _get(client: httpx.Client, url: str, **kwargs) -> httpx.Response:
    """GET with polite retries on 429 (rate limit) and short network hiccups."""
    for attempt in range(4):
        try:
            resp = client.get(url, **kwargs)
        except httpx.TransportError as exc:
            if attempt == 3:
                host = httpx.URL(url).host
                raise SiteError(t(f"Could not reach {host}", f"Не получилось связаться с {host}.")) from exc
            time.sleep(2)
            continue
        if resp.status_code == 429:
            # Lichess asks clients to wait a full minute after a 429.
            time.sleep(60 if "lichess" in url else 10)
            continue
        return resp
    raise SiteError(t("The site is rate-limiting us. Please try again in a few minutes.",
                      "Сайт просит нас подождать. Попробуй ещё раз через несколько минут."))


def _client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True)


# ---------------------------------------------------------------- Lichess

LICHESS_ENDINGS = {
    "mate": "mate",
    "resign": "resign",
    "outoftime": "time",
    "timeout": "abandoned",  # opponent left the game and the win was claimed
    "draw": "draw-agreed",
    "stalemate": "stalemate",
    "insufficientMaterialClaim": "insufficient-material",
    "cheat": "cheat-detected",
}
LICHESS_SKIP_STATUSES = {"aborted", "noStart", "unknownFinish", "created", "started"}


def fetch_lichess(username: str) -> list[Game]:
    with _client() as client:
        resp = _get(client, f"https://lichess.org/api/user/{username}")
        if resp.status_code == 404:
            raise PlayerNotFound(t(f"No Lichess player called '{username}'.",
                                   f"На Lichess нет игрока «{username}»."))
        if resp.status_code != 200:
            raise SiteError(t(f"Lichess answered with an error ({resp.status_code}).",
                              f"Lichess ответил ошибкой ({resp.status_code})."))
        if resp.json().get("disabled"):
            raise PlayerNotFound(t(f"The Lichess account '{username}' is closed.",
                                   f"Аккаунт «{username}» на Lichess закрыт."))

        resp = _get(
            client,
            f"https://lichess.org/api/games/user/{username}",
            params={
                "max": MAX_GAMES,
                "moves": "true",
                "opening": "true",
                "evals": "true",
                "accuracy": "true",
                "finished": "true",
            },
            headers={"Accept": "application/x-ndjson"},
        )
        if resp.status_code != 200:
            raise SiteError(t(f"Lichess answered with an error ({resp.status_code}).",
                              f"Lichess ответил ошибкой ({resp.status_code})."))

    games = []
    for line in resp.text.splitlines():
        if line.strip():
            game = _parse_lichess(json.loads(line), username)
            if game:
                games.append(game)
    return games


def _parse_lichess(raw: dict, username: str) -> Game | None:
    if raw.get("variant") != "standard" or raw.get("status") in LICHESS_SKIP_STATUSES:
        return None
    players = raw.get("players", {})
    white_id = players.get("white", {}).get("user", {}).get("id", "")
    my_color = "white" if white_id == username.lower() else "black"
    opp_color = "black" if my_color == "white" else "white"
    me, opp = players.get(my_color, {}), players.get(opp_color, {})

    winner = raw.get("winner")
    score = 0.5 if winner is None else (1.0 if winner == my_color else 0.0)

    status = raw.get("status", "")
    ended_by = LICHESS_ENDINGS.get(status, status)
    if winner is None and status in ("outoftime", "timeout"):
        ended_by = "timeout-vs-insufficient"

    speed = raw.get("speed", "")
    speed = {"ultraBullet": "bullet", "correspondence": "daily"}.get(speed, speed)

    moves = raw.get("moves", "").split()
    opening = raw.get("opening", {})

    game = Game(
        platform="lichess",
        id=raw["id"],
        url=f"https://lichess.org/{raw['id']}",
        played_at=int(raw.get("createdAt", 0) / 1000),
        speed=speed,
        rated=bool(raw.get("rated")),
        my_color=my_color,
        my_rating=me.get("rating"),
        opp_rating=opp.get("rating"),
        opp_name=opp.get("user", {}).get("name", "Anonymous") if opp.get("user") else "AI / Anonymous",
        score=score,
        ended_by=ended_by,
        eco=opening.get("eco", ""),
        opening=opening.get("name", "Unknown"),
        moves=moves,
    )

    analysis = me.get("analysis")
    if analysis:
        game.accuracy = analysis.get("accuracy")
        game.acpl = analysis.get("acpl")
        game.blunders = analysis.get("blunder")
        game.mistakes = analysis.get("mistake")
        game.inaccuracies = analysis.get("inaccuracy")
        per_ply = raw.get("analysis") or []
        first_ply = 0 if my_color == "white" else 1
        game.my_judgments = [
            (per_ply[i].get("judgment", {}).get("name", "") if i < len(per_ply) else "")
            for i in range(first_ply, len(moves), 2)
        ]
    return game


# ---------------------------------------------------------------- Chess.com

CHESSCOM_ENDINGS = {
    "checkmated": "mate",
    "resigned": "resign",
    "timeout": "time",
    "abandoned": "abandoned",
    "agreed": "draw-agreed",
    "repetition": "repetition",
    "stalemate": "stalemate",
    "insufficient": "insufficient-material",
    "50move": "50-move-rule",
    "timevsinsufficient": "timeout-vs-insufficient",
}


def fetch_chesscom(username: str) -> list[Game]:
    with _client() as client:
        resp = _get(client, f"https://api.chess.com/pub/player/{username.lower()}/games/archives")
        if resp.status_code in (404, 410):
            raise PlayerNotFound(t(f"No Chess.com player called '{username}'.",
                                   f"На Chess.com нет игрока «{username}»."))
        if resp.status_code != 200:
            raise SiteError(t(f"Chess.com answered with an error ({resp.status_code}).",
                              f"Chess.com ответил ошибкой ({resp.status_code})."))
        archives = resp.json().get("archives", [])

        games: list[Game] = []
        # Newest month first, stop once we have enough games.
        for archive_url in reversed(archives):
            resp = _get(client, archive_url)
            if resp.status_code != 200:
                continue
            month = [g for raw in resp.json().get("games", []) if (g := _parse_chesscom(raw, username))]
            games.extend(sorted(month, key=lambda g: g.played_at, reverse=True))
            if len(games) >= MAX_GAMES:
                break
    return games[:MAX_GAMES]


# A word that is really a chess move, e.g. "Nf6", "exd4", "e6" or the "O" left over from "O-O".
_MOVE_WORD = re.compile(r"^(O|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h](x[a-h])?[1-8])$")

# Chess.com web addresses drop apostrophes and accents; put them back, spelled the way Lichess does.
_WORD_FIXES = {
    "Kings": "King's",
    "Queens": "Queen's",
    "Bishops": "Bishop's",
    "Petrovs": "Petrov's",
    "Froms": "From's",
    "Alekhines": "Alekhine",
    "Owens": "Owen",
    "Birds": "Bird",
    "Reti": "Réti",
    "Grunfeld": "Grünfeld",
    "OKelly": "O'Kelly",
}
_PHRASE_FIXES = [
    ("Van t ", "Van't "),
    ("Caro Kann", "Caro-Kann"),
    ("Nimzowitsch Larsen", "Nimzo-Larsen"),
]
# Same opening, different name on each site: use the Lichess name so reports from both sites match.
_LICHESS_NAMES = [
    ("King's Pawn Opening", "King's Pawn Game"),
    ("Queen's Pawn Opening", "Queen's Pawn Game"),
    ("Indian Game", "Indian Defense"),
    ("Giuoco Piano Game", "Italian Game"),
    ("Ruy Lopez Opening", "Ruy Lopez"),
]


def _opening_from_chesscom(raw: dict, headers: chess.pgn.Headers) -> str:
    """Turn Chess.com's opening web address into a readable name.

    ".../Sicilian-Defense-Old-Sicilian-Variation-2...e6" -> "Sicilian Defense Old Sicilian Variation"
    """
    url = headers.get("ECOUrl") or raw.get("eco") or ""
    slug = url.rstrip("/").rsplit("/", 1)[-1].split("...")[0]  # moves come after "..."
    words = [w for w in slug.split("-") if w and not w[0].isdigit() and not _MOVE_WORD.match(w)]
    while words and words[-1] == "with":  # "Modern Defense with d4" loses its move and keeps a dangling "with"
        words.pop()
    name = " ".join(_WORD_FIXES.get(w, w) for w in words)
    for old, new in _PHRASE_FIXES:
        name = name.replace(old, new)
    for old, new in _LICHESS_NAMES:
        if name == old or name.startswith(old + " "):
            name = new + name[len(old):]
            break
    return name if name and name != "Undefined" else "Unknown"


def _parse_chesscom(raw: dict, username: str) -> Game | None:
    if raw.get("rules") != "chess" or "pgn" not in raw:
        return None
    white = raw.get("white", {})
    my_color = "white" if white.get("username", "").lower() == username.lower() else "black"
    opp_color = "black" if my_color == "white" else "white"
    me, opp = raw.get(my_color, {}), raw.get(opp_color, {})

    my_result, opp_result = me.get("result", ""), opp.get("result", "")
    if my_result == "win":
        score, ended_by = 1.0, CHESSCOM_ENDINGS.get(opp_result, opp_result)
    elif opp_result == "win":
        score, ended_by = 0.0, CHESSCOM_ENDINGS.get(my_result, my_result)
    else:
        score, ended_by = 0.5, CHESSCOM_ENDINGS.get(my_result, my_result)

    pgn = chess.pgn.read_game(io.StringIO(raw["pgn"]))
    if pgn is None:
        return None
    if pgn.headers.get("SetUp") == "1":  # started from a custom position
        return None
    board = pgn.board()
    moves = []
    for move in pgn.mainline_moves():
        moves.append(board.san(move))
        board.push(move)

    game = Game(
        platform="chesscom",
        id=raw.get("uuid", raw.get("url", "")),
        url=raw.get("url", ""),
        played_at=int(raw.get("end_time", 0)),
        speed=raw.get("time_class", ""),
        rated=bool(raw.get("rated")),
        my_color=my_color,
        my_rating=me.get("rating"),
        opp_rating=opp.get("rating"),
        opp_name=opp.get("username", "?"),
        score=score,
        ended_by=ended_by,
        eco=pgn.headers.get("ECO", ""),
        opening=_opening_from_chesscom(raw, pgn.headers),
        moves=moves,
    )
    accuracies = raw.get("accuracies")
    if accuracies and accuracies.get(my_color) is not None:
        game.accuracy = round(float(accuracies[my_color]), 1)
    return game


# ---------------------------------------------------------------- Public entry point


def load_games(platform: str, username: str) -> list[Game]:
    """Return the player's games, newest first, using a one-hour file cache."""
    if platform not in ("lichess", "chesscom"):
        raise ValueError("platform must be 'lichess' or 'chesscom'")
    if not USERNAME_RE.match(username):
        raise PlayerNotFound(t("That doesn't look like a valid username.", "Это не похоже на имя игрока."))

    CACHE_DIR.mkdir(exist_ok=True)
    cache_file = CACHE_DIR / f"{platform}-{username.lower()}.json"
    if cache_file.exists() and time.time() - cache_file.stat().st_mtime < CACHE_SECONDS:
        return [Game(**g) for g in json.loads(cache_file.read_text(encoding="utf-8"))]

    games = fetch_lichess(username) if platform == "lichess" else fetch_chesscom(username)
    games.sort(key=lambda g: g.played_at, reverse=True)
    cache_file.write_text(json.dumps([asdict(g) for g in games]), encoding="utf-8")
    return games
