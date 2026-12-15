#!/usr/bin/env python3
"""Render and compile one implant per target/transport/module set.

This is the check that catches template/context mismatches (a template that reads
a key the build config does not carry) before a payload ships. It compiles only -
it does not sign, encrypt or upload anything.

Usage:
    venv/bin/python scripts/build_matrix.py            # default matrix
    venv/bin/python scripts/build_matrix.py --full     # every transport x module set
    venv/bin/python scripts/build_matrix.py --keep     # keep the build dirs
"""
import argparse
import copy
import json
import shutil
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MATRIX_DIR = Path("/tmp/grevikt_build_matrix")

MODULE_SETS = {
    "minimal": ["shell"],
    "common": ["shell", "recon", "screenshot", "keylogger", "persistence", "file_exfil"],
    "heavy": [
        "shell", "recon", "screenshot", "keylogger", "persistence", "file_exfil",
        "credentials", "clipboard", "audio", "process_inject", "evasion", "watchdog",
        "antiforensics", "selfdestruct", "sysinfo",
    ],
}

TARGETS = [
    ("windows", "x64", "exe", "exe"),
    ("windows", "x86", "exe", "exe"),
    ("linux", "x64", "elf", "elf"),
    ("linux", "aarch64", "elf", "elf"),
    ("macos", "x64", "macho", "macho"),
    ("macos", "arm64", "macho", "macho"),
]


def base_config() -> dict:
    return {
        "name": "matrix",
        "transport": "tcp",
        "transports": ["tcp"],
        "c2_host": "127.0.0.1",
        "c2_port": 4444,
        "c2_exfil_port": 4445,
        "http_port": 8000,
        "sleep_interval": 2000,
        "jitter_percent": 0,
        "kill_date": 0,
        "target": {"os": "linux", "arch": "x64", "libc": "glibc"},
        "capabilities": [],
        "obfuscation": {
            "cfg_flatten": False, "bogus_cf": False, "substitution": False,
            "string_obf": False, "api_hashing": False, "pe_crypter": False,
            "string_encryption": False, "junk_code": False, "control_flow": False,
        },
        "execution": {
            "entry_point": "main", "persistence": False, "output_format": "exe",
            "static_link": False, "hidden": False, "linux_anti_debug": False,
            "linux_harden": True,
        },
    }


def cases(full: bool) -> list[dict]:
    out = []
    sets = MODULE_SETS if full else {"minimal": MODULE_SETS["minimal"],
                                     "common": MODULE_SETS["common"]}
    transports = ["tcp", "http"] if full else ["tcp"]
    for os_name, arch, fmt, _ in TARGETS:
        for mods_name, mods in sets.items():
            for tr in transports:
                cfg = base_config()
                cfg["name"] = f"mtx_{os_name}_{arch}_{mods_name}_{tr}"
                cfg["target"] = {"os": os_name, "arch": arch, "libc": "glibc"}
                cfg["execution"]["output_format"] = fmt
                cfg["transport"] = tr
                cfg["transports"] = [tr]
                cfg["capabilities"] = [{"name": m} for m in mods]
                out.append(cfg)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--render-only", action="store_true",
                    help="render the sources and skip the compiler (runs in CI without toolchains)")
    args = ap.parse_args()

    if MATRIX_DIR.exists() and not args.keep:
        shutil.rmtree(MATRIX_DIR)
    MATRIX_DIR.mkdir(parents=True, exist_ok=True)

    # Send build dirs to /tmp so the real output folder stays clean.
    import backend.codegen.compiler as comp
    comp.get_output_dir = lambda: MATRIX_DIR

    for os_name, arch, fmt, _ in TARGETS:
        pass  # keeps the tuple shape explicit for readers

    configs = cases(args.full)
    results = []
    started = time.time()

    for cfg in configs:
        label = cfg["name"]
        # fresh config copy for each run: generate_source mutates it
        c = copy.deepcopy(cfg)
        entry = {"name": label, "status": "FAIL", "errors": []}
        t0 = time.time()
        try:
            if cfg["target"]["os"] == "macos":
                from backend.codegen import macos_compiler as mc
                build_dir = mc.generate_macos_source(c)
                binary = None if args.render_only else mc.compile_macos(build_dir, c)
            else:
                build_dir = comp.generate_source(c)
                binary = None if args.render_only else comp.compile_source(build_dir, c)
            if args.render_only:
                sources = list(build_dir.glob("*.c")) + list(build_dir.glob("*.m"))
                if not sources:
                    entry["errors"].append("no source rendered")
                else:
                    entry["status"] = "PASS"
                    entry["artifact"] = f"{len(sources)} source file(s) rendered"
            elif binary is None:
                log = build_dir / "compile_error.log"
                entry["errors"].append(
                    log.read_text()[:1200] if log.exists() else "compile_source returned None")
            else:
                entry["status"] = "PASS"
                entry["artifact"] = f"{binary.name} ({binary.stat().st_size} bytes)"
        except Exception as e:
            entry["errors"].append(f"{type(e).__name__}: {e}")
            if "-v" in sys.argv:
                traceback.print_exc()
        entry["seconds"] = round(time.time() - t0, 1)
        results.append(entry)
        mark = "PASS" if entry["status"] == "PASS" else "FAIL"
        print(f"{mark}  {label:44s} {entry.get('artifact','')}")
        for err in entry["errors"]:
            print("      " + err.replace("\n", "\n      ")[:1500])

    ok = sum(1 for r in results if r["status"] == "PASS")
    print(f"\n{ok}/{len(results)} passed in {time.time() - started:.0f}s")
    (MATRIX_DIR / "matrix_result.json").write_text(json.dumps(results, indent=1))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
