"""Write docs/03-routes/reference.md straight from the running app.

The hand-written route pages drift: they named endpoints that the app dropped or
renamed. This file cannot drift because it is read from the same FastAPI object
that serves the traffic. Run it with:

    venv/bin/python scripts/gen_route_docs.py          # write the file
    venv/bin/python scripts/gen_route_docs.py --check  # fail if it is stale

CI runs the --check form.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TARGET = ROOT / "docs" / "03-routes" / "reference.md"

HEADER = """---
tags: [grevikt, routes, reference]
---

# Route reference

Generated from the app by `scripts/gen_route_docs.py`. Do not edit by hand;
run the script instead. Every row is a route the app actually serves.

"""

GROUPS = [
    ("Auth", "/api/auth"),
    ("Admin", "/api/admin"),
    ("Sessions", "/api/sessions"),
    ("Build and toolchain", "/api/build"),
    ("Module catalogue", "/api/modules"),
    ("Exploit (Metasploit)", "/api/exploit"),
    ("Exfil", "/api/exfil"),
    ("Gates", "/api/gate"),
    ("Relay", "/api/relay"),
    ("Supply chain", "/api/supply"),
    ("BadUSB", "/api/badusb"),
    ("Chat", "/api/chat"),
    ("Campaigns", "/api/campaigns"),
    ("Events and live feed", "/api/events"),
    ("Detections", "/api/detections"),
    ("Audit", "/api/audit"),
    ("Email", "/api/email"),
    ("Phishing", "/api/phish"),
    ("Loot", "/api/loot"),
    ("Playbooks", "/api/playbooks"),
    ("Spokes", "/api/spokes"),
    ("Settings", "/api/settings"),
    ("Downloads", "/api/download"),
    ("Other", ""),
]

METHOD_ORDER = ["get", "post", "put", "patch", "delete", "head", "options"]


def build() -> str:
    from backend.app import app

    spec = app.openapi()
    paths = spec.get("paths", {})

    by_group: dict[str, list[tuple[str, str, str, str]]] = {name: [] for name, _ in GROUPS}
    for path, ops in paths.items():
        for method, op in ops.items():
            if method not in METHOD_ORDER:
                continue
            prefix = next((name for name, pre in reversed(GROUPS) if pre and path.startswith(pre)), "Other")
            summary = (op.get("summary") or op.get("operationId") or "").strip()
            by_group[prefix].append((path, method.upper(), summary, op.get("operationId", "")))

    out = [HEADER]
    total = sum(len(v) for v in by_group.values())
    out.append(f"{total} routes.\n\n")
    for name, _ in GROUPS:
        rows = by_group[name]
        if not rows:
            continue
        rows.sort(key=lambda r: (r[0], METHOD_ORDER.index(r[1].lower())))
        out.append(f"## {name}\n\n| Method | Path | Endpoint |\n|---|---|---|\n")
        for path, method, summary, opid in rows:
            label = summary or opid or ""
            out.append(f"| `{method}` | `{path}` | {label} |\n")
        out.append("\n")
    return "".join(out)


def main() -> int:
    text = build()
    check = "--check" in sys.argv
    current = TARGET.read_text() if TARGET.exists() else ""
    if check:
        if current != text:
            print("docs/03-routes/reference.md is stale — run scripts/gen_route_docs.py")
            return 1
        print("route reference is current")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text)
    print(f"wrote {TARGET.relative_to(ROOT)} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
