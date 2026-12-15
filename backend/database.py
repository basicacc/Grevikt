import aiosqlite
import json
import os
import time
import uuid
from pathlib import Path

DB_PATH = Path(os.environ.get("DATABASE_PATH", str(Path(__file__).parent.parent / "data" / "grevikt.db")))

_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    global _db
    if _db is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _db = await aiosqlite.connect(str(DB_PATH))
        _db.row_factory = aiosqlite.Row
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA foreign_keys=ON")
    return _db


async def init_db():
    db = await get_db()
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            discord_id TEXT,
            telegram_chat_id TEXT,
            license_id TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            created_at INTEGER NOT NULL,
            expires_at INTEGER,
            status TEXT NOT NULL DEFAULT 'active',
            last_login_at INTEGER,
            last_login_ip TEXT
        );

        CREATE TABLE IF NOT EXISTS licenses (
            id TEXT PRIMARY KEY,
            key_hash TEXT UNIQUE NOT NULL,
            org TEXT,
            tier TEXT,
            seats INTEGER DEFAULT 1,
            expires_at INTEGER,
            revoked INTEGER DEFAULT 0,
            user_id TEXT,
            raw_payload TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS builds (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            name TEXT,
            config_json TEXT,
            build_token TEXT UNIQUE,
            transport_key_hex TEXT,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            build_id TEXT,
            build_token TEXT,
            implant_id TEXT,
            addr TEXT,
            transport_via TEXT,
            gate_id TEXT,
            connected_at INTEGER,
            last_seen INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (build_id) REFERENCES builds(id)
        );

        CREATE TABLE IF NOT EXISTS notification_configs (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            type TEXT NOT NULL,
            config_json TEXT,
            enabled INTEGER DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS refresh_tokens (
            jti TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_builds_user ON builds(user_id);
        CREATE INDEX IF NOT EXISTS idx_builds_token ON builds(build_token);
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
        CREATE INDEX IF NOT EXISTS idx_licenses_keyhash ON licenses(key_hash);
        CREATE INDEX IF NOT EXISTS idx_notif_user ON notification_configs(user_id);
        CREATE INDEX IF NOT EXISTS idx_refresh_user ON refresh_tokens(user_id);

        -- User permissions (per-user JSON config)
        CREATE TABLE IF NOT EXISTS user_permissions (
            user_id TEXT PRIMARY KEY,
            permissions_json TEXT NOT NULL DEFAULT '{}',
            updated_at INTEGER NOT NULL,
            updated_by TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        -- Phase 0E: Campaigns
        CREATE TABLE IF NOT EXISTS campaigns (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_by TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            status TEXT DEFAULT 'active',
            FOREIGN KEY (created_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS campaign_members (
            campaign_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'operator',
            PRIMARY KEY (campaign_id, user_id),
            FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        -- Live event log (implant activity feed)
        CREATE TABLE IF NOT EXISTS live_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            type TEXT NOT NULL,
            session_id TEXT,
            tag TEXT,
            data_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_live_events_ts ON live_events(ts);
        CREATE INDEX IF NOT EXISTS idx_live_events_session ON live_events(session_id);
        CREATE INDEX IF NOT EXISTS idx_live_events_type ON live_events(type);

        -- Phase 0E: Audit log (append-only)
        CREATE TABLE IF NOT EXISTS audit_log (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            campaign_id TEXT,
            session_id TEXT,
            action TEXT NOT NULL,
            detail_json TEXT,
            ip TEXT,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);
        CREATE INDEX IF NOT EXISTS idx_audit_campaign ON audit_log(campaign_id);
        CREATE INDEX IF NOT EXISTS idx_audit_session ON audit_log(session_id);
        CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_log(created_at);

        -- Phase 0E: Structured loot
        CREATE TABLE IF NOT EXISTS loot (
            id TEXT PRIMARY KEY,
            campaign_id TEXT,
            session_id TEXT,
            type TEXT NOT NULL,
            data_json TEXT,
            source_file TEXT,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (campaign_id) REFERENCES campaigns(id)
        );
        CREATE INDEX IF NOT EXISTS idx_loot_campaign ON loot(campaign_id);
        CREATE INDEX IF NOT EXISTS idx_loot_session ON loot(session_id);
        CREATE INDEX IF NOT EXISTS idx_loot_type ON loot(type);

        -- Phase 0E: Credential correlation
        CREATE TABLE IF NOT EXISTS credential_map (
            id TEXT PRIMARY KEY,
            loot_id TEXT NOT NULL,
            username TEXT,
            password_or_hash TEXT,
            domain TEXT,
            url TEXT,
            source TEXT,
            hosts_json TEXT,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (loot_id) REFERENCES loot(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_credmap_user ON credential_map(username);
        CREATE INDEX IF NOT EXISTS idx_credmap_domain ON credential_map(domain);
        CREATE INDEX IF NOT EXISTS idx_credmap_loot ON credential_map(loot_id);

        -- Phase 0E: Session tags and notes
        CREATE TABLE IF NOT EXISTS session_tags (
            session_id TEXT NOT NULL,
            tag TEXT NOT NULL,
            created_by TEXT,
            created_at INTEGER NOT NULL,
            PRIMARY KEY (session_id, tag)
        );

        CREATE TABLE IF NOT EXISTS session_notes (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_notes_session ON session_notes(session_id);

        -- Phase 0E: Session locks
        CREATE TABLE IF NOT EXISTS session_locks (
            session_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            locked_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        -- Admin notes on users
        CREATE TABLE IF NOT EXISTS user_notes (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            author_id TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (author_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_user_notes_user ON user_notes(user_id);

        -- Gate registry
        CREATE TABLE IF NOT EXISTS gates (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token TEXT UNIQUE NOT NULL,
            name TEXT DEFAULT '',
            transports_json TEXT DEFAULT '["tcp","http"]',
            listen_port INTEGER DEFAULT 443,
            last_seen INTEGER DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_gates_user ON gates(user_id);
        CREATE INDEX IF NOT EXISTS idx_gates_token ON gates(token);

        -- Live HTTP session state (survives restarts)
        CREATE TABLE IF NOT EXISTS live_http_sessions (
            sid TEXT PRIMARY KEY,
            folder TEXT NOT NULL,
            addr TEXT NOT NULL,
            user_id TEXT,
            os_type TEXT DEFAULT '',
            seal_key_hex TEXT,
            updated_at INTEGER NOT NULL
        );

        -- Scheduled commands
        CREATE TABLE IF NOT EXISTS scheduled_commands (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            command TEXT NOT NULL,
            arg TEXT DEFAULT '',
            schedule_cron TEXT NOT NULL,
            next_run INTEGER NOT NULL,
            enabled INTEGER DEFAULT 1,
            created_by TEXT,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sched_next ON scheduled_commands(next_run);

        -- Session command history
        CREATE TABLE IF NOT EXISTS session_commands (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            user_id TEXT,
            command TEXT NOT NULL,
            args TEXT DEFAULT '',
            status TEXT DEFAULT 'sent',
            result TEXT,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sess_cmds_session ON session_commands(session_id);
        CREATE INDEX IF NOT EXISTS idx_sess_cmds_user ON session_commands(user_id);

        -- Admin alerts
        CREATE TABLE IF NOT EXISTS admin_alerts (
            id TEXT PRIMARY KEY,
            alert_type TEXT NOT NULL,
            config_json TEXT NOT NULL DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            created_by TEXT,
            created_at INTEGER NOT NULL
        );

        -- Login tracking
        CREATE TABLE IF NOT EXISTS user_logins (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            ip TEXT,
            user_agent TEXT,
            success INTEGER NOT NULL,
            failure_reason TEXT,
            country TEXT,
            city TEXT,
            lat REAL,
            lng REAL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS download_log (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            build_id TEXT,
            filename TEXT NOT NULL,
            ip TEXT,
            user_agent TEXT,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_dl_user ON download_log(user_id);
        CREATE INDEX IF NOT EXISTS idx_dl_build ON download_log(build_id);

        -- Invites
        CREATE TABLE IF NOT EXISTS invites (
            id TEXT PRIMARY KEY,
            code TEXT UNIQUE NOT NULL,
            tier TEXT DEFAULT 'standard',
            role TEXT DEFAULT 'user',
            permissions_json TEXT,
            max_uses INTEGER DEFAULT 1,
            uses INTEGER DEFAULT 0,
            created_by TEXT,
            created_at INTEGER NOT NULL,
            expires_at INTEGER,
            active INTEGER DEFAULT 1
        );
        CREATE INDEX IF NOT EXISTS idx_invites_code ON invites(code);

        -- Announcements
        CREATE TABLE IF NOT EXISTS announcements (
            id TEXT PRIMARY KEY,
            message TEXT NOT NULL,
            ann_type TEXT NOT NULL DEFAULT 'info',
            target TEXT DEFAULT 'all',
            created_by TEXT,
            created_at INTEGER NOT NULL,
            active INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS announcement_dismissals (
            user_id TEXT NOT NULL,
            ann_id TEXT NOT NULL,
            dismissed_at INTEGER NOT NULL,
            PRIMARY KEY (user_id, ann_id)
        );

        CREATE TABLE IF NOT EXISTS user_groups (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            permissions_json TEXT NOT NULL DEFAULT '{}',
            created_by TEXT,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_group_members (
            group_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            added_by TEXT,
            added_at INTEGER NOT NULL,
            PRIMARY KEY (group_id, user_id),
            FOREIGN KEY (group_id) REFERENCES user_groups(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS ip_rules (
            id TEXT PRIMARY KEY,
            rule_type TEXT NOT NULL,
            scope TEXT NOT NULL DEFAULT 'global',
            ip_pattern TEXT NOT NULL,
            user_id TEXT,
            note TEXT DEFAULT '',
            created_by TEXT,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ip_rules_type ON ip_rules(rule_type);

        -- Admin Notifications
        CREATE TABLE IF NOT EXISTS admin_notifications (
            id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT DEFAULT '',
            link TEXT DEFAULT '',
            read INTEGER DEFAULT 0,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_admin_notif_time ON admin_notifications(created_at);

        -- User Notifications
        CREATE TABLE IF NOT EXISTS user_notifications (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id),
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT DEFAULT '',
            link TEXT DEFAULT '',
            read INTEGER DEFAULT 0,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_user_notif_uid ON user_notifications(user_id, created_at);

        -- API Keys
        CREATE TABLE IF NOT EXISTS api_keys (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id),
            key_hash TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            name TEXT NOT NULL,
            scopes_json TEXT DEFAULT '[]',
            rate_limit INTEGER DEFAULT 120,
            last_used_at INTEGER,
            expires_at INTEGER,
            created_at INTEGER NOT NULL,
            revoked INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON api_keys(key_hash);

        CREATE TABLE IF NOT EXISTS api_daily_usage (
            user_id TEXT NOT NULL,
            date TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, date)
        );

        -- Password history for reuse prevention
        CREATE TABLE IF NOT EXISTS password_history (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id),
            password_hash TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );

        -- Playbooks
        CREATE TABLE IF NOT EXISTS playbooks (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            trigger_type TEXT DEFAULT 'manual',
            trigger_config TEXT DEFAULT '',
            steps_json TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            created_by TEXT,
            created_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS totp_secrets (
            user_id TEXT PRIMARY KEY,
            secret TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0,
            pending INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            last_used_code TEXT,
            last_used_at INTEGER,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            last_failed_at INTEGER
        );

        CREATE TABLE IF NOT EXISTS totp_backup_codes (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            code_hash TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            used_at INTEGER,
            created_at INTEGER NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_totp_backup_codes_user ON totp_backup_codes(user_id);

        CREATE TABLE IF NOT EXISTS build_presets (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            config_json TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_build_presets_user ON build_presets(user_id);

        CREATE TABLE IF NOT EXISTS spokes (
            id TEXT PRIMARY KEY,
            name TEXT,
            public_url TEXT,
            status TEXT NOT NULL DEFAULT 'offline',
            session_count INTEGER NOT NULL DEFAULT 0,
            last_seen INTEGER,
            connected_at INTEGER
        );

        CREATE TABLE IF NOT EXISTS email_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token TEXT UNIQUE NOT NULL,
            type TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            used INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS admin_notifications (
            id TEXT PRIMARY KEY,
            ts INTEGER NOT NULL,
            level TEXT NOT NULL DEFAULT 'info',
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            read INTEGER NOT NULL DEFAULT 0,
            link TEXT
        );

        CREATE TABLE IF NOT EXISTS remote_exfil (
            id TEXT PRIMARY KEY,
            spoke_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            filename TEXT,
            tag TEXT,
            size INTEGER DEFAULT 0,
            ts INTEGER,
            rel_path TEXT,
            FOREIGN KEY (spoke_id) REFERENCES spokes(id)
        );
        CREATE INDEX IF NOT EXISTS idx_remote_exfil_session ON remote_exfil(session_id);
        CREATE INDEX IF NOT EXISTS idx_remote_exfil_spoke   ON remote_exfil(spoke_id);

        CREATE TABLE IF NOT EXISTS chat_rooms (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL DEFAULT 'group',
            name TEXT,
            created_by TEXT,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_room_members (
            room_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            last_read_ts INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (room_id, user_id)
        );
        CREATE INDEX IF NOT EXISTS idx_crm_user ON chat_room_members(user_id);

        CREATE TABLE IF NOT EXISTS chat_messages (
            id TEXT PRIMARY KEY,
            room_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            username TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            reply_to TEXT,
            edited_at INTEGER,
            deleted INTEGER NOT NULL DEFAULT 0,
            ts INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_cmsg_room ON chat_messages(room_id, ts);

        CREATE TABLE IF NOT EXISTS chat_reactions (
            message_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            emoji TEXT NOT NULL,
            PRIMARY KEY (message_id, user_id, emoji)
        );

        CREATE TABLE IF NOT EXISTS chat_attachments (
            id TEXT PRIMARY KEY,
            message_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            mimetype TEXT,
            size INTEGER DEFAULT 0,
            rel_path TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_catt_msg ON chat_attachments(message_id);

        CREATE TABLE IF NOT EXISTS chat_blocks (
            blocker_id TEXT NOT NULL,
            blocked_id TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            PRIMARY KEY (blocker_id, blocked_id)
        );

        CREATE TABLE IF NOT EXISTS user_tags (
            user_id TEXT NOT NULL,
            tag TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            PRIMARY KEY (user_id, tag),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_user_tags_tag ON user_tags(tag);

        CREATE TABLE IF NOT EXISTS alert_rules (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            event_type TEXT NOT NULL,
            field TEXT,
            operator TEXT,
            value TEXT,
            webhook_id TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            last_triggered INTEGER,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS build_checkins (
            build_id TEXT PRIMARY KEY,
            last_seen INTEGER NOT NULL,
            checkin_count INTEGER NOT NULL DEFAULT 0,
            first_seen_ip TEXT
        );

        CREATE TABLE IF NOT EXISTS build_policy_rules (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            condition_json TEXT NOT NULL,
            action TEXT NOT NULL DEFAULT 'block',
            tiers_json TEXT NOT NULL DEFAULT '[]',
            msg TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS alert_thresholds (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            metric TEXT NOT NULL,
            operator TEXT NOT NULL DEFAULT 'gt',
            value REAL NOT NULL,
            duration_s INTEGER NOT NULL DEFAULT 0,
            webhook_id TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exfil_archives (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            r2_key TEXT NOT NULL,
            presigned_url TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            file_count INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS detection_events (
            id           TEXT PRIMARY KEY,
            build_id     TEXT NOT NULL,
            user_id      TEXT NOT NULL,
            edr_name     TEXT NOT NULL,
            edr_version  TEXT,
            detected     INTEGER NOT NULL,
            os_version   TEXT,
            loader_type  TEXT,
            crypter      TEXT,
            sleep_obf    INTEGER,
            ollvm        INTEGER,
            techniques   TEXT,
            target_os    TEXT,
            created_at   INTEGER NOT NULL
        );
    """)
    # Migrations for existing DBs
    for migration in [
        "ALTER TABLE sessions ADD COLUMN spoke_id TEXT",
        "ALTER TABLE sessions ADD COLUMN hostname TEXT",
        "ALTER TABLE users ADD COLUMN custom_domain TEXT",
        "ALTER TABLE users ADD COLUMN expires_at INTEGER",
        "ALTER TABLE users ADD COLUMN status TEXT NOT NULL DEFAULT 'active'",
        "ALTER TABLE users ADD COLUMN last_login_at INTEGER",
        "ALTER TABLE users ADD COLUMN last_login_ip TEXT",
        "ALTER TABLE builds ADD COLUMN saas_privkey_pem TEXT",
        "ALTER TABLE builds ADD COLUMN server_sign_privkey_pem TEXT",
        "ALTER TABLE builds ADD COLUMN campaign_id TEXT REFERENCES campaigns(id)",
        "ALTER TABLE sessions ADD COLUMN campaign_id TEXT REFERENCES campaigns(id)",
        "ALTER TABLE sessions ADD COLUMN os_type TEXT",
        "ALTER TABLE sessions ADD COLUMN disconnected_at INTEGER",
        "ALTER TABLE sessions ADD COLUMN gate_id TEXT",
        "ALTER TABLE gates ADD COLUMN host TEXT DEFAULT ''",
        "ALTER TABLE user_logins ADD COLUMN country TEXT",
        "ALTER TABLE user_logins ADD COLUMN city TEXT",
        "ALTER TABLE user_logins ADD COLUMN lat REAL",
        "ALTER TABLE user_logins ADD COLUMN lng REAL",
        "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE users ADD COLUMN password_changed_at INTEGER",
        "ALTER TABLE users ADD COLUMN force_password_change INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE invites ADD COLUMN template TEXT DEFAULT ''",
        "ALTER TABLE licenses ADD COLUMN template TEXT DEFAULT ''",
        "ALTER TABLE users ADD COLUMN onboarding_version INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE chat_messages ADD COLUMN gif_url TEXT",
        "ALTER TABLE chat_messages ADD COLUMN pinned_at INTEGER",
        "ALTER TABLE users ADD COLUMN require_totp INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE api_keys ADD COLUMN use_count INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE users ADD COLUMN email TEXT",
        "ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE sessions ADD COLUMN parent_session_id TEXT",
        "ALTER TABLE users ADD COLUMN active_campaign_id TEXT REFERENCES campaigns(id) ON DELETE SET NULL",
        "ALTER TABLE builds ADD COLUMN auto_campaign INTEGER NOT NULL DEFAULT 1",
    ]:
        try:
            await db.execute(migration)
        except Exception:
            pass
    await db.commit()


def new_id() -> str:
    return uuid.uuid4().hex


ADMIN_USERNAME = os.environ.get("GREVIKT_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("GREVIKT_ADMIN_PASSWORD", "")


async def seed_admin():
    db = await get_db()
    row = await db.execute_fetchall(
        "SELECT id FROM users WHERE role IN ('admin', 'owner') LIMIT 1")
    if row:
        return
    from .auth import hash_password
    import secrets as _secrets
    password = ADMIN_PASSWORD or _secrets.token_urlsafe(18)
    pw_hash = hash_password(password)
    uid = new_id()
    import time
    await db.execute(
        "INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?, ?, ?, 'owner', ?)",
        (uid, ADMIN_USERNAME, pw_hash, int(time.time()))
    )
    await db.commit()
    print(f"[+] Owner account created: {ADMIN_USERNAME}")
    if not ADMIN_PASSWORD:
        print(f"[+] Generated owner password: {password}")


async def get_user_by_discord_id(discord_id: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall("SELECT * FROM users WHERE discord_id = ?", (discord_id,))
    return dict(row[0]) if row else None




# ── The rest of the module lives in backend/db/ ───────────────────────────
# Each part imports get_db and friends from this module, which exists in
# sys.modules by the time these lines run.
from .db._core import *  # noqa: F401,F403
from .db.users import *  # noqa: F401,F403
from .db.notifications import *  # noqa: F401,F403
from .db.api_keys import *  # noqa: F401,F403
from .db.logins import *  # noqa: F401,F403
from .db.licenses import *  # noqa: F401,F403
from .db.builds import *  # noqa: F401,F403
from .db.spokes import *  # noqa: F401,F403
from .db.sessions import *  # noqa: F401,F403
from .db.tokens import *  # noqa: F401,F403
from .db.campaigns import *  # noqa: F401,F403
from .db.audit import *  # noqa: F401,F403
from .db.events import *  # noqa: F401,F403
from .db.loot import *  # noqa: F401,F403
from .db.session_meta import *  # noqa: F401,F403
from .db.permissions import *  # noqa: F401,F403
from .db.scheduling import *  # noqa: F401,F403
from .db.misc import *  # noqa: F401,F403
from .db.playbooks import *  # noqa: F401,F403
from .db.tags_alerts import *  # noqa: F401,F403
from .db.groups import *  # noqa: F401,F403
from .db.totp import *  # noqa: F401,F403
from .db.chat import *  # noqa: F401,F403
from .db.exfil_archives import *  # noqa: F401,F403
from .db.chat import _parse_attachments  # noqa: F401
from .db.permissions import _mk_tpl, _deep_merge  # noqa: F401
from .db.totp import _migrate_totp_replay_columns  # noqa: F401
