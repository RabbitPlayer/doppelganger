"""Turn a list of games into the Style Report (see "Style Report prototype" in PLAN.md).

Everything here is plain counting. No engine runs here; engine numbers only appear
when the site already analyzed the game.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime, timezone

from .importers import Game
from .lang import count, russian, t
from .openings_ru import russian_opening

MIN_OPENING_GAMES = 8  # an opening needs this many games before we call it a weakness
FEW = 10  # below this many games, a number is shown as "too few to trust"
SPEED_ORDER = ["bullet", "blitz", "rapid", "classical", "daily"]
PHASES = [("Moves 1–10", 1, 10), ("Moves 11–30", 11, 30), ("Moves 31+", 31, 10_000)]
MONTHS_RU = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
             "декабря"]
FAMILY_WORDS = {"Defense", "Defence", "Opening", "Game", "Gambit", "Attack", "System"}


# ---------------------------------------------------------------- small helpers


def _pct(part: float, whole: float) -> float | None:
    return round(100 * part / whole) if whole else None


def bucket(label: str, games: list[Game]) -> dict:
    """Wins / draws / losses and score % for a group of games."""
    wins = sum(1 for g in games if g.score == 1)
    draws = sum(1 for g in games if g.score == 0.5)
    losses = len(games) - wins - draws
    return {
        "label": label,
        "games": len(games),
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "score_pct": _pct(wins + 0.5 * draws, len(games)),
        "few": len(games) < FEW,
    }


def my_moves(game: Game) -> list[str]:
    start = 0 if game.my_color == "white" else 1
    return game.moves[start::2]


def full_moves(game: Game) -> int:
    return math.ceil(len(game.moves) / 2)


def opening_family(name: str) -> str:
    """'Sicilian Defense: Alapin Variation' -> 'Sicilian Defense'.

    Chess.com names have no colon and sometimes put the variation first
    ('Closed Sicilian Defense'), so a few big families are matched by keyword.
    """
    name = name.split(":")[0].strip()
    for word in ("Queens", "Kings"):  # Chess.com drops the apostrophe
        name = name.replace(word + " ", word[:-1] + "'s ")
    flat = name.replace("-", " ")
    for keyword, family in (
        ("Sicilian", "Sicilian Defense"),
        ("French", "French Defense"),
        ("Caro Kann", "Caro-Kann Defense"),
        ("King's Indian Defense", "King's Indian Defense"),
        ("Ruy Lopez", "Ruy Lopez"),
    ):
        if keyword in flat:
            return family
    words = name.split()
    for i, word in enumerate(words[:5]):
        if word in FAMILY_WORDS:
            return " ".join(words[: i + 1])
    return " ".join(words[:3]) or "Unknown"


def opening_name(family: str) -> str:
    """An opening family's name in the reader's language."""
    return russian_opening(family) if russian() else family


def _first_move(game: Game, ply: int) -> str:
    return game.moves[ply] if len(game.moves) > ply else ""


# ---------------------------------------------------------------- report sections


def results_section(games: list[Game]) -> dict:
    by_color = [bucket(c.title(), [g for g in games if g.my_color == c]) for c in ("white", "black")]
    speeds = sorted({g.speed for g in games}, key=lambda s: SPEED_ORDER.index(s) if s in SPEED_ORDER else 99)
    by_speed = [bucket(s.title(), [g for g in games if g.speed == s]) for s in speeds]
    return {"overall": bucket("All games", games), "by_color": by_color, "by_speed": by_speed}


def grouped(items: list[Game], key, top: int | None = None, min_games: int = 1) -> list[dict]:
    """Score rows grouped by `key`, most games first. `top` keeps only the first few rows."""
    groups: dict[str, list[Game]] = defaultdict(list)
    for g in items:
        k = key(g)
        if k:
            groups[k].append(g)
    rows = [bucket(k, v) for k, v in groups.items() if len(v) >= min_games]
    rows.sort(key=lambda r: r["games"], reverse=True)
    return rows[:top]


def opening_families(games: list[Game], color: str, min_games: int = 1) -> list[dict]:
    """Every opening family the player had with one colour, most played first."""
    mine = [g for g in games if g.my_color == color]
    return grouped(mine, lambda g: opening_family(g.opening), min_games=min_games)


def _named(rows: list[dict]) -> list[dict]:
    return [{**row, "label": opening_name(row["label"])} for row in rows]


def openings_section(games: list[Game]) -> dict:
    white = [g for g in games if g.my_color == "white"]
    black = [g for g in games if g.my_color == "black"]

    # Rows from a single game are hidden everywhere: one game says nothing about a player's openings.
    return {
        "white_first_move": grouped(white, lambda g: "1." + _first_move(g, 0) if g.moves else "", 4, min_games=2),
        "black_vs_e4": grouped(
            [g for g in black if _first_move(g, 0) == "e4"], lambda g: "1..." + _first_move(g, 1), 4, min_games=2
        ),
        "black_vs_d4": grouped(
            [g for g in black if _first_move(g, 0) == "d4"], lambda g: "1..." + _first_move(g, 1), 4, min_games=2
        ),
        "as_white": _named(opening_families(games, "white", min_games=2)[:6]),
        "as_black": _named(opening_families(games, "black", min_games=2)[:6]),
    }


def endings_section(games: list[Game]) -> dict:
    def counts(items: list[Game]) -> list[dict]:
        c = Counter(g.ended_by for g in items)
        return [{"label": k, "games": v, "pct": _pct(v, len(items))} for k, v in c.most_common()]

    wins = [g for g in games if g.score == 1]
    losses = [g for g in games if g.score == 0]
    draws = [g for g in games if g.score == 0.5]
    lost_on_time = sum(1 for g in losses if g.ended_by == "time")
    return {
        "wins": counts(wins),
        "losses": counts(losses),
        "draws": counts(draws),
        "losses_on_time_pct": _pct(lost_on_time, len(losses)),
        "losses_on_time": lost_on_time,
        "total_losses": len(losses),
    }


def opponents_section(games: list[Game]) -> list[dict]:
    rated = [g for g in games if g.my_rating and g.opp_rating]
    gap = lambda g: g.opp_rating - g.my_rating  # noqa: E731
    return [
        bucket("50+ points higher", [g for g in rated if gap(g) >= 50]),
        bucket("Within 50 points", [g for g in rated if -50 < gap(g) < 50]),
        bucket("50+ points lower", [g for g in rated if gap(g) <= -50]),
    ]


def length_section(games: list[Game]) -> list[dict]:
    return [
        bucket("Up to 30 moves", [g for g in games if full_moves(g) <= 30]),
        bucket("31–60 moves", [g for g in games if 30 < full_moves(g) <= 60]),
        bucket("Over 60 moves", [g for g in games if full_moves(g) > 60]),
    ]


def style_section(games: list[Game]) -> dict:
    castled, kingside, castle_moves = 0, 0, []
    early_queen = 0
    total_moves = captures = checks = 0
    for g in games:
        mine = my_moves(g)
        total_moves += len(mine)
        captures += sum(1 for m in mine if "x" in m)
        checks += sum(1 for m in mine if "+" in m or "#" in m)
        early_queen += sum(1 for m in mine[:10] if m.startswith("Q"))
        for i, m in enumerate(mine):
            if m.startswith("O-O"):
                castled += 1
                castle_moves.append(i + 1)
                if not m.startswith("O-O-O"):
                    kingside += 1
                break

    n = len(games)
    castled_pct = _pct(castled, n) or 0
    capture_pct = _pct(captures, total_moves) or 0
    check_pct = _pct(checks, total_moves) or 0
    queen_per_game = round(early_queen / n, 1) if n else 0

    if check_pct >= 10 or capture_pct >= 28:
        label = t("Sharp, tactical player", "Острый тактический игрок")
        why = t("You check and capture often and like open fights.",
                "Ты часто даёшь шахи и берёшь фигуры, любишь открытую борьбу.")
    elif castled_pct >= 70 and queen_per_game <= 0.6:
        label = t("Classical, positional player", "Классический позиционный игрок")
        why = t("You castle early, keep your queen home and build up before you strike.",
                "Ты рано делаешь рокировку, держишь ферзя дома и готовишь удар заранее.")
    elif castled_pct < 50:
        label = t("Adventurous player", "Смелый игрок")
        why = t("You often leave your king in the centre and play for activity.",
                "Ты часто оставляешь короля в центре и играешь на активность фигур.")
    else:
        label = t("Balanced, practical player", "Гибкий практичный игрок")
        why = t("A mix of solid development and tactical play.", "Надёжное развитие и тактика вместе.")

    return {
        "label": label,
        "why": why,
        "castled_pct": castled_pct,
        "avg_castle_move": round(sum(castle_moves) / len(castle_moves)) if castle_moves else None,
        "kingside_pct": _pct(kingside, castled),
        "early_queen_moves_per_game": queen_per_game,
        "capture_pct": capture_pct,
        "check_pct": check_pct,
    }


def engine_section(games: list[Game]) -> dict | None:
    analyzed = [g for g in games if g.accuracy is not None or g.acpl is not None]
    if not analyzed:
        return None

    def avg(values: list) -> float | None:
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 1) if values else None

    phases = []
    judged = [g for g in analyzed if g.my_judgments]
    for label, lo, hi in PHASES:
        moves = blunders = 0
        for g in judged:
            for move_no, j in enumerate(g.my_judgments, start=1):
                if lo <= move_no <= hi:
                    moves += 1
                    blunders += j == "Blunder"
        rate = round(100 * blunders / moves, 1) if moves else None
        phases.append({"label": label, "moves": moves, "blunders": blunders, "blunder_rate_pct": rate})

    return {
        "games": len(analyzed),
        "accuracy": avg([g.accuracy for g in analyzed]),
        "acpl": avg([g.acpl for g in analyzed]),
        "blunders_per_game": avg([g.blunders for g in analyzed]),
        "mistakes_per_game": avg([g.mistakes for g in analyzed]),
        "inaccuracies_per_game": avg([g.inaccuracies for g in analyzed]),
        "phases": phases if judged else [],
    }


def _games_ru(n: int) -> str:
    return count(n, "партия", "партии", "партий")


def train_first(report: dict, games: list[Game]) -> list[dict]:
    """Pick the 3 biggest, clearest leaks. Each idea gets a rough 'severity' so we can rank them."""
    ideas = []
    overall = report["results"]["overall"]["score_pct"] or 0

    end = report["endings"]
    if end["total_losses"] >= 5 and (end["losses_on_time_pct"] or 0) >= 25:
        p = end["losses_on_time_pct"]
        ideas.append({
            "title": t("Clock management", "Расход времени на часах"),
            "why": t(
                f"{p}% of your losses ({end['losses_on_time']} of {end['total_losses']}) happen on time, not on the board.",
                f"{p}% поражений ({end['losses_on_time']} из {end['total_losses']}) случаются по времени, а не на доске.",
            ),
            "tip": t(
                "Play a few games with increment, and set a rule: spend no more than 10% of your clock on any one move.",
                "Сыграй несколько партий с добавлением времени и возьми за правило: не больше 10% времени на один ход.",
            ),
            "severity": p,
        })

    stronger, _, weaker = report["opponents"]
    if stronger["games"] >= FEW and (stronger["score_pct"] or 0) < 35:
        ideas.append({
            "title": t("Holding your own against stronger players", "Игра с сильными соперниками"),
            "why": t(
                f"You score {stronger['score_pct']}% against opponents rated 50+ points above you ({stronger['games']} games).",
                f"Твой результат {stronger['score_pct']}% против соперников, чей рейтинг выше на 50 и больше "
                f"({_games_ru(stronger['games'])}).",
            ),
            "tip": t(
                "Your twin at +100 and +200 is built exactly for this: practise against a stronger copy of yourself.",
                "Двойник +100 и +200 создан именно для этого: тренируйся против более сильной копии себя.",
            ),
            "severity": (40 - stronger["score_pct"]) * 1.5,
        })
    if weaker["games"] >= FEW and (weaker["score_pct"] or 0) < 70:
        ideas.append({
            "title": t("Converting against lower-rated players", "Победы над более слабыми"),
            "why": t(
                f"You score only {weaker['score_pct']}% against opponents rated 50+ points below you ({weaker['games']} games).",
                f"Твой результат всего {weaker['score_pct']}% против соперников, чей рейтинг ниже на 50 и больше "
                f"({_games_ru(weaker['games'])}).",
            ),
            "tip": t(
                "Against weaker players, keep it simple: trade into won endgames instead of looking for brilliancies.",
                "Против слабых играй просто: переходи в выигранный эндшпиль, а не ищи красивые комбинации.",
            ),
            "severity": (75 - weaker["score_pct"]) * 1.2,
        })

    long_games = report["length"][2]
    if long_games["games"] >= FEW and (long_games["score_pct"] or 0) <= overall - 10:
        ideas.append({
            "title": t("Long games and endgames", "Долгие партии и эндшпиль"),
            "why": t(
                f"You score {long_games['score_pct']}% in games over 60 moves, versus {overall}% overall.",
                f"Твой результат {long_games['score_pct']}% в партиях длиннее 60 ходов, а в целом {overall}%.",
            ),
            "tip": t(
                "Study basic rook endgames and practise finishing with little time on the clock.",
                "Изучи простые ладейные окончания и тренируйся доигрывать, когда времени мало.",
            ),
            "severity": overall - long_games["score_pct"],
        })

    engine = report["engine"]
    if engine and engine["phases"]:
        worst = max((p for p in engine["phases"] if p["moves"] >= 50), key=lambda p: p["blunder_rate_pct"] or 0, default=None)
        if worst and (worst["blunder_rate_pct"] or 0) >= 3:
            on_moves = worst["label"].replace("Moves", "на ходах")  # на ходах 11–30
            ideas.append({
                "title": t(f"Blunder check in {worst['label'].lower()}", f"Зевки {on_moves}"),
                "why": t(
                    f"{worst['blunder_rate_pct']}% of your moves in {worst['label'].lower()} are blunders (in {engine['games']} analyzed games).",
                    f"{worst['blunder_rate_pct']}% твоих ходов {on_moves} это зевки (проанализировано: "
                    f"{_games_ru(engine['games'])}).",
                ),
                "tip": t(
                    "Before each move, ask: what does my opponent's last move threaten? Which of my pieces are unprotected?",
                    "Перед каждым ходом спрашивай себя: чем угрожает последний ход соперника? Какие мои фигуры без защиты?",
                ),
                "severity": worst["blunder_rate_pct"] * 4,
            })

    # Look at every opening, not only the 6 shown on the page; 8 games is the least we trust.
    # At most one opening per colour: the one where you score worst compared with your overall score.
    for color in ("white", "black"):
        weak = [
            row
            for row in opening_families(games, color, min_games=MIN_OPENING_GAMES)
            if (row["score_pct"] or 0) <= overall - 15
        ]
        if weak:
            row = min(weak, key=lambda r: r["score_pct"] or 0)
            ideas.append({
                "title": t(
                    f"Your {row['label']} as {color.title()}",
                    f"{opening_name(row['label'])} {'белыми' if color == 'white' else 'чёрными'}",
                ),
                "why": t(
                    f"You score {row['score_pct']}% in {row['games']} games with it, versus {overall}% overall.",
                    f"Твой результат в этом дебюте {row['score_pct']}% ({_games_ru(row['games'])}), а в целом {overall}%.",
                ),
                "tip": t(
                    "Review your last 5 games in this opening and find the move where things went wrong.",
                    "Разбери последние 5 партий в этом дебюте и найди ход, после которого всё пошло не так.",
                ),
                "severity": overall - row["score_pct"],
            })

    ideas.sort(key=lambda i: i["severity"], reverse=True)
    for i in ideas:
        i.pop("severity")
    return ideas[:3]


# ---------------------------------------------------------------- "your style in 3 sentences"

# First moves and replies in words: (English, Russian). A reply's name depends on the move it answers:
# 1...c5 is the Sicilian only against 1.e4.
WHITE_FIRST_MOVES = {
    "1.e4": ("1.e4 (the king's pawn)", "1.e4 (королевская пешка)"),
    "1.d4": ("1.d4 (the queen's pawn)", "1.d4 (ферзевая пешка)"),
    "1.c4": ("1.c4 (the English)", "1.c4 (английское начало)"),
    "1.Nf3": ("1.Nf3 (the Réti)", "1.Nf3 (дебют Рети)"),
}
REPLIES_TO_E4 = {
    "1...c5": ("the Sicilian (1...c5)", "сицилианской защитой (1...c5)"),
    "1...e6": ("the French (1...e6)", "французской защитой (1...e6)"),
    "1...c6": ("the Caro-Kann (1...c6)", "защитой Каро-Канн (1...c6)"),
    "1...d6": ("the Pirc (1...d6)", "защитой Пирца (1...d6)"),
    "1...d5": ("the Scandinavian (1...d5)", "скандинавской защитой (1...d5)"),
    "1...Nf6": ("the Alekhine (1...Nf6)", "защитой Алехина (1...Nf6)"),
}
REPLIES_TO_D4 = {
    "1...Nf6": ("1...Nf6 (an Indian defence)", "ходом 1...Nf6 (индийская защита)"),
    "1...f5": ("the Dutch (1...f5)", "голландской защитой (1...f5)"),
}
SPEEDS_RU = {"Bullet": "пуля", "Blitz": "блиц", "Rapid": "рапид", "Classical": "классика", "Daily": "игра по переписке"}


def _main_choice(rows: list[dict], names: dict[str, tuple[str, str]], russian_other: str = "ходом {}") -> str | None:
    if not rows or rows[0]["games"] < 3:
        return None
    label = rows[0]["label"]
    return t(*names.get(label, (label, russian_other.format(label))))


def style_summary(report: dict) -> list[str]:
    style, openings, results, endings = report["style"], report["openings"], report["results"], report["endings"]

    # 1. Who you are and what you play.
    parts = []
    white = _main_choice(openings["white_first_move"], WHITE_FIRST_MOVES, "{}")
    vs_e4 = _main_choice(openings["black_vs_e4"], REPLIES_TO_E4)
    vs_d4 = _main_choice(openings["black_vs_d4"], REPLIES_TO_D4)
    if white:
        parts.append(t(f"open with {white} as White", f"белыми любишь начинать с {white}"))
    if vs_e4 and vs_d4:
        parts.append(t(f"answer 1.e4 with {vs_e4} and 1.d4 with {vs_d4} as Black",
                       f"чёрными отвечаешь на 1.e4 {vs_e4}, а на 1.d4 {vs_d4}"))
    elif vs_e4:
        parts.append(t(f"answer 1.e4 with {vs_e4} as Black", f"чёрными отвечаешь на 1.e4 {vs_e4}"))
    elif vs_d4:
        parts.append(t(f"answer 1.d4 with {vs_d4} as Black", f"чёрными отвечаешь на 1.d4 {vs_d4}"))
    label = style["label"][0].lower() + style["label"][1:]
    first = t(f"You're a {label}", f"Ты {label}")
    first += t(f" who likes to {' and '.join(parts)}.", f": {', '.join(parts)}.") if parts else "."

    # 2. Habits.
    if style["castled_pct"] >= 60:
        habit = t(f"You castle in {style['castled_pct']}% of games", f"Ты делаешь рокировку в {style['castled_pct']}% партий")
        if style["avg_castle_move"]:
            habit += t(f", usually around move {style['avg_castle_move']}", f", обычно около {style['avg_castle_move']}-го хода")
    else:
        habit = t(f"You often leave your king in the middle: you castle in only {style['castled_pct']}% of games",
                  f"Ты часто оставляешь короля в центре: рокировка только в {style['castled_pct']}% партий")
    q = style["early_queen_moves_per_game"]
    habit += (
        t(", and you keep your queen at home early on.", ", и не спешишь выводить ферзя.") if q <= 0.6
        else t(", and you like to bring your queen out early.", ", и любишь рано выводить ферзя.")
    )

    # 3. Where you shine and where points slip away.
    speeds = [b for b in results["by_speed"] if b["games"] >= FEW]
    best = max(speeds, key=lambda b: b["score_pct"] or 0, default=None)
    third = ""
    if best and len(speeds) > 1:
        third = t(f"You're at your best in {best['label'].lower()} games ({best['score_pct']}% score)",
                  f"Лучше всего у тебя идёт {SPEEDS_RU.get(best['label'], best['label'])} (результат {best['score_pct']}%)")
    leak = None
    if endings["total_losses"] >= 5 and (endings["losses_on_time_pct"] or 0) >= 30:
        leak = t(f"{endings['losses_on_time_pct']}% of your losses come from running out of time",
                 f"{endings['losses_on_time_pct']}% поражений случаются из-за нехватки времени")
    else:
        stronger = report["opponents"][0]
        if stronger["games"] >= FEW and (stronger["score_pct"] or 0) < 40:
            leak = t(f"stronger players beat you most of the time ({stronger['score_pct']}% score)",
                     f"более сильные соперники обычно выигрывают (твой результат {stronger['score_pct']}%)")
    if third and leak:
        third += t(f", but {leak}.", f", но {leak}.")
    elif third:
        third += "."
    elif leak:
        third = leak[0].upper() + leak[1:] + "."
    else:
        overall = results["overall"]
        third = t(f"Overall you score {overall['score_pct']}% across {overall['games']} games.",
                  f"В целом твой результат {overall['score_pct']}% ({_games_ru(overall['games'])}).")

    return [first, habit, third]


# ---------------------------------------------------------------- whole report


def current_ratings(games: list[Game]) -> dict[str, int]:
    """The player's rating now in each time control: the one from their newest rated game."""
    ratings: dict[str, int] = {}
    for g in sorted(games, key=lambda g: g.played_at, reverse=True):
        if g.rated and g.my_rating and g.speed not in ratings:
            ratings[g.speed] = g.my_rating
    return ratings


def build_report(platform: str, username: str, games: list[Game]) -> dict:
    if not games:
        return {"player": {"username": username, "platform": platform}, "empty": True}

    ratings = current_ratings(games)

    display_name = username
    profile_url = (
        f"https://lichess.org/@/{username}" if platform == "lichess" else f"https://www.chess.com/member/{username}"
    )
    def when(seconds: int) -> str:  # "Dec 9, 2026" / "9 декабря 2026"
        d = datetime.fromtimestamp(seconds, tz=timezone.utc)
        return t(f"{d:%b} {d.day}, {d.year}", f"{d.day} {MONTHS_RU[d.month - 1]} {d.year}")

    report = {
        "player": {"username": display_name, "platform": platform, "profile_url": profile_url},
        "sample": {"games": len(games), "from": when(games[-1].played_at), "to": when(games[0].played_at)},
        "ratings": [
            {"speed": s.title(), "rating": ratings[s]}
            for s in sorted(ratings, key=lambda s: SPEED_ORDER.index(s) if s in SPEED_ORDER else 99)
        ],
        "results": results_section(games),
        "openings": openings_section(games),
        "endings": endings_section(games),
        "opponents": opponents_section(games),
        "length": length_section(games),
        "style": style_section(games),
        "engine": engine_section(games),
    }
    report["train_first"] = train_first(report, games)
    report["summary"] = style_summary(report)
    return report
