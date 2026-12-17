"""Settings for working with the LIVE server from this PC (the check scripts' --live option, deploy_space.py).

They sit in a file outside the project folder, so git can never pick them up:
    C:\\Users\\<you>\\.doppelganger\\live.env   (or the file named by the LIVE_ENV environment variable)
One NAME=value per line; lines starting with # are notes. The scripts never print the values.
"""

from __future__ import annotations

import os
from pathlib import Path

LIVE_ENV = Path(os.environ.get("LIVE_ENV") or Path.home() / ".doppelganger" / "live.env")


def read(path: Path = LIVE_ENV) -> dict[str, str]:
    if not path.exists():
        raise SystemExit(f"No live settings file at {path} (see 'Put it online' in the README).")
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():  # -sig: Notepad may add a BOM
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            values[name.strip()] = value.strip()
    return values


def use() -> str:
    """Load the live settings into this script's environment and return the live backend's address."""
    values = read()
    for name in ("API_URL", "API_KEY", "HF_TOKEN", "GAME_SECRET"):
        if values.get(name):
            os.environ[name] = values[name]
    if not os.environ.get("API_URL"):
        raise SystemExit(f"API_URL is missing in {LIVE_ENV}.")
    return os.environ["API_URL"].rstrip("/")


def headers() -> dict[str, str]:
    """The keys for the live backend's locks (none on your PC): the backend's API_KEY, and HF_TOKEN to get
    through to a private Hugging Face Space."""
    result = {}
    if os.environ.get("API_KEY"):
        result["X-Api-Key"] = os.environ["API_KEY"]
    if os.environ.get("HF_TOKEN"):
        result["Authorization"] = f"Bearer {os.environ['HF_TOKEN']}"
    return result
