"""The reader's language. Every sentence the server writes is said twice, side by side: t("English", "Русский").

The website adds ?lang=ru to its calls; main.py's middleware sets the language for that one request. English is the
default, also in background threads (which must save facts, not sentences: see brilliant.py).

Russian style (the founder is a native speaker and checks it): «ты», short sentences, and no past-tense verbs about the
player, because those would have to guess whether the reader is a man or a woman.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

LANGUAGES = ("en", "ru")
_language: ContextVar[str] = ContextVar("language", default="en")


@contextmanager
def language(code: str | None):
    """Everything said inside this block is in this language (unknown codes: English)."""
    token = _language.set(code if code in LANGUAGES else "en")
    try:
        yield
    finally:
        _language.reset(token)


def russian() -> bool:
    return _language.get() == "ru"


def t(english: str, russian_text: str) -> str:
    return russian_text if russian() else english


def count(n: int, one: str, few: str, many: str) -> str:
    """Russian counting: 1 ход, 2 хода, 5 ходов, 11 ходов, 21 ход."""
    if n % 10 == 1 and n % 100 != 11:
        word = one
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = few
    else:
        word = many
    return f"{n} {word}"


class Piece:
    """A chess piece's Russian forms: nominative (ладья), accusative (ладью), "both your rooks" and "it"."""

    def __init__(self, nom: str, acc: str, both: str, feminine: bool = False):
        self.nom, self.acc, self.both = nom, acc, both
        self.your = "твоя" if feminine else "твой"  # твоя ладья
        self.your_acc = "твою" if feminine else "твоего"  # твою ладью
        self.it = "её" if feminine else "его"


PIECES = {
    "pawn": Piece("пешка", "пешку", "обе твои пешки", feminine=True),
    "knight": Piece("конь", "коня", "обоих твоих коней"),
    "bishop": Piece("слон", "слона", "обоих твоих слонов"),
    "rook": Piece("ладья", "ладью", "обе твои ладьи", feminine=True),
    "queen": Piece("ферзь", "ферзя", "обоих твоих ферзей"),
    "king": Piece("король", "короля", "короля"),
}
