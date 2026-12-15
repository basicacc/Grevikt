"""Metasploit Framework process management and msgpack-RPC client.

Two tiers:
  - Admin/global instance  — port 55553, controlled via admin panel (start_msf/stop_msf/rpc)
  - Per-user instances     — ports 55554-55600, lazy start on first use, idle-killed after 20 min
"""

import asyncio
import os
import secrets
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import ssl as _ssl
from urllib.request import Request as _UReq, urlopen as _urlopen

# msfrpcd uses a self-signed TLS cert — skip verification
_ssl_ctx = _ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = _ssl.CERT_NONE

try:
    import msgpack as _msgpack
    _MSGPACK_OK = True
except ImportError:
    _MSGPACK_OK = False

MSF_PATH     = os.environ.get("MSF_PATH", "/opt/metasploit-framework")
MSF_DATA_DIR = os.environ.get("MSF_DATA_DIR", str(Path.home() / ".grevikt" / "msf_user_data"))
MSF_RPC_HOST = "127.0.0.1"
MSF_RPC_PORT = int(os.environ.get("MSF_PORT", "55553"))   # admin/global instance
MSF_RPC_USER = "msf"
MSF_DB_CONFIG = Path(os.environ.get("MSF_DB_CONFIG", str(Path.home() / ".msf4" / "database.yml")))

# ── Per-user instance settings ────────────────────────────────────────────────
_USER_PORT_START  = 55554
_USER_PORT_END    = 55600
_USER_IDLE_SECS   = 20 * 60   # kill after 20 min of no activity

# ── Admin/global instance state ───────────────────────────────────────────────
_msf_proc:    Optional[asyncio.subprocess.Process] = None
_msf_token:   Optional[str] = None
_token_ts:    float = 0.0
_msf_pass:    Optional[str] = None
_update_lock: asyncio.Lock | None = None
_update_available: bool = False
_latest_sha:  str = ""
_latest_date: str = ""

# session_id → MSFTunnelSession
active_tunnels: dict = {}


@dataclass
class MSFTunnelSession:
    grevikt_sid:      str
    msf_job_id:       str = ""
    msf_handler_port: int = 0
    msf_session_id:   str = ""
    status:           str = "starting"  # starting | running | stopped | error
    payload:          str = ""
    started_at:       float = field(default_factory=time.time)
    recv_queue:       asyncio.Queue = field(default_factory=asyncio.Queue)
    relay_task:       Optional[asyncio.Task] = None


# ── Per-user instance dataclass ───────────────────────────────────────────────

@dataclass
class MsfUserInstance:
    user_id:     str
    port:        int
    password:    str
    process:     Optional[asyncio.subprocess.Process]
    token:       Optional[str] = None
    token_ts:    float = 0.0
    last_active: float = field(default_factory=time.time)
    ready:       bool = False
    failed:      bool = False
    error:       str = ""
    workspace:   str = ""


# ── Per-user instance registry ────────────────────────────────────────────────
_user_instances: dict[str, MsfUserInstance] = {}
_used_ports:     set[int] = set()
_start_locks:    dict[str, asyncio.Lock] = {}


# ─────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────────────────────

def _msf_bin() -> str:
    return str(Path(MSF_PATH) / "msfrpcd")


def db_config() -> Optional[Path]:
    """Return database.yml when `msfdb init` has set up a database.

    msfrpcd started with ``-n`` ignores the database, so ``db.vulns`` and
    ``db.creds`` fail with "No database connection defined". Only pass ``-n``
    when no database exists.
    """
    return MSF_DB_CONFIG if MSF_DB_CONFIG.is_file() else None


def user_workspace(user_id: str) -> str:
    """Private Metasploit workspace name for one Grevikt user."""
    return "grevikt_" + user_id.replace("-", "")[:12]


async def ensure_workspace(user_id: str) -> str:
    """Create the user's workspace once, and return its name."""
    ws = user_workspace(user_id)
    inst = _user_instances.get(user_id)
    if inst and inst.workspace == ws:
        return ws
    try:
        await rpc_for(user_id, "db.add_workspace", ws)
        # Make it the default for this instance, so an exploit run from the
        # console or a module job records its findings in this workspace. The
        # instance belongs to one user, so changing the default is safe.
        await rpc_for(user_id, "db.set_workspace", ws)
    except Exception as e:
        print(f"[msf:{user_id[:8]}] workspace create failed: {e}")
        return ws
    inst = _user_instances.get(user_id)
    if inst:
        inst.workspace = ws
    return ws


def _decode_msf(obj):
    """Recursively decode bytes keys/values from msgpack to str."""
    if isinstance(obj, dict):
        return {(k.decode() if isinstance(k, bytes) else k): _decode_msf(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_decode_msf(v) for v in obj]
    if isinstance(obj, bytes):
        try:
            return obj.decode()
        except Exception:
            return obj
    return obj


def _rpc_raw_sync(method: str, args: list, port: int) -> dict:
    if not _MSGPACK_OK:
        raise RuntimeError("msgpack not installed — run: pip install msgpack")
    payload = _msgpack.packb([method] + args)
    url = f"https://{MSF_RPC_HOST}:{port}/api/"
    req = _UReq(url, data=payload,
                headers={"Content-Type": "binary/message-pack"}, method="POST")
    with _urlopen(req, timeout=15, context=_ssl_ctx) as resp:
        # session.list keys its map by integer session id; the default strict
        # map key check rejects that and broke the whole sessions panel.
        raw = _msgpack.unpackb(resp.read(), strict_map_key=False)
        return _decode_msf(raw)


async def _rpc_raw(method: str, port: int, *args) -> dict:
    """Async wrapper — runs the blocking urlopen call in a thread pool."""
    try:
        return await asyncio.to_thread(_rpc_raw_sync, method, list(args), port)
    except Exception as e:
        raise RuntimeError(f"RPC {method} on port {port} failed: {e}") from e


def _port_open(port: int) -> bool:
    try:
        s = socket.create_connection((MSF_RPC_HOST, port), timeout=0.3)
        s.close()
        return True
    except OSError:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Admin / global instance  (port 55553)
# ─────────────────────────────────────────────────────────────────────────────

# Credentials are per instance and never leave this process. There is no shared
# MSF_PASS any more: one leaked .env used to hand an attacker every operator's
# Metasploit RPC. Passwords are 32 random bytes, generated at first boot and kept
# in private/ (root-only, git-ignored) so a panel restart does not orphan a
# running msfrpcd.
_CRED_DIR = Path(__file__).parent.parent / "private" / "msf"


def _cred_path(scope: str) -> Path:
    return _CRED_DIR / f"{scope}.pass"


def _load_or_create_pass(scope: str) -> str:
    """Return the RPC password for scope ('admin' or a user id), creating it once."""
    _CRED_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(_CRED_DIR, 0o700)
    except OSError:
        pass
    path = _cred_path(scope)
    if path.exists():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    generated = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(generated)
    return generated


def set_admin_pass(new_pass: str) -> None:
    """Rotate the admin instance password and drop the cached auth token.

    The running msfrpcd keeps its old password until restarted, so callers should
    restart it; this just persists the new credential.
    """
    global _msf_pass, _msf_token, _token_ts
    _CRED_DIR.mkdir(parents=True, exist_ok=True)
    path = _cred_path("admin")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(new_pass)
    _msf_pass = new_pass
    _msf_token = None
    _token_ts = 0.0


def _get_pass() -> str:
    """Password for the admin/global instance."""
    global _msf_pass
    if _msf_pass:
        return _msf_pass
    _msf_pass = _load_or_create_pass("admin")
    return _msf_pass


_port_reachable_cache: tuple[bool, float] = (False, 0.0)
_PORT_CACHE_TTL = 5.0


def is_running() -> bool:
    """True if admin msfrpcd is reachable on port 55553."""
    global _port_reachable_cache
    if _msf_proc is not None and _msf_proc.returncode is None:
        return True
    result, ts = _port_reachable_cache
    now = time.time()
    if now - ts < _PORT_CACHE_TTL:
        return result
    ok = _port_open(MSF_RPC_PORT)
    _port_reachable_cache = (ok, now)
    return ok


async def _auth_token() -> Optional[str]:
    global _msf_token, _token_ts
    if _msf_token and (time.time() - _token_ts) < 240:
        return _msf_token
    pw = _get_pass()
    try:
        result = await _rpc_raw("auth.login", MSF_RPC_PORT, MSF_RPC_USER, pw)
        tok = result.get("token")
        if tok:
            _msf_token = tok
            _token_ts = time.time()
            return tok
    except Exception as e:
        print(f"[msf] auth failed: {e}")
    return None


async def _verify_auth() -> bool:
    global _msf_token, _token_ts
    _msf_token = None
    tok = await _auth_token()
    return tok is not None


async def rpc(method: str, *args) -> dict:
    tok = await _auth_token()
    if not tok:
        raise RuntimeError("MSF not authenticated")
    return await _rpc_raw(method, MSF_RPC_PORT, tok, *args)


async def start_msf() -> bool:
    global _msf_proc
    pw = _get_pass()

    if is_running():
        if await _verify_auth():
            return True
        print("[msf] port reachable but auth failed — killing stale msfrpcd")
        try:
            proc = await asyncio.create_subprocess_exec(
                "fuser", "-k", f"{MSF_RPC_PORT}/tcp",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
        except Exception:
            pass
        await asyncio.sleep(2)

    bin_path = _msf_bin()
    if not Path(bin_path).exists():
        print(f"[msf] msfrpcd not found at {bin_path}")
        return False
    cmd = [bin_path, "-U", MSF_RPC_USER, "-P", pw,
           "-a", MSF_RPC_HOST, "-p", str(MSF_RPC_PORT)]
    if not db_config():
        cmd.append("-n")
    cmd.append("-f")
    try:
        _msf_proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        print(f"[msf] msfrpcd started (pid={_msf_proc.pid})")
        await asyncio.sleep(5)
        if not is_running():
            return False
        return await _verify_auth()
    except Exception as e:
        print(f"[msf] failed to start msfrpcd: {e}")
        return False


async def stop_msf():
    global _msf_proc, _msf_token
    if _msf_proc and _msf_proc.returncode is None:
        try:
            await rpc("auth.logout", _msf_token)
        except Exception:
            pass
        _msf_proc.terminate()
        try:
            await asyncio.wait_for(_msf_proc.wait(), timeout=5)
        except asyncio.TimeoutError:
            _msf_proc.kill()
        print("[msf] msfrpcd stopped")
    _msf_proc = None
    _msf_token = None


async def restart_msf() -> bool:
    await stop_msf()
    await asyncio.sleep(1)
    return await start_msf()


async def console_create() -> str:
    r = await rpc("console.create")
    return str(r.get("id", ""))


async def console_write(cid: str, data: str) -> None:
    await rpc("console.write", cid, data if data.endswith("\n") else data + "\n")


async def console_read(cid: str) -> dict:
    r = await rpc("console.read", cid)
    return {"data": r.get("data", ""), "prompt": r.get("prompt", ""), "busy": bool(r.get("busy", False))}


async def console_destroy(cid: str) -> None:
    try:
        await rpc("console.destroy", cid)
    except Exception:
        pass


async def console_list() -> list:
    r = await rpc("console.list")
    return r.get("consoles", [])


# ─────────────────────────────────────────────────────────────────────────────
# Per-user instance management
# ─────────────────────────────────────────────────────────────────────────────

def _find_free_port() -> int:
    for port in range(_USER_PORT_START, _USER_PORT_END + 1):
        if port in _used_ports:
            continue
        if not _port_open(port):
            return port
    raise RuntimeError("MSF port pool exhausted — too many concurrent users")


def _inst_alive(inst: MsfUserInstance) -> bool:
    return inst.process is None or inst.process.returncode is None


async def _get_inst_token(inst: MsfUserInstance) -> Optional[str]:
    if inst.token and (time.time() - inst.token_ts) < 240:
        return inst.token
    try:
        result = await _rpc_raw("auth.login", inst.port, MSF_RPC_USER, inst.password)
        tok = result.get("token")
        if tok:
            inst.token = tok
            inst.token_ts = time.time()
            return tok
    except Exception as e:
        print(f"[msf:{inst.user_id[:8]}] auth failed: {e}")
    return None


async def _verify_inst_auth(inst: MsfUserInstance) -> bool:
    inst.token = None
    tok = await _get_inst_token(inst)
    return tok is not None


async def _boot_instance(user_id: str) -> MsfUserInstance:
    """Spawn a fresh msfrpcd for user_id. Caller must hold _start_locks[user_id]."""
    old = _user_instances.pop(user_id, None)
    if old:
        _used_ports.discard(old.port)
        if old.process and old.process.returncode is None:
            try:
                old.process.terminate()
            except Exception:
                pass

    port = _find_free_port()
    password = _load_or_create_pass(f"user_{user_id}")
    _used_ports.add(port)

    inst = MsfUserInstance(user_id=user_id, port=port, password=password, process=None)
    _user_instances[user_id] = inst

    bin_path = _msf_bin()
    if not Path(bin_path).exists():
        _user_instances.pop(user_id, None)
        _used_ports.discard(port)
        raise RuntimeError(f"msfrpcd not found at {bin_path}")

    datadir = Path(MSF_DATA_DIR) / user_id
    datadir.mkdir(parents=True, exist_ok=True)
    db_yml = db_config()
    if db_yml:
        # The per-user datadir hides the global database.yml, so copy it in.
        try:
            (datadir / "database.yml").write_bytes(db_yml.read_bytes())
        except OSError as e:
            print(f"[msf:{user_id[:8]}] could not copy database.yml: {e}")
            db_yml = None
    cmd = [bin_path, "-U", MSF_RPC_USER, "-P", password,
           "-a", MSF_RPC_HOST, "-p", str(port)]
    if not db_yml:
        cmd.append("-n")
    cmd += ["-f", "--datadir", str(datadir)]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        inst.process = proc
        print(f"[msf:{user_id[:8]}] msfrpcd started on port {port} (pid={proc.pid})")
    except Exception as e:
        _user_instances.pop(user_id, None)
        _used_ports.discard(port)
        raise RuntimeError(f"Failed to start msfrpcd: {e}") from e

    # Wait up to 20s for port to come up
    for _ in range(40):
        await asyncio.sleep(0.5)
        if inst.process.returncode is not None:
            _user_instances.pop(user_id, None)
            _used_ports.discard(port)
            raise RuntimeError("msfrpcd exited immediately after start")
        if _port_open(port):
            break
    else:
        inst.process.terminate()
        _user_instances.pop(user_id, None)
        _used_ports.discard(port)
        raise RuntimeError("msfrpcd did not come up within 20s")

    ok = await _verify_inst_auth(inst)
    if not ok:
        inst.process.terminate()
        _user_instances.pop(user_id, None)
        _used_ports.discard(port)
        raise RuntimeError("msfrpcd auth failed after start")

    inst.ready = True
    inst.last_active = time.time()
    print(f"[msf:{user_id[:8]}] instance ready on port {port}")
    return inst


async def get_or_start(user_id: str) -> MsfUserInstance:
    """Return a ready MsfUserInstance for user_id, starting one if needed."""
    inst = _user_instances.get(user_id)
    if inst and inst.ready and _inst_alive(inst):
        inst.last_active = time.time()
        return inst

    if user_id not in _start_locks:
        _start_locks[user_id] = asyncio.Lock()

    async with _start_locks[user_id]:
        inst = _user_instances.get(user_id)
        if inst and inst.ready and _inst_alive(inst):
            inst.last_active = time.time()
            return inst
        return await _boot_instance(user_id)


async def rpc_for(user_id: str, method: str, *args) -> dict:
    """Authenticated RPC call routed to user_id's private msfrpcd instance."""
    inst = await get_or_start(user_id)
    inst.last_active = time.time()
    tok = await _get_inst_token(inst)
    if not tok:
        raise RuntimeError("MSF not authenticated")
    return await _rpc_raw(method, inst.port, tok, *args)


async def console_create_for(user_id: str) -> str:
    r = await rpc_for(user_id, "console.create")
    return str(r.get("id", ""))


async def console_write_for(user_id: str, cid: str, data: str) -> None:
    await rpc_for(user_id, "console.write", cid, data if data.endswith("\n") else data + "\n")


async def console_read_for(user_id: str, cid: str) -> dict:
    r = await rpc_for(user_id, "console.read", cid)
    return {"data": r.get("data", ""), "prompt": r.get("prompt", ""), "busy": bool(r.get("busy", False))}


async def console_destroy_for(user_id: str, cid: str) -> None:
    try:
        await rpc_for(user_id, "console.destroy", cid)
    except Exception:
        pass


def get_user_msf_status(user_id: str) -> dict:
    inst = _user_instances.get(user_id)
    if not inst:
        return {"status": "stopped", "ready": False}
    if inst.failed or not _inst_alive(inst):
        return {"status": "crashed", "ready": False, "error": inst.error or "MSF instance failed to start"}
    if not inst.ready:
        return {"status": "starting", "ready": False}
    return {"status": "ready", "ready": True, "idle_for": int(time.time() - inst.last_active)}


async def ensure_user_instance(user_id: str) -> dict:
    """Non-blocking trigger: start instance if not running, return current status."""
    inst = _user_instances.get(user_id)
    if inst and inst.ready and _inst_alive(inst):
        return get_user_msf_status(user_id)
    # Clear any previous failed marker so the poll sees 'starting' while booting
    if inst and inst.failed:
        _user_instances.pop(user_id, None)
    # Start in background so the caller can return immediately and poll
    asyncio.create_task(_start_user_bg(user_id))
    return {"status": "starting", "ready": False}


async def _start_user_bg(user_id: str):
    """Background task: boots instance and updates registry."""
    try:
        if user_id not in _start_locks:
            _start_locks[user_id] = asyncio.Lock()
        async with _start_locks[user_id]:
            inst = _user_instances.get(user_id)
            if inst and inst.ready and _inst_alive(inst):
                return
            await _boot_instance(user_id)
    except Exception as e:
        print(f"[msf:{user_id[:8]}] background start failed: {e}")
        # _boot_instance cleans up the instance on failure; re-insert a crashed
        # marker so the poll returns 'crashed' instead of 'stopped' forever.
        inst = _user_instances.get(user_id)
        if inst is None:
            inst = MsfUserInstance(user_id=user_id, port=0, password="", process=None)
            _user_instances[user_id] = inst
        inst.failed = True
        inst.error = str(e)


async def kill_user_instance(user_id: str):
    inst = _user_instances.pop(user_id, None)
    if not inst:
        return
    _used_ports.discard(inst.port)
    if inst.process and inst.process.returncode is None:
        try:
            inst.process.terminate()
            await asyncio.wait_for(inst.process.wait(), timeout=5)
        except Exception:
            try:
                inst.process.kill()
            except Exception:
                pass
    print(f"[msf:{user_id[:8]}] instance killed")


async def kill_all_user_instances():
    for uid in list(_user_instances.keys()):
        await kill_user_instance(uid)


def list_user_instances() -> list:
    out = []
    for uid, inst in _user_instances.items():
        out.append({
            "user_id":    uid,
            "port":       inst.port,
            "ready":      inst.ready,
            "alive":      _inst_alive(inst),
            "idle_for":   int(time.time() - inst.last_active),
            "error":      inst.error,
        })
    return out


async def _user_instance_reaper():
    """Background task: kill user instances idle > _USER_IDLE_SECS."""
    from . import database as _db
    while True:
        await asyncio.sleep(300)   # check every 5 min
        now = time.time()
        candidates = [
            uid for uid, inst in list(_user_instances.items())
            if inst.ready and now - inst.last_active > _USER_IDLE_SECS
        ]
        for uid in candidates:
            try:
                perms = await _db.get_user_permissions(uid)
                if perms.get("msf_enabled"):
                    continue  # never idle-kill paid users
            except Exception:
                pass
            print(f"[msf:{uid[:8]}] idle timeout — reaping instance")
            try:
                await kill_user_instance(uid)
            except Exception:
                pass


# ─────────────────────────────────────────────────────────────────────────────
# Admin info / update
# ─────────────────────────────────────────────────────────────────────────────

async def get_version_info() -> dict:
    info = {
        "running":          is_running(),
        "path":             MSF_PATH,
        "local_sha":        "",
        "local_sha_short":  "",
        "latest_sha":       _latest_sha,
        "latest_date":      _latest_date,
        "update_available": _update_available,
        "module_count":     0,
        "ruby_version":     "",
        "msf_version":      "",
        "commits_behind":   0,
        "rpc_port":         MSF_RPC_PORT,
        "user_instances":   len(_user_instances),
    }
    msf_path = Path(MSF_PATH)
    if msf_path.exists():
        try:
            r = subprocess.run(
                ["git", "-C", MSF_PATH, "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=5)
            sha = r.stdout.strip()
            info["local_sha"] = sha
            info["local_sha_short"] = sha[:7]
        except Exception:
            pass
    if is_running():
        try:
            v = await rpc("core.version")
            info["msf_version"] = v.get("version", "")
            info["ruby_version"] = v.get("ruby", "")
        except Exception:
            pass
        try:
            stats = await rpc("core.module_stats")
            total = sum(stats.get(k, 0) for k in
                        ("exploits", "auxiliary", "post", "payloads", "encoders", "nops"))
            info["module_count"] = total
        except Exception:
            pass
    return info


async def check_for_updates() -> bool:
    global _update_available, _latest_sha, _latest_date
    msf_path = Path(MSF_PATH)
    if not msf_path.exists():
        return False
    try:
        local_sha = subprocess.run(
            ["git", "-C", MSF_PATH, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return False
    try:
        req = _UReq(
            "https://api.github.com/repos/rapid7/metasploit-framework/commits/master",
            headers={"Accept": "application/vnd.github.v3+json",
                     "User-Agent": "Grevikt-C2"},
            method="GET",
        )
        with _urlopen(req, timeout=10) as resp:
            import json as _json
            data = _json.loads(resp.read())
        _latest_sha = data.get("sha", "")
        _latest_date = data.get("commit", {}).get("committer", {}).get("date", "")
    except Exception:
        return False
    _update_available = bool(_latest_sha and _latest_sha != local_sha)
    return _update_available


async def do_update(emit_line=None):
    global _update_lock
    if _update_lock is None:
        _update_lock = asyncio.Lock()
    if _update_lock.locked():
        raise RuntimeError("Update already in progress")

    async def _emit(step, status, line=""):
        if emit_line:
            await emit_line(step, status, line)

    async with _update_lock:
        for sid, tun in list(active_tunnels.items()):
            tun.status = "stopped"
            if tun.relay_task:
                tun.relay_task.cancel()

        await _emit("stop_msf", "running")
        await stop_msf()
        await _emit("stop_msf", "done")

        await _emit("git_fetch", "running")
        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "-C", MSF_PATH, "fetch", "origin", "master",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            async for line in proc.stdout:
                await _emit("git_fetch", "running", line.decode(errors="replace").rstrip())
            await proc.wait()
        except Exception as e:
            await _emit("git_fetch", "error", str(e))
            raise

        await _emit("git_merge", "running")
        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "-C", MSF_PATH, "merge", "--ff-only", "origin/master",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            merge_out = []
            async for line in proc.stdout:
                l = line.decode(errors="replace").rstrip()
                merge_out.append(l)
                await _emit("git_merge", "running", l)
            rc = await proc.wait()
            if rc != 0:
                await _emit("git_merge", "error", "merge failed (non-fast-forward?)")
                raise RuntimeError("git merge --ff-only failed")
        except RuntimeError:
            raise
        except Exception as e:
            await _emit("git_merge", "error", str(e))
            raise

        commits = sum(1 for l in merge_out if l.startswith("   "))
        await _emit("git_merge", "done", f"merged ({commits} commits)")

        await _emit("bundle_install", "running")
        try:
            proc = await asyncio.create_subprocess_exec(
                "bundle", "install", "--without", "development", "test",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                cwd=MSF_PATH)
            async for line in proc.stdout:
                await _emit("bundle_install", "running", line.decode(errors="replace").rstrip())
            rc = await proc.wait()
            if rc != 0:
                await _emit("bundle_install", "error", "bundle install failed")
                raise RuntimeError("bundle install failed")
        except RuntimeError:
            raise
        except Exception as e:
            await _emit("bundle_install", "error", str(e))
            raise
        await _emit("bundle_install", "done")

        await _emit("restart", "running")
        ok = await start_msf()
        new_sha = ""
        try:
            new_sha = subprocess.run(
                ["git", "-C", MSF_PATH, "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            pass
        await _emit("restart", "done" if ok else "error", new_sha[:7] if new_sha else "")

        global _update_available
        _update_available = False
        return new_sha


async def _periodic_update_check():
    await asyncio.sleep(60)
    while True:
        try:
            if Path(MSF_PATH).exists():
                available = await check_for_updates()
                if available:
                    try:
                        from .state import broadcast_live
                        await broadcast_live({
                            "type": "msf_update_available",
                            "latest_sha": _latest_sha,
                            "latest_date": _latest_date,
                        })
                    except Exception:
                        pass
        except Exception as e:
            print(f"[msf] update check error: {e}")
        await asyncio.sleep(6 * 3600)
