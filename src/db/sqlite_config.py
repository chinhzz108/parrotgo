"""Shared SQLite connection settings and controlled journal-mode operations.

Per-connection settings (busy_timeout, foreign_keys) are cheap and applied on
every connection. journal_mode=WAL is persistent in the database file, so it is
only changed by an explicit operator command, never on a request path.
"""

import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

# Existing timeouts, kept per database. Booking commits keep the implicit
# sqlite3 default (5 s) so their retry/rollback semantics do not change.
BOOKING_TIMEOUT_SECONDS = 5.0
DASHBOARD_TIMEOUT_SECONDS = 10.0
ADMISSION_TIMEOUT_SECONDS = 10.0

# WAL requires shared-memory locking across processes on one host.
_UNSAFE_FS = ("nfs", "nfs4", "cifs", "smb", "smb3", "smbfs", "9p", "afs", "glusterfs", "ceph")


def configure_connection(conn, timeout_seconds, *, foreign_keys=True):
    """Make the busy handler explicit and identical to the connect() timeout."""
    conn.execute(f"PRAGMA busy_timeout = {int(timeout_seconds * 1000)}")
    if foreign_keys:
        conn.execute("PRAGMA foreign_keys = ON")
    return conn


def journal_mode(path):
    # mode=rw: a read-only open of a WAL file can fail without its -shm file.
    uri = Path(path).resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, timeout=BOOKING_TIMEOUT_SECONDS)) as conn:
        return conn.execute("PRAGMA journal_mode").fetchone()[0].lower()


def filesystem_type(path):
    """Best effort on Linux (/proc/mounts); None when unknown."""
    if not sys.platform.startswith("linux"):
        return None
    target, best, fs = str(Path(path).resolve()), "", None
    try:
        with open("/proc/mounts", encoding="utf-8") as mounts:
            for line in mounts:
                parts = line.split()
                if len(parts) >= 3 and (target == parts[1] or target.startswith(parts[1].rstrip("/") + "/")) and len(parts[1]) >= len(best):
                    best, fs = parts[1], parts[2]
    except OSError:
        return None
    return fs


def wal_unsafe_reason(path):
    fs = filesystem_type(path)
    if fs and (fs in _UNSAFE_FS or fs.startswith("fuse.")):
        return f"filesystem {fs} does not guarantee SQLite WAL shared-memory locking"
    return None


def _existing(path):
    p = Path(path).resolve()
    if not p.is_file():
        raise ValueError(f"Database does not exist: {p}")
    return p


def enable_wal(path):
    """Switch an existing database to WAL; run only with writers stopped."""
    p = _existing(path)
    reason = wal_unsafe_reason(p)
    if reason:
        raise ValueError(reason)
    with closing(sqlite3.connect(p.as_uri() + "?mode=rw", uri=True, timeout=BOOKING_TIMEOUT_SECONDS)) as conn:
        mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower()
    if mode != "wal":
        raise ValueError(f"SQLite refused WAL; journal_mode is {mode}")
    return mode


def disable_wal(path):
    """Checkpoint everything back into the main file and return to rollback journal."""
    p = _existing(path)
    with closing(sqlite3.connect(p.as_uri() + "?mode=rw", uri=True, timeout=BOOKING_TIMEOUT_SECONDS)) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        mode = conn.execute("PRAGMA journal_mode=DELETE").fetchone()[0].lower()
    if mode != "delete":
        raise ValueError(f"Could not leave WAL; journal_mode is {mode}")
    return mode


def checkpoint(path):
    """Return (busy, wal_frames, checkpointed_frames); busy=1 means readers kept frames."""
    p = _existing(path)
    with closing(sqlite3.connect(p.as_uri() + "?mode=rw", uri=True, timeout=BOOKING_TIMEOUT_SECONDS)) as conn:
        return tuple(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())


def status(path):
    p = _existing(path)
    return {
        "path": str(p), "journal_mode": journal_mode(p), "filesystem": filesystem_type(p),
        "wal_bytes": os.path.getsize(str(p) + "-wal") if os.path.exists(str(p) + "-wal") else 0,
        "wal_unsafe_reason": wal_unsafe_reason(p),
    }
