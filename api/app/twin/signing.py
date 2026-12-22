"""Signed games (fair play): the server stamps every game it plays against a twin.

Every twin move comes back with a token: a signature over the game so far (game id, player, time
control, level and moves) that only this server can make (HMAC with GAME_SECRET). The next move and the
after-game review must bring the token back, so the review only works on games played here, not on a
game someone is playing elsewhere.

Inside one game the twin's random choices are fixed by the game id and the moves (rng()), so asking again
gives the same answer: nobody can re-ask until the twin copies their real opponent's move.

Review moments get a position token, so "Try again" only judges positions from your own reviewed games.

"Fix your mistakes" (training.py) works the same way: each mistake found in a finished game gets a token over its facts,
and each attempt at it a token over the moves so far.
"""

from __future__ import annotations

import hashlib
import hmac
import json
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

    def sign_mistake(self, platform: str, username: str, facts: dict) -> str:
        """The token for one mistake from this player's finished games. `facts`: what the training relies on."""
        return self._mac("mistake", platform, username.lower(), json.dumps(facts, sort_keys=True))

    def check_mistake(self, token: str | None, platform: str, username: str, facts: dict) -> bool:
        return _same(token or "", self.sign_mistake(platform, username, facts))

    def _attempt_mac(self, kind: str, attempt_id: str, mistake_token: str, moves: list[str]) -> str:
        return self._mac(kind, attempt_id, mistake_token, " ".join(moves))

    def sign_attempt(self, attempt_id: str, mistake_token: str, moves: list[str]) -> str:
        """The token for one attempt at a mistake after these moves (the whole game, from the start)."""
        return f"{attempt_id}.{self._attempt_mac('attempt', attempt_id, mistake_token, moves)}"

    def check_attempt(self, token: str | None, mistake_token: str, moves: list[str]) -> str | None:
        """The attempt's id, if this token was made here for exactly these moves; otherwise None."""
        attempt_id, _, sig = (token or "").partition(".")
        return attempt_id if _same(sig, self._attempt_mac("attempt", attempt_id, mistake_token, moves)) else None

    def attempt_rng(self, attempt_id: str, mistake_token: str, moves: list[str]) -> random.Random:
        """The bot's random choices: the same every time within one attempt, different in the next one."""
        return random.Random(int(self._attempt_mac("attempt-rng", attempt_id, mistake_token, moves), 16))


def _same(given: str, expected: str) -> bool:
    """Constant-time comparison that also copes with made-up tokens containing any characters."""
    return hmac.compare_digest(given.encode(), expected.encode())
