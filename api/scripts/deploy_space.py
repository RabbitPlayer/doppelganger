"""Sends the api/ folder, as committed in git, to the Hugging Face Space, which then rebuilds the live backend.

Usage (from api/):
    .venv\\Scripts\\python scripts/deploy_space.py            send the latest commit's api/ folder
    .venv\\Scripts\\python scripts/deploy_space.py --status   is the Space building, running or broken?
    .venv\\Scripts\\python scripts/deploy_space.py --logs build   (or run) the Space's latest log lines

Needs SPACE (e.g. yourname/doppelganger-api) and HF_DEPLOY_TOKEN (a token that may write to that Space only)
in live.env (see live.py). git gets the token through its environment, never on the command line or on screen.
Each deploy is one new commit on the Space holding only the api/ files (no project history), made by your
git user. This script never changes the Space's hardware.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import live

ROOT = Path(__file__).resolve().parents[2]


def git(*args: str, env: dict | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, env=env, text=True, capture_output=True)
    if result.returncode != 0:
        raise SystemExit(f"git {args[0]} failed:\n{result.stderr.strip()}")
    return result.stdout.strip()


def hub(path: str, token: str, method: str = "GET", timeout: float = 30):
    request = urllib.request.Request(f"https://huggingface.co/api/spaces/{path}", method=method,
                                     headers={"Authorization": f"Bearer {token}"})
    return urllib.request.urlopen(request, timeout=timeout)


def deploy(space: str, token: str) -> None:
    if git("status", "--porcelain", "--", "api"):
        raise SystemExit("api/ has changes that aren't committed yet. Commit them first, then deploy.")
    owner = space.split("/")[0]
    basic = base64.b64encode(f"{owner}:{token}".encode()).decode()
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "4",
           "GIT_CONFIG_KEY_0": "http.https://huggingface.co/.extraHeader",
           "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}",
           "GIT_CONFIG_KEY_1": "credential.helper", "GIT_CONFIG_VALUE_1": "",  # no login pop-ups
           "GIT_CONFIG_KEY_2": "protocol.version", "GIT_CONFIG_VALUE_2": "1",  # HF's server fails git's v2 fetch
           # Send no "have" list: without a commit in common (e.g. after a history rewrite) git offers its whole
           # history and HF's server hangs up. The Space's history is small, so fetching all of it is fine.
           "GIT_CONFIG_KEY_3": "fetch.negotiationAlgorithm", "GIT_CONFIG_VALUE_3": "noop"}
    url = f"https://huggingface.co/spaces/{space}"
    remote = git("ls-remote", url, "refs/heads/main", env=env).split()
    parents = []
    if remote:  # build on the Space's last commit, so the push is a plain update
        git("fetch", "--quiet", url, "refs/heads/main", env=env)
        parents = ["-p", remote[0]]
    head = git("rev-parse", "--short", "HEAD")
    commit = git("commit-tree", git("rev-parse", "HEAD:api"), *parents, "-m", f"Deploy api/ from GitHub commit {head}")
    git("push", "--quiet", url, f"{commit}:refs/heads/main", env=env)
    print(f"Sent api/ from commit {head}. The Space is rebuilding: {url}")


def status(space: str, token: str) -> dict:
    with hub(f"{space}/runtime", token) as response:
        runtime = json.load(response)
    hardware = (runtime.get("hardware") or {}).get("current")
    print(f"stage: {runtime.get('stage')}, hardware: {hardware}"
          + (f", error: {runtime['errorMessage']}" if runtime.get("errorMessage") else ""))
    return runtime


def logs(space: str, token: str, kind: str, seconds: float = 8, last: int = 60) -> None:
    """The Space's log is a live stream: read it for a few seconds and print the last lines."""
    lines, start = [], time.monotonic()
    try:
        with hub(f"{space}/logs/{kind}", token, timeout=seconds) as response:  # stops once the stream goes quiet
            for raw in response:
                text = raw.decode("utf-8", "replace").strip()
                if text.startswith("data:"):
                    try:
                        lines.append(json.loads(text[5:]).get("data", "").rstrip())
                    except json.JSONDecodeError:
                        lines.append(text[5:].strip())
                if time.monotonic() - start > seconds:
                    break
    except (socket.timeout, TimeoutError):
        pass
    print("\n".join(lines[-last:]) or "(no log lines)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--logs", choices=["build", "run"])
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = live.read()
    space, token = settings.get("SPACE"), settings.get("HF_DEPLOY_TOKEN")
    if not space or not token:
        raise SystemExit(f"Put SPACE and HF_DEPLOY_TOKEN in {live.LIVE_ENV} first.")
    if args.status:
        status(space, token)
    elif args.logs:
        logs(space, token, args.logs)
    else:
        deploy(space, token)


if __name__ == "__main__":
    main()
