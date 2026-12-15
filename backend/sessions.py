import asyncio
import time

from .transport import XorStream


class ShellSession:
    def __init__(self, session_id: str, addr: str,
                 reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                 user_id: str = None, os_type: str = ""):
        self.id           = session_id
        self.addr         = addr
        self.reader       = reader
        self.writer       = writer
        self.connected_at = int(time.time())
        self.last_seen    = int(time.time())
        self.done         = asyncio.Event()
        self.via          = "shell"
        self.ws_active    = False
        self.reader_lock  = asyncio.Lock()
        self.user_id      = user_id
        self.os_type      = os_type
        self.taken_over_by: str | None = None
        self.original_user_id: str | None = None
        self.privilege: str = "unknown"
        self.cmd_history: list[str] = []
        self.campaign_id: str | None = None


class ExfilSession:
    def __init__(self, session_id: str, addr: str, writer, user_id: str = None,
                 os_type: str = ""):
        self.id           = session_id
        self.addr         = addr
        self.writer       = writer
        self.connected_at = int(time.time())
        self.last_seen    = int(time.time())
        self.via          = "exfil"
        self.user_id      = user_id
        self.os_type      = os_type
        self.taken_over_by: str | None = None
        self.original_user_id: str | None = None
        self.xor: XorStream | None = None
        self.shell_reader: asyncio.StreamReader | None = None
        self.shell_writer: asyncio.StreamWriter | None = None
        self.shell_done:   asyncio.Event | None        = None
        self.shell_xor: XorStream | None = None
        self.fingerprint: bytes | None = None
        self.parent_session_id: str | None = None
        self.msf_tunnel   = None
        self.desktop_reader: asyncio.StreamReader | None = None
        self.desktop_writer: asyncio.StreamWriter | None = None
        self.desktop_done:   asyncio.Event | None        = None
        self.privilege: str = "unknown"
        self.cmd_history: list[str] = []
        self.tcp_handler_alive: bool = False
        self.shell_output_queue: asyncio.Queue | None = None
        self.campaign_id: str | None = None
