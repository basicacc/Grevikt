"""Block a commit that would add a secret.

Runs in the pre-commit hook. Reads the staged content of each file (not the
working copy), so only what is about to be committed is checked.

    python scripts/scan_secrets.py            # scan staged files
    python scripts/scan_secrets.py --all      # scan the whole tree
    python scripts/scan_secrets.py file1 ...  # scan the given files

Exit code 1 means a secret was found and the commit must stop.
A line can be allowed with the comment `allowlist-secret` on it, but only do
that for a fake value in a test.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (name, pattern, only_these_suffixes)
RULES = [
    ("private key block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"), None),
    ("Telegram bot token", re.compile(r"\bbot\d{6,}:[A-Za-z0-9_-]{30,}"), None),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), None),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), None),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"), None),
    ("Stripe live key", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b"), None),
    ("JWT signing secret", re.compile(r"(?i)\b(jwt_secret|jwt-signing-key)\s*[=:]\s*[\"']?[A-Za-z0-9_\-+/=]{24,}"), None),
    ("password in a literal", re.compile(r"(?i)\b(password|passwd|pwd)\s*[=:]\s*[\"'][^\"'\s]{6,}[\"']"), None),
    ("bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{24,}"), None),
    ("hex secret 64", re.compile(r"\b[0-9a-f]{64}\b"), {".py", ".sh", ".env", ".json", ".yml", ".yaml", ".txt", ".md"}),
    (".env file", re.compile(r"."), {".env"}),
]

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "frontend_dist",
             "toolchains", "staged", "logs", "data", "keys", "private"}
SKIP_FILES = {".env.example", "package-lock.json"}
SKIP_SUFFIX = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip", ".gz", ".bin",
               ".exe", ".dll", ".so", ".apk", ".pdf", ".woff", ".woff2", ".ttf"}

ALLOW_MARK = "allowlist-secret"


def staged_files() -> list[str]:
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    return [f for f in out.splitlines() if f.strip()]


def staged_content(path: str) -> str:
    r = subprocess.run(["git", "show", f":{path}"], cwd=ROOT,
                       capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else ""


def all_files() -> list[str]:
    r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    return [f for f in r.stdout.splitlines() if f.strip()]


def skipped(path: str) -> bool:
    p = Path(path)
    if p.name in SKIP_FILES:
        return True
    if p.suffix in SKIP_SUFFIX:
        return True
    return any(part in SKIP_DIRS for part in p.parts)


def scan(path: str, content: str) -> list[str]:
    hits = []
    suffix = Path(path).suffix
    name = Path(path).name
    for lineno, line in enumerate(content.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        for label, pattern, suffixes in RULES:
            if suffixes := suffixes:
                if suffix not in suffixes:
                    continue
            if label == ".env file" and not name.startswith(".env"):
                continue
            if pattern.search(line):
                snippet = line.strip()[:100]
                hits.append(f"{path}:{lineno}: {label} -> {snippet}")
                break
    return hits


def main(argv: list[str]) -> int:
    mode_all = "--all" in argv
    explicit = [a for a in argv[1:] if not a.startswith("--")]
    files = explicit or (all_files() if mode_all else staged_files())
    hits: list[str] = []
    for f in files:
        if skipped(f):
            continue
        target = ROOT / f
        if not target.is_file():
            continue
        content = target.read_text(errors="replace") if (mode_all or explicit) else staged_content(f)
        hits.extend(scan(f, content))

    if hits:
        print("Secrets found — commit stopped:\n")
        for h in hits[:40]:
            print("  " + h)
        if len(hits) > 40:
            print(f"  … and {len(hits) - 40} more")
        print("\nRemove the value, or add 'allowlist-secret' on a line that is a fake test value.")
        return 1
    print(f"No secrets found in {len(files)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
