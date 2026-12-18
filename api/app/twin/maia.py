"""Maia-2: an AI trained on millions of human games. Given a position and a rating, it predicts
which move a human of that rating would play, as probabilities (e.g. "Nf3 41%, e3 22%, ...").

Licence: MIT (code and model files). Models are downloaded once into api/models/maia2
(about 280 MB each) and loaded into memory on first use.

PyTorch and maia2 are imported only when a model is first needed, so the rest of the app
(and the unit tests, which use a fake Maia) work without them.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Protocol

from ..lang import t

MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "maia2"

# Maia-2 has two models. Faster games use the blitz one, slower games the rapid one.
SPEED_TO_MODEL = {"bullet": "blitz", "blitz": "blitz", "rapid": "rapid", "classical": "rapid", "daily": "rapid"}

# Maia-2 groups ratings in 100-point steps from 1100 to 1999, plus "under 1100" and "2000 and up".
MAIA_LOW, MAIA_HIGH = 1100, 2000


def model_type(speed: str) -> str:
    return SPEED_TO_MODEL.get(speed, "rapid")


def maia_bucket(elo: int) -> int:
    """The rating group Maia-2 uses: 1000 means "under 1100", 2000 means "2000 and up"."""
    if elo < MAIA_LOW:
        return 1000
    if elo >= MAIA_HIGH:
        return MAIA_HIGH
    return elo // 100 * 100


def bucket_label(elo: int) -> str:
    bucket = maia_bucket(elo)
    if bucket == 1000:
        return t("under 1100", "ниже 1100")
    if bucket == MAIA_HIGH:
        return t("2000+", "от 2000")
    return f"{bucket}–{bucket + 99}"


class MoveModel(Protocol):
    """Anything that predicts human moves. The real one is Maia2; tests use a fake."""

    def move_probs(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> dict[str, float]: ...

    def move_probs_many(self, items: list[tuple[str, int, int]], speed: str) -> list[dict[str, float]]: ...

    def win_chance(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> float: ...


class Maia2:
    """The real Maia-2. One instance is shared by the whole server."""

    def __init__(self, model_dir: Path = MODEL_DIR, batch_size: int = 256):
        self.model_dir = model_dir
        self.batch_size = batch_size
        self._models: dict[str, object] = {}
        self._prepared = None
        self._lock = threading.Lock()

    def _model(self, kind: str):
        # Called with self._lock held.
        if kind not in self._models:
            from maia2 import inference, model

            loaded = model.from_pretrained(type=kind, device="cpu", save_root=str(self.model_dir))
            loaded.eval()
            self._models[kind] = loaded
            if self._prepared is None:
                self._prepared = inference.prepare()
        return self._models[kind]

    def load(self, speed: str) -> None:
        """Load the model for this time control now (takes a few seconds the first time)."""
        with self._lock:
            self._model(model_type(speed))

    def move_probs(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> dict[str, float]:
        """Probability of each legal move (UCI, e.g. "g1f3"), most likely first."""
        from maia2 import inference

        with self._lock:
            loaded = self._model(model_type(speed))
            probs, _win_prob = inference.inference_each(loaded, self._prepared, fen, elo_self, elo_oppo)
        return probs

    def win_chance(self, fen: str, elo_self: int, elo_oppo: int, speed: str) -> float:
        """Maia-2's own estimate (0-1) of how often the side to move wins from here, between players of these ratings."""
        from maia2 import inference

        with self._lock:
            loaded = self._model(model_type(speed))
            _probs, white_wins = inference.inference_each(loaded, self._prepared, fen, elo_self, elo_oppo)
        return white_wins if fen.split(" ")[1] == "w" else 1 - white_wins

    def move_probs_many(self, items: list[tuple[str, int, int]], speed: str) -> list[dict[str, float]]:
        """Same as move_probs for many positions at once (much faster). items: (fen, elo_self, elo_oppo)."""
        import torch
        from maia2.inference import _masked_softmax, preprocessing
        from maia2.utils import mirror_move

        results: list[dict[str, float]] = []
        for start in range(0, len(items), self.batch_size):
            chunk = items[start : start + self.batch_size]
            # Lock one batch at a time, so live games still get their moves during a long quality check.
            with self._lock:
                loaded = self._model(model_type(speed))
                all_moves_dict, elo_dict, all_moves_reversed = self._prepared
                boards, selves, oppos, legals = [], [], [], []
                for fen, elo_self, elo_oppo in chunk:
                    board_input, cat_self, cat_oppo, legal = preprocessing(
                        fen, elo_self, elo_oppo, elo_dict, all_moves_dict
                    )
                    boards.append(board_input)
                    selves.append(cat_self)
                    oppos.append(cat_oppo)
                    legals.append(legal)
                legal_batch = torch.stack(legals)
                with torch.no_grad():
                    logits, _, _ = loaded(torch.stack(boards), torch.tensor(selves), torch.tensor(oppos))
                probs = _masked_softmax(logits, legal_batch)
                for row, (fen, _, _) in enumerate(chunk):
                    black = fen.split(" ")[1] == "b"  # Maia-2 sees Black's positions flipped
                    indices = legal_batch[row].nonzero(as_tuple=True)[0].tolist()
                    moves = {}
                    for index in indices:
                        move = all_moves_reversed[index]
                        moves[mirror_move(move) if black else move] = round(probs[row, index].item(), 4)
                    results.append(dict(sorted(moves.items(), key=lambda kv: kv[1], reverse=True)))
        return results


_shared: Maia2 | None = None


def shared_maia() -> Maia2:
    """The one Maia2 the server uses (created on first call)."""
    global _shared
    if _shared is None:
        _shared = Maia2()
    return _shared


def models_downloaded(model_dir: Path = MODEL_DIR) -> bool:
    return all((model_dir / f"{kind}_model.pt").exists() for kind in ("blitz", "rapid"))
