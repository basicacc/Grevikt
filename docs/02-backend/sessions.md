---
tags: [grevikt, backend]
---

# sessions.py — Session Dataclasses

`backend/sessions.py` defines the two session types that live in `state.shell_sessions`.

---

## ShellSession

Represents a connected **shell-only** implant (raw TCP shell, no exfil).

```python
class ShellSession:
    id: str                    # session ID (UUID)
    addr: str                  # remote IP
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    connected_at: int          # unix timestamp
    last_seen: int
    done: asyncio.Event        # set when TCP side closes
    via: str = "shell"
    ws_active: bool = False    # True while a WS terminal is connected
    reader_lock: asyncio.Lock
    user_id: str | None
    os_type: str               # "windows", "linux", "macos", "android"
    taken_over_by: str | None  # user_id of operator who did takeover
    original_user_id: str | None
    privilege: str = "unknown" # "admin", "user", "root", etc.
    cmd_history: list[str]
    campaign_id: str | None
```

The `reader_lock` ensures only one coroutine reads from the TCP stream at a time (important when multiple WS clients might try to read).

When `ws_active = True`, the `done` event is only set when the TCP side closes — not when the WS disconnects. This lets operators reconnect to the same shell session.

---

## ExfilSession

Represents a connected **exfil+command** implant. Most implants use this.

```python
class ExfilSession:
    id: str                    # session_folder: "{ip}_{hostname}_{user}"
    addr: str                  # remote IP
    writer: asyncio.StreamWriter  # exfil TCP writer (send commands)
    connected_at: int
    last_seen: int
    via: str = "exfil"         # or "http", "ws", "dns", "smb", etc.
    user_id: str | None
    os_type: str
    taken_over_by: str | None
    original_user_id: str | None
    xor: XorStream | None      # transport encryption for exfil channel
    shell_reader: asyncio.StreamReader | None   # separate shell TCP (if opened)
    shell_writer: asyncio.StreamWriter | None
    shell_done: asyncio.Event | None
    shell_xor: XorStream | None
    fingerprint: bytes | None  # 4-byte AES key fingerprint
    parent_session_id: str | None  # for P2P: parent session this came from
    msf_tunnel: object | None  # MsfTunnel if MSF tunnel is active
    desktop_reader: asyncio.StreamReader | None  # remote desktop stream
    desktop_writer: asyncio.StreamWriter | None
    desktop_done: asyncio.Event | None
    privilege: str = "unknown"
    cmd_history: list[str]
    tcp_handler_alive: bool = False  # True while exfil TCP handler coroutine runs
    shell_output_queue: asyncio.Queue | None  # for multiplexed shell over exfil
    campaign_id: str | None
```

### Session ID Format

For exfil sessions: `{ip}_{hostname}_{user}` e.g. `192.168.1.5_WIN11_john`

Special characters in hostname/user are replaced with `_` during IDENT parsing.

### How Commands Are Sent

Commands are written directly to `writer` as `<<<CMD:command_name:arg>>>\n`. The exfil TCP handler on the implant polls for these and executes them.

For multiplexed shell (HTTP transport), shell input goes through `shell_output_queue`.

### Via Values

| `via` | Meaning |
|---|---|
| `"exfil"` | Raw TCP connection through exfil handler |
| `"http"` | HTTP polling transport |
| `"ws"` | WebSocket transport |
| `"dns"` | DNS tunnel |
| `"smb"` | SMB named pipe transport |
| `"icmp"` | ICMP covert channel |
| `"deaddrop"` | Dead-drop/staged download transport |

---

## Session Lifecycle

![sessions](../assets/diagrams/sessions.svg)
