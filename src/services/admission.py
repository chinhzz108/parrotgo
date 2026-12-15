"""Atomic admission leases shared by web and voice processes on one VPS."""

import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from src.config import settings
from src.db.sqlite_config import ADMISSION_TIMEOUT_SECONDS, configure_connection
from src.db.dashboard_migrations import migrate_admission

WEB_TTL = 600
VOICE_TTL = 120
TOKEN_TTL = 60


class CapacityFull(Exception):
    pass


class AccountCallActive(Exception):
    pass


class AdmissionUpgradeRequired(RuntimeError):
    pass


class Admission:
    def __init__(self, path=None, limit=None, clock=time.time):
        self.path = path
        self.limit = limit
        self.clock = clock

    def connection(self):
        path = Path(self.path or settings.ADMISSION_DB_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), timeout=ADMISSION_TIMEOUT_SECONDS)
        configure_connection(
            conn, ADMISSION_TIMEOUT_SECONDS, foreign_keys=False
        )
        # A new store can be initialized, but existing stores need explicit upgrade.
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='admission'"
        ).fetchone():
            with conn:
                conn.execute('BEGIN IMMEDIATE')
                if not conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='admission'"
                ).fetchone():
                    conn.execute(
                        "CREATE TABLE admission "
                        "(id TEXT PRIMARY KEY, kind TEXT NOT NULL, expires REAL NOT NULL)"
                    )
                    conn.execute(
                        "CREATE TABLE admission_accounts "
                        "(lease_id TEXT PRIMARY KEY, account_id TEXT NOT NULL UNIQUE)"
                    )
        return conn

    def reserve(self, kind, ttl, lease_id=None, *, replaces=None, account_id=None):
        lease_id = lease_id or uuid.uuid4().hex
        with closing(self.connection()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            now = self.clock()
            conn.execute("DELETE FROM admission WHERE expires <= ?", (now,))
            upgraded = conn.execute("SELECT 1 FROM sqlite_master WHERE name='admission_accounts'").fetchone()
            if upgraded:
                conn.execute('DELETE FROM admission_accounts WHERE lease_id NOT IN (SELECT id FROM admission)')
            if account_id:
                if not upgraded:
                    raise AdmissionUpgradeRequired('Run explicit admission migration before customer calls')
                if conn.execute('SELECT 1 FROM admission_accounts WHERE account_id=?', (account_id,)).fetchone():
                    raise AccountCallActive()
            if replaces and replaces != lease_id:
                # The caller must validate access and that the old call ended.
                # Use the existing lease table and the same capacity transaction.
                conn.execute("DELETE FROM admission WHERE id=? AND kind IN ('voice','pending_voice')", (replaces,))
            count = conn.execute("SELECT count(*) FROM admission").fetchone()[0]
            if count >= (self.limit if self.limit is not None else settings.MAX_CONCURRENT_USERS):
                raise CapacityFull()
            conn.execute("INSERT INTO admission VALUES (?, ?, ?)", (lease_id, kind, now + ttl))
            if account_id:
                conn.execute('INSERT INTO admission_accounts VALUES (?,?)', (lease_id, account_id))
        return lease_id

    def snapshot(self):
        with closing(self.connection()) as conn:
            rows = conn.execute('SELECT kind,COUNT(*) FROM admission WHERE expires>? GROUP BY kind', (self.clock(),)).fetchall()
        return {'used': sum(row[1] for row in rows), 'limit': self.limit if self.limit is not None else settings.MAX_CONCURRENT_USERS, 'by_kind': dict(rows)}

    def owns_account(self, lease_id, account_id):
        with closing(self.connection()) as conn:
            return conn.execute('SELECT 1 FROM admission_accounts a JOIN admission l ON l.id=a.lease_id WHERE a.lease_id=? AND a.account_id=? AND l.expires>?', (lease_id, account_id, self.clock())).fetchone() is not None

    def renew(self, lease_id, kind, ttl):
        with closing(self.connection()) as conn, conn:
            now = self.clock()
            return conn.execute("UPDATE admission SET expires=? WHERE id=? AND kind=? AND expires>?",
                                (now + ttl, lease_id, kind, now)).rowcount == 1

    def is_active(self, lease_id, kind):
        with closing(self.connection()) as conn:
            return conn.execute("SELECT 1 FROM admission WHERE id=? AND kind=? AND expires>?",
                                (lease_id, kind, self.clock())).fetchone() is not None

    def claim_voice(self, room):
        with closing(self.connection()) as conn, conn:
            now = self.clock()
            return conn.execute("UPDATE admission SET kind='voice', expires=? WHERE id=? AND kind='pending_voice' AND expires>?",
                                (now + VOICE_TTL, room, now)).rowcount == 1

    def release(self, lease_id, kind):
        with closing(self.connection()) as conn, conn:
            conn.execute("DELETE FROM admission WHERE id=? AND kind=?", (lease_id, kind))
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='admission_accounts'").fetchone():
                conn.execute('DELETE FROM admission_accounts WHERE lease_id=? AND NOT EXISTS (SELECT 1 FROM admission WHERE id=?)', (lease_id, lease_id))


admission = Admission()
