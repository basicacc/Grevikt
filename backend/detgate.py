"""Pre-delivery detection gate.

Scans a built artefact before the platform hands it out, so an operator sees a
detection score instead of learning the score from a target.

Static PE heuristics check imports, section entropy, RWX sections, overlay,
signature presence, and a few high-signal strings.

A score of ``REVIEW`` or more is shown in the build result. A score of
``BLOCK`` or more stops ``GET /st/{token}`` from serving the stage until an
operator records an override with a reason. Set ``DETGATE_ENFORCE=0`` to log
verdicts without blocking.
"""

import hashlib
import math
import os
import threading
from pathlib import Path

ROOT = Path(__file__).parent.parent
VERDICT_DIR = ROOT / "data" / "detgate"

REVIEW_SCORE = 40
BLOCK_SCORE = 70
ENFORCE = os.environ.get("DETGATE_ENFORCE", "1") != "0"

# Import name -> weight. Grouped so one capability does not stack the score.
_HIGH_RISK_IMPORTS = {
    "VirtualAlloc": 6, "VirtualAllocEx": 8, "VirtualProtect": 6,
    "VirtualProtectEx": 7, "WriteProcessMemory": 8, "CreateRemoteThread": 9,
    "CreateRemoteThreadEx": 9, "NtCreateThreadEx": 9, "NtUnmapViewOfSection": 8,
    "QueueUserAPC": 7, "SetThreadContext": 8, "GetThreadContext": 5,
    "OpenProcess": 5, "LoadLibraryA": 3, "GetProcAddress": 4,
    "WinExec": 7, "ShellExecuteA": 6, "ShellExecuteW": 6, "CreateProcessA": 4,
    "CreateProcessW": 4, "URLDownloadToFileA": 7, "URLDownloadToFileW": 7,
    "InternetOpenA": 5, "InternetOpenUrlA": 6, "WinHttpOpen": 4,
    "WinHttpSendRequest": 4, "AdjustTokenPrivileges": 6, "OpenProcessToken": 5,
    "CryptEncrypt": 4, "NtQuerySystemInformation": 5, "SetWindowsHookExA": 7,
    "GetAsyncKeyState": 7, "RegisterHotKey": 4, "WNetAddConnection2A": 6,
    "CreateServiceA": 5, "StartServiceA": 5, "IsDebuggerPresent": 2,
}

_SUSPICIOUS_STRINGS = [
    (b"meterpreter", 20), (b"msfvenom", 20), (b"metasploit", 20),
    (b"beacon.dll", 18), (b"reflective", 6), (b"VirtualAlloc", 6),
    (b"WriteProcessMemory", 6), (b"powershell -e", 10), (b"powershell -enc", 10),
    (b"cmd.exe /c", 6), (b"-w hidden", 6), (b"bypass", 3),
    (b"mimikatz", 20), (b"sekurlsa", 20), (b"lsass", 8), (b"sekurlsa::", 20),
    (b"WinHttpOpen", 5), (b"TEMP\\\\", 2), (b"\\\\AppData\\\\", 2),
]


_verdicts: dict[str, dict] = {}
_overrides: dict[str, dict] = {}
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Minimal PE reader (no pefile dependency)
# ---------------------------------------------------------------------------

def _u16(b: bytes, off: int) -> int:
    return int.from_bytes(b[off:off + 2], "little") if off + 2 <= len(b) else 0


def _u32(b: bytes, off: int) -> int:
    return int.from_bytes(b[off:off + 4], "little") if off + 4 <= len(b) else 0


def parse_pe(data: bytes) -> dict | None:
    if len(data) < 0x40 or data[:2] != b"MZ":
        return None
    e_lfanew = _u32(data, 0x3C)
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        return None
    coff = e_lfanew + 4
    n_sections = _u16(data, coff + 2)
    opt_size = _u16(data, coff + 16)
    opt = coff + 20
    magic = _u16(data, opt)
    if magic not in (0x10B, 0x20B):
        return None
    dd_base = opt + (0x60 if magic == 0x10B else 0x70)
    n_dirs = _u32(data, dd_base - 4)

    dirs = {}
    for idx in range(min(n_dirs, 16)):
        rva = _u32(data, dd_base + idx * 8)
        size = _u32(data, dd_base + idx * 8 + 4)
        dirs[idx] = (rva, size)

    sec_base = opt + opt_size
    sections = []
    for i in range(n_sections):
        off = sec_base + i * 40
        if off + 40 > len(data):
            break
        name = data[off:off + 8].rstrip(b"\0").decode("latin-1", "replace")
        vsize = _u32(data, off + 8)
        vaddr = _u32(data, off + 12)
        raw_size = _u32(data, off + 16)
        raw_ptr = _u32(data, off + 20)
        chars = _u32(data, off + 36)
        sections.append({
            "name": name, "vaddr": vaddr, "vsize": vsize,
            "raw_size": raw_size, "raw_ptr": raw_ptr, "chars": chars,
            "rwx": bool(chars & 0x20000000) and bool(chars & 0x80000000) and bool(chars & 0x40000000),
            "exec": bool(chars & 0x20000000),
        })

    return {
        "sections": sections,
        "dirs": dirs,
        "pe32plus": magic == 0x20B,
        "has_signature": dirs.get(4, (0, 0))[1] > 0,
        "has_debug": dirs.get(6, (0, 0))[1] > 0,
        "import_rva": dirs.get(1, (0, 0))[0],
        "import_size": dirs.get(1, (0, 0))[1],
    }


def _rva_to_off(pe: dict, rva: int) -> int:
    for s in pe["sections"]:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["raw_size"]):
            return s["raw_ptr"] + (rva - s["vaddr"])
    return -1


def _read_cstr(data: bytes, off: int, limit: int = 128) -> str:
    if off < 0 or off >= len(data):
        return ""
    end = data.find(b"\0", off, min(len(data), off + limit))
    if end < 0:
        end = min(len(data), off + limit)
    return data[off:end].decode("latin-1", "replace")


def read_imports(data: bytes, pe: dict) -> list[str]:
    out: list[str] = []
    base_off = _rva_to_off(pe, pe["import_rva"])
    if base_off < 0:
        return out
    for i in range(0, 512, 20):
        desc = base_off + i
        if desc + 20 > len(data):
            break
        name_rva = _u32(data, desc + 12)
        thunk_rva = _u32(data, desc)
        if name_rva == 0 and thunk_rva == 0:
            break
        thunk = _rva_to_off(pe, thunk_rva)
        if thunk < 0:
            continue
        width = 8 if pe["pe32plus"] else 4
        for j in range(0, 1024, width):
            ent = int.from_bytes(data[thunk + j:thunk + j + width], "little")
            if ent == 0:
                break
            if ent & (1 << (width * 8 - 1)):
                continue  # ordinal import
            name_off = _rva_to_off(pe, (ent & 0x7FFFFFFF) + 2)
            fn = _read_cstr(data, name_off)
            if fn:
                out.append(fn)
    return out


def _entropy(chunk: bytes) -> float:
    if not chunk:
        return 0.0
    counts = [0] * 256
    for b in chunk:
        counts[b] += 1
    n = len(chunk)
    ent = 0.0
    for c in counts:
        if c:
            p = c / n
            ent -= p * math.log2(p)
    return round(ent, 3)


# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------

def scan_bytes(data: bytes) -> dict:
    findings: list[dict] = []
    score = 0

    def add(points: int, label: str) -> None:
        nonlocal score
        score += points
        findings.append({"points": points, "finding": label})

    pe = parse_pe(data)
    if pe is None:
        add(15, "not a PE image")
    else:
        imports = read_imports(data, pe)
        risky = []
        seen = set()
        for fn in imports:
            w = _HIGH_RISK_IMPORTS.get(fn)
            if w and fn not in seen:
                seen.add(fn)
                risky.append((fn, w))
        risky.sort(key=lambda x: -x[1])
        import_points = min(30, sum(w for _, w in risky[:8]))
        if import_points:
            add(import_points, "risky imports: " + ", ".join(f for f, _ in risky[:8]))

        for s in pe["sections"]:
            raw = data[s["raw_ptr"]:s["raw_ptr"] + s["raw_size"]]
            ent = _entropy(raw)
            if s["raw_size"] >= 4096 and ent > 7.2:
                add(12, f"high entropy section {s['name']} ({ent})")
            if s["rwx"]:
                add(20, f"RWX section {s['name']}")
        if not pe["has_signature"]:
            add(8, "no Authenticode signature")
        if pe["has_debug"]:
            add(5, "debug directory present (build path leak)")
        overlay = len(data) - max((s["raw_ptr"] + s["raw_size"] for s in pe["sections"]), default=0)
        if overlay > 4096:
            add(6, f"overlay of {overlay} bytes")

    lowered = data.lower()
    hits = [(s.decode("latin-1", "replace"), w) for s, w in _SUSPICIOUS_STRINGS if s.lower() in lowered]
    if hits:
        add(min(25, sum(w for _, w in hits)), "strings: " + ", ".join(h for h, _ in hits[:6]))

    score = min(100, score)
    level = "block" if score >= BLOCK_SCORE else ("review" if score >= REVIEW_SCORE else "clean")
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "score": score,
        "level": level,
        "findings": findings,
        "review_at": REVIEW_SCORE,
        "block_at": BLOCK_SCORE,
        "enforce": ENFORCE,
    }


def scan_file(path) -> dict:
    p = Path(path)
    try:
        data = p.read_bytes()
    except Exception as exc:
        return {"error": str(exc), "score": 0, "level": "unknown", "findings": []}
    return scan_bytes(data)


# ---------------------------------------------------------------------------
# Verdict store (keyed by stage token, build id, or "build:<id>")
# ---------------------------------------------------------------------------

def _path_for(key: str, suffix: str) -> Path:
    safe = "".join(c for c in key if c.isalnum() or c in "-_.")[:96]
    return VERDICT_DIR / f"{safe}.{suffix}.json"


def record(key: str, verdict: dict) -> None:
    _verdicts[key] = verdict
    try:
        import json
        VERDICT_DIR.mkdir(parents=True, exist_ok=True)
        _path_for(key, "verdict").write_text(json.dumps(verdict))
    except Exception:
        pass


def verdict(key: str) -> dict | None:
    v = _verdicts.get(key)
    if v is not None:
        return v
    try:
        import json
        p = _path_for(key, "verdict")
        if p.exists():
            v = json.loads(p.read_text())
            _verdicts[key] = v
            return v
    except Exception:
        return None
    return None


def override(key: str, reason: str, who: str = "") -> None:
    if not reason.strip():
        raise ValueError("reason is required")
    _overrides[key] = {"reason": reason.strip(), "by": who}
    try:
        import json
        VERDICT_DIR.mkdir(parents=True, exist_ok=True)
        _path_for(key, "override").write_text(json.dumps(_overrides[key]))
    except Exception:
        pass


def is_overridden(key: str) -> bool:
    if key in _overrides:
        return True
    try:
        import json
        p = _path_for(key, "override")
        if p.exists():
            _overrides[key] = json.loads(p.read_text())
            return True
    except Exception:
        return False
    return False


def is_blocked(key: str) -> bool:
    if not ENFORCE:
        return False
    v = verdict(key)
    if not v or v.get("level") != "block":
        return False
    return not is_overridden(key)


def stage_blocked(token: str) -> bool:
    return is_blocked(token)


def status() -> dict:
    return {
        "enforce": ENFORCE,
        "review_at": REVIEW_SCORE,
        "block_at": BLOCK_SCORE,
        "verdicts": len(_verdicts),
        "overrides": len(_overrides),
    }
