"""Read secrets from the environment, or from a file the environment points to.

A token on disk next to the app is the weak point. Two things make it better:

* `NAME_FILE=/etc/grevikt/telegram_relay` — the value is read from that file,
  which can live outside the repository with `0600` and a different owner. This
  is the systemd convention, so a deployment can drop the token from `.env`
  without changing code.
* A startup check that complains when `.env` is readable by anybody but its
  owner.

Nothing here hides a secret from a process that already runs as the same user.
For that you need a secret manager; this module does not pretend otherwise.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def get_secret(name: str, default: str = "") -> str:
    """Return NAME from the environment, or the contents of the file in NAME_FILE."""
    file_path = os.environ.get(f"{name}_FILE", "").strip()
    if file_path:
        try:
            return Path(file_path).read_text(encoding="utf-8").strip()
        except OSError as e:
            print(f"[!] {name}_FILE={file_path} could not be read: {e}")
            return default
    return os.environ.get(name, default)


def env_file_path() -> Path:
    return ROOT / ".env"


def env_file_is_loose(path: Path | None = None) -> bool:
    """True when the env file is readable or writable by group or others."""
    p = path or env_file_path()
    try:
        mode = p.stat().st_mode
    except OSError:
        return False
    return bool(mode & (stat.S_IRWXG | stat.S_IRWXO))


def harden_env_file(path: Path | None = None) -> bool:
    """Make the env file owner-only. Returns True when it changed."""
    p = path or env_file_path()
    if not p.exists():
        return False
    try:
        mode = p.stat().st_mode
        if mode & (stat.S_IRWXG | stat.S_IRWXO):
            p.chmod(0o600)
            return True
    except OSError:
        return False
    return False


def report_secret_sources() -> None:
    """Print one line at startup about where secrets come from."""
    env = env_file_path()
    loose = env_file_is_loose(env)
    if harden_env_file(env):
        print(f"[+] Tightened permissions on {env.name} (now 0600)")
    elif loose:
        print(f"[!] {env.name} is readable by group or others — run: chmod 600 {env.name}")
    from_file = [k[:-5] for k in os.environ if k.endswith("_FILE")]
    if from_file:
        print(f"[+] Secrets read from files: {', '.join(sorted(from_file))}")
