"""Explicit, additive dashboard migrations; legacy startup stays unchanged."""

import sqlite3
from contextlib import closing
from pathlib import Path

from src.db.sqlite_config import DASHBOARD_TIMEOUT_SECONDS, configure_connection


MIGRATIONS = ((1, (
    """CREATE TABLE dashboard_calls (
        call_id TEXT PRIMARY KEY,
        session_id TEXT UNIQUE REFERENCES call_sessions(session_id),
        lifecycle TEXT NOT NULL DEFAULT 'bot'
            CHECK(lifecycle IN ('bot','waiting','connecting','operator','reconnecting','ended')),
        booking_status TEXT NOT NULL DEFAULT 'collecting',
        snapshot_json TEXT NOT NULL DEFAULT '{}',
        access_hash TEXT NOT NULL UNIQUE,
        owner_email TEXT, owner_device TEXT, claim_token TEXT,
        claim_deadline REAL, reconnect_deadline REAL,
        version INTEGER NOT NULL DEFAULT 0,
        created_at REAL NOT NULL, updated_at REAL NOT NULL
    )""",
    """CREATE TABLE dashboard_rooms (
        room_name TEXT PRIMARY KEY,
        call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id),
        kind TEXT NOT NULL CHECK(kind IN ('initial','callback')),
        created_at REAL NOT NULL, ended_at REAL
    )""",
    """CREATE TABLE dashboard_requests (
        call_id TEXT PRIMARY KEY REFERENCES dashboard_calls(call_id),
        status TEXT NOT NULL CHECK(status IN ('waiting','claimed','active','callback','closed','expired','canceled')),
        reason TEXT NOT NULL, wait_deadline REAL NOT NULL,
        callback_deadline REAL NOT NULL, updated_at REAL NOT NULL
    )""",
    """CREATE TABLE dashboard_drafts (
        call_id TEXT PRIMARY KEY REFERENCES dashboard_calls(call_id),
        payload_json TEXT NOT NULL DEFAULT '{}', revision INTEGER NOT NULL DEFAULT 0,
        updated_by TEXT, updated_at REAL NOT NULL
    )""",
    """CREATE TABLE dashboard_transcripts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id),
        room_name TEXT NOT NULL REFERENCES dashboard_rooms(room_name),
        item_id TEXT NOT NULL, speaker TEXT NOT NULL CHECK(speaker IN ('customer','bot','operator')),
        track_id TEXT NOT NULL, text TEXT NOT NULL,
        is_final INTEGER NOT NULL CHECK(is_final IN (0,1)),
        occurred_at REAL NOT NULL, updated_at REAL NOT NULL,
        UNIQUE(room_name, track_id, item_id)
    )""",
    """CREATE TABLE dashboard_transcript_gaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id),
        room_name TEXT NOT NULL REFERENCES dashboard_rooms(room_name),
        track_id TEXT NOT NULL, started_at REAL NOT NULL, ended_at REAL,
        reason TEXT NOT NULL
    )""",
    """CREATE TABLE dashboard_booking_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id),
        booking_id TEXT NOT NULL REFERENCES bookings(booking_id),
        action TEXT NOT NULL CHECK(action IN ('confirm','modify','cancel')),
        before_json TEXT NOT NULL, after_json TEXT NOT NULL,
        reason TEXT NOT NULL, actor_email TEXT NOT NULL, created_at REAL NOT NULL
    )""",
    """CREATE TABLE dashboard_outbox (
        sequence INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT NOT NULL UNIQUE,
        call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id),
        topic TEXT NOT NULL, payload_json TEXT NOT NULL,
        created_at REAL NOT NULL, published_at REAL
    )""",
    "CREATE INDEX dashboard_request_queue ON dashboard_requests(status, wait_deadline)",
    "CREATE INDEX dashboard_transcript_call ON dashboard_transcripts(call_id, id)",
    "CREATE INDEX dashboard_outbox_pending ON dashboard_outbox(published_at, sequence)",
)), (2, (
    "CREATE TABLE dashboard_auth (secret_hash TEXT PRIMARY KEY, email TEXT NOT NULL, csrf TEXT NOT NULL, expires_at REAL NOT NULL)",
    "CREATE TABLE dashboard_oauth (state_hash TEXT PRIMARY KEY, nonce TEXT NOT NULL, verifier TEXT NOT NULL, expires_at REAL NOT NULL)",
    "CREATE TABLE dashboard_presence (subject TEXT PRIMARY KEY, seen_at REAL NOT NULL, status TEXT NOT NULL)",
    "CREATE TABLE dashboard_invites (invite_id TEXT PRIMARY KEY, call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id), email TEXT NOT NULL, device TEXT NOT NULL, expires_at REAL NOT NULL, status TEXT NOT NULL, room_name TEXT)",
    "CREATE UNIQUE INDEX dashboard_one_invite ON dashboard_invites(call_id) WHERE status='pending'",
    "CREATE TABLE dashboard_commands (command_id TEXT PRIMARY KEY, call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id), kind TEXT NOT NULL, version INTEGER NOT NULL, payload_json TEXT NOT NULL, created_at REAL NOT NULL, completed_at REAL, error TEXT)",
    "CREATE TABLE dashboard_idempotency (actor TEXT NOT NULL, key TEXT NOT NULL, fingerprint TEXT NOT NULL, response_json TEXT NOT NULL, PRIMARY KEY(actor,key))",
    "ALTER TABLE dashboard_calls ADD COLUMN outcome TEXT",
)), (3, (
    "CREATE TABLE customer_accounts (account_id TEXT PRIMARY KEY, google_sub TEXT NOT NULL UNIQUE, email TEXT NOT NULL, name TEXT NOT NULL, phone TEXT, admitted_at REAL, created_at REAL NOT NULL)",
    "CREATE TABLE customer_auth (secret_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES customer_accounts(account_id), csrf TEXT NOT NULL, expires_at REAL NOT NULL)",
    "CREATE TABLE customer_oauth (state_hash TEXT PRIMARY KEY, nonce TEXT NOT NULL, verifier TEXT NOT NULL, expires_at REAL NOT NULL)",
    "ALTER TABLE dashboard_calls ADD COLUMN account_id TEXT REFERENCES customer_accounts(account_id)",
    "ALTER TABLE call_sessions ADD COLUMN account_id TEXT REFERENCES customer_accounts(account_id)",
    "ALTER TABLE call_sessions ADD COLUMN contact_phone TEXT",
    "ALTER TABLE bookings ADD COLUMN account_id TEXT REFERENCES customer_accounts(account_id)",
    "ALTER TABLE bookings ADD COLUMN contact_phone TEXT",
    "CREATE TABLE dashboard_text_messages (message_id TEXT PRIMARY KEY, call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id), room_name TEXT NOT NULL, speaker TEXT NOT NULL, actor TEXT NOT NULL, text TEXT NOT NULL, created_at REAL NOT NULL, dispatched_at REAL, error TEXT)",
    "CREATE INDEX dashboard_text_pending ON dashboard_text_messages(call_id, dispatched_at, created_at)",
)), (4, (
    "ALTER TABLE dashboard_calls ADD COLUMN resume_session_id TEXT REFERENCES call_sessions(session_id)",
    """CREATE TABLE agent_requests (
        request_id TEXT PRIMARY KEY, account_id TEXT REFERENCES customer_accounts(account_id),
        owner_session_id TEXT NOT NULL REFERENCES call_sessions(session_id),
        generation INTEGER NOT NULL DEFAULT 1, checkpoint_version INTEGER NOT NULL DEFAULT 1,
        checkpoint_json TEXT, booking_id TEXT UNIQUE REFERENCES bookings(booking_id),
        updated_at REAL NOT NULL
    )""",
    """CREATE TABLE agent_request_sessions (
        session_id TEXT PRIMARY KEY REFERENCES call_sessions(session_id),
        request_id TEXT NOT NULL REFERENCES agent_requests(request_id),
        generation INTEGER NOT NULL, created_at REAL NOT NULL
    )""",
    "CREATE INDEX agent_request_recent ON agent_requests(account_id, updated_at)",
)), (5, (
    "ALTER TABLE customer_accounts ADD COLUMN contact_key TEXT",
    "ALTER TABLE customer_accounts ADD COLUMN blocked INTEGER NOT NULL DEFAULT 0 CHECK(blocked IN (0,1))",
    "CREATE UNIQUE INDEX customer_contact_key ON customer_accounts(contact_key) WHERE contact_key IS NOT NULL",
    "DELETE FROM customer_auth",
    "DELETE FROM customer_oauth",
    "ALTER TABLE dashboard_calls ADD COLUMN owner_auth_hash TEXT",
    "CREATE TABLE customer_login_limits (bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, reset_at REAL NOT NULL)",
    "CREATE TABLE customer_connections (id INTEGER PRIMARY KEY, account_id TEXT NOT NULL REFERENCES customer_accounts(account_id), call_id TEXT REFERENCES dashboard_calls(call_id), ip TEXT NOT NULL, agent TEXT NOT NULL, created_at REAL NOT NULL)",
    "CREATE INDEX customer_connections_recent ON customer_connections(account_id,created_at)",
    "CREATE INDEX customer_connections_call ON customer_connections(call_id,created_at)",
    "CREATE TABLE dashboard_admin_audit (id INTEGER PRIMARY KEY, actor TEXT NOT NULL, account_id TEXT, call_id TEXT, action TEXT NOT NULL, created_at REAL NOT NULL)",
    "CREATE TABLE dashboard_monitors (monitor_id TEXT PRIMARY KEY, call_id TEXT NOT NULL REFERENCES dashboard_calls(call_id), room_name TEXT NOT NULL, actor TEXT NOT NULL, auth_hash TEXT NOT NULL, expires_at REAL NOT NULL, stopped_at REAL, acknowledged_at REAL, revoked_at REAL)",
    "CREATE TABLE dashboard_observations (id INTEGER PRIMARY KEY, call_id TEXT, kind TEXT NOT NULL, value REAL, created_at REAL NOT NULL)",
    "CREATE INDEX dashboard_account_calls ON dashboard_calls(account_id,created_at)",
    "CREATE INDEX dashboard_monitor_pending ON dashboard_monitors(call_id) WHERE stopped_at IS NULL OR revoked_at IS NULL",
    "CREATE INDEX dashboard_observations_time ON dashboard_observations(created_at,kind)",
    "CREATE INDEX dashboard_admin_account_audit ON dashboard_admin_audit(account_id,id)",
)),)


def migrate_dashboard(db_path: str) -> int:
    """Apply under one write lock. Never executescript inside the transaction."""
    uri = Path(db_path).resolve().as_uri() + '?mode=rw'
    with closing(sqlite3.connect(uri, uri=True, timeout=DASHBOARD_TIMEOUT_SECONDS)) as conn, conn:
        configure_connection(conn, DASHBOARD_TIMEOUT_SECONDS)
        conn.execute('BEGIN IMMEDIATE')
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='call_sessions'"
        ).fetchone():
            raise ValueError('Initialize the legacy booking database before dashboard migration')
        conn.execute('CREATE TABLE IF NOT EXISTS dashboard_migrations (version INTEGER PRIMARY KEY)')
        applied = {row[0] for row in conn.execute('SELECT version FROM dashboard_migrations')}
        known = {version for version, _ in MIGRATIONS}
        if applied - known:
            raise ValueError('Dashboard database is newer than this application')
        for version, statements in MIGRATIONS:
            if version not in applied:
                for statement in statements:
                    conn.execute(statement)
                conn.execute('INSERT INTO dashboard_migrations VALUES (?)', (version,))
        return max(known)


def backup_database(db_path: str, destination: str) -> None:
    """Use SQLite online backup, including committed WAL data; refuse overwrite."""
    source = Path(db_path).resolve()
    target = Path(destination).resolve()
    if not source.is_file():
        raise ValueError('Source database does not exist')
    if source == target:
        raise ValueError('Backup must use a separate path')
    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents accidentally overwriting another backup.
    with target.open('xb'):
        pass
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src:
        with closing(sqlite3.connect(str(target))) as dst:
            src.backup(dst)
            # The page copy carries the WAL flag; a backup must not need -wal/-shm files.
            dst.execute('PRAGMA journal_mode=DELETE')


def migrate_admission(path):
    """Explicit upgrade of the shared admission store; stop writers and back up first."""
    with closing(sqlite3.connect(str(path), timeout=10)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute(
            'CREATE TABLE IF NOT EXISTS admission '
            '(id TEXT PRIMARY KEY, kind TEXT NOT NULL, expires REAL NOT NULL)'
        )
        conn.execute(
            'CREATE TABLE IF NOT EXISTS admission_accounts '
            '(lease_id TEXT PRIMARY KEY, account_id TEXT NOT NULL UNIQUE)'
        )
