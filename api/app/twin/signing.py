"""Signed games (fair play): the server stamps every game it plays against a twin.

Every twin move comes back with a token: a signature over the game so far (game id, player, time
control, level and moves) that only this server can make (HMAC with GAME_SECRET). The next move and the
after-game review must bring the token back, so the review only works on games played here, not on a
game someone is playing elsewhere.

Inside one game the twin's random choices are fixed by the game id and the moves (rng()), so asking again
gives the same answer: nobody can re-ask until the twin copies their real opponent's move.

Review moments get a position token, so "Try again" only judges positions from your own reviewed games.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import random
import secrets
from dataclasses import dataclass

log = logging.getLogger(__name__)
SIG_HEX = 32  # 128 bits of the HMAC-SHA256 are plenty


@dataclass(frozen=True)
class GameKey:
    """Which game a token belongs to."""

    game_id: str
    platform: str
    username: str
    speed: str
    level: str


class GameSigner:
    def __init__(self, secret: bytes):
        self._key = hashlib.sha256(secret).digest()

    @classmethod
    def from_env(cls) -> GameSigner:
        """GAME_SECRET from the environment. Without it, a random secret: fine on one computer, but games
        in progress can't continue after a restart, so the live server must set GAME_SECRET."""
        secret = os.environ.get("GAME_SECRET")
        if not secret:
            log.warning("GAME_SECRET isn't set: using a random one (games end when the server restarts).")
            return cls(secrets.token_bytes(32))
        return cls(secret.encode())

    def new_game_id(self) -> str:
        return secrets.token_hex(8)

    def _mac(self, *parts: str) -> str:
        return hmac.new(self._key, "|".join(parts).encode(), hashlib.sha256).hexdigest()[:SIG_HEX]

    def _game_mac(self, kind: str, key: GameKey, moves: list[str]) -> str:
        return self._mac(kind, key.game_id, key.platform, key.username.lower(), key.speed, key.level, " ".join(moves))

    def sign(self, key: GameKey, moves: list[str]) -> str:
        """The token for this game after these moves."""
        return f"{key.game_id}.{key.level}.{self._game_mac('game', key, moves)}"

    def check(self, token: str | None, platform: str, username: str, speed: str, moves: list[str]) -> GameKey | None:
        """The game a token belongs to, if it was made here for exactly these moves; otherwise None."""
        parts = (token or "").split(".")
        if len(parts) != 3:
            return None
        game_id, level, sig = parts
        key = GameKey(game_id, platform, username, speed, level)
        return key if _same(sig, self._game_mac("game", key, moves)) else None

    def rng(self, key: GameKey, moves: list[str]) -> random.Random:
        """Random choices that are the same every time for this game and these moves."""
        return random.Random(int(self._game_mac("rng", key, moves), 16))

    def sign_position(self, fen: str) -> str:
        return self._mac("position", fen)

    def check_position(self, token: str | None, fen: str) -> bool:
        return _same(token or "", self.sign_position(fen))


def _same(given: str, expected: str) -> bool:
    """Constant-time comparison that also copes with made-up tokens containing any characters."""
    return hmac.compare_digest(given.encode(), expected.encode())
