"""Brilliant moves on the Style Report: your !! moves in your newest games, by the same rules as the review.

Cheap on purpose: a brilliant move must give up material (a rule, no engine) and be a move Maia-2 thinks few players
would find, so Stockfish only looks at the few moves that pass both. Saved for a day, like move-match: only the facts,
because the sentence is written in the language of whoever reads it (with_sentences)."""

from __future__ import annotations

import json
import time

import chess

from ..importers import CACHE_DIR, USERNAME_RE, Game
from .maia import MoveModel
from .move_ratings import BRILLIANT_MAX_PROB, PositionJudge, rate_game, sacrifice
from .review import brilliant_sentence

RECENT_GAMES = 20  # your newest games
MAX_AGE = 24 * 60 * 60  # looked at again after a day
DEFAULT_RATING = 1500  # when a site didn't record a rating


class EngineStopped(RuntimeError):
    """Stockfish stopped while checking the games."""


def find_brilliant(games: list[Game], maia: MoveModel, judge: PositionJudge, recent: int = RECENT_GAMES) -> dict:
    """Your brilliant moves in your newest `recent` games, newest game first."""
    newest = sorted(games, key=lambda g: g.played_at, reverse=True)[:recent]
    found = []
    for game in newest:
        me = chess.WHITE if game.my_color == "white" else chess.BLACK
        mine = game.my_rating or DEFAULT_RATING
        elos = {me: mine, not me: game.opp_rating or mine}
        board, moves, candidates, fens = chess.Board(), [], set(), {}
        for ply, san in enumerate(game.moves):
            try:
                move = board.parse_san(san)
            except ValueError:  # a game the site stored oddly: keep the moves up to here
                break
            if board.turn == me and sacrifice(board, move):
                probs = maia.move_probs(board.fen(), elos[me], elos[not me], game.speed)
                if probs.get(move.uci(), 0.0) < BRILLIANT_MAX_PROB:
                    candidates.add(ply)
                    fens[ply] = (board.fen(), board.san(move))
            moves.append(move.uci())
            board.push(move)
        if not candidates:
            continue
        ratings = rate_game(moves, judge, maia, game.speed, elos, plies=candidates)
        if ratings is None:
            raise EngineStopped("The chess engine stopped while checking your games.")
        for ply in sorted(candidates):
            rating = ratings[ply]
            if rating is None or rating.label != "brilliant":
                continue
            fen, san = fens[ply]
            found.append({
                "game_id": game.id, "url": game.url, "played_at": game.played_at, "speed": game.speed,
                "color": game.my_color, "ply": ply, "move_number": ply // 2 + 1, "fen": fen, "uci": moves[ply],
                "san": san, "sacrificed": rating.sacrificed, "win_before": rating.win_before,
                "win_after": rating.win_after, "maia_prob": rating.maia_prob or 0.0, "elo": elos[me],
            })
    return {"games": len(newest), "count": len(found), "moves": found}


def with_sentences(result: dict) -> dict:
    """The saved facts plus one sentence per move, in the reader's language."""
    moves = [{**m, "explanation": brilliant_sentence(m["sacrificed"], m["maia_prob"], m["elo"])} for m in result["moves"]]
    return {**result, "moves": moves}


def brilliant_file(platform: str, username: str):
    if not USERNAME_RE.match(username):  # the name becomes part of a file name
        raise ValueError("bad username")
    return CACHE_DIR / f"brilliant-{platform}-{username.lower()}.json"


def saved_brilliant(platform: str, username: str, max_age: int = MAX_AGE) -> dict | None:
    path = brilliant_file(platform, username)
    if not path.exists():
        return None
    result = json.loads(path.read_text(encoding="utf-8"))
    if time.time() - result.get("measured_at", 0) > max_age:
        return None
    if any("maia_prob" not in m for m in result["moves"]):  # saved before there was Russian: look again
        return None
    return result


def save_brilliant(platform: str, username: str, result: dict) -> None:
    path = brilliant_file(platform, username)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({**result, "measured_at": time.time()}), encoding="utf-8")
