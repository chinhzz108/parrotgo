"""PR-02: SQLite reliability across processes for booking, dashboard outbox and admission."""

import multiprocessing as mp
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

import pytest

import sqlite_workers as workers
from src.cli.production import verify_backup
from src.db import sqlite_config
from src.db.dashboard_migrations import backup_database, migrate_dashboard
from src.db.dashboard_store import DashboardStore
from src.db.sqlite_manager import PersistenceError, SQLiteManager
from src.services.admission import Admission

ROOT = Path(__file__).resolve().parents[1]
CTX = mp.get_context("spawn")
PHONE = "0900000001"


@pytest.fixture
def workdir():
    path = ROOT / ".tmp" / "sqlite-tests" / uuid.uuid4().hex
    path.mkdir(parents=True)
    return path


def make_db(workdir, journal="wal", session_id="s1"):
    db = workdir / "bookings.sqlite3"
    manager = SQLiteManager(db_path=str(db))
    migrate_dashboard(str(db))
    if journal == "wal":
        sqlite_config.enable_wal(db)
    manager.start_session(session_id, PHONE, "Khách thử", None, "Asia/Ho_Chi_Minh", "2026-10-16T02:00:00+07:00")
    return str(db), manager


def rows(db, sql, *args):
    with closing(sqlite3.connect(db)) as conn:
        return conn.execute(sql, args).fetchall()


def start(target, *args):
    proc = CTX.Process(target=target, args=args)
    proc.start()
    return proc


def test_connections_have_explicit_busy_timeout_and_foreign_keys(workdir):
    db, manager = make_db(workdir)
    with closing(manager.get_connection()) as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with DashboardStore(db)._connection() as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 10000
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with closing(Admission(path=str(workdir / "admission.sqlite3")).connection()) as conn:
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 10000


def test_new_databases_stay_in_rollback_journal_until_operator_enables_wal(workdir):
    db = workdir / "fresh.sqlite3"
    SQLiteManager(db_path=str(db))
    migrate_dashboard(str(db))
    Admission(path=str(workdir / "admission.sqlite3")).reserve("web", 60)
    assert sqlite_config.journal_mode(db) == "delete"
    assert sqlite_config.journal_mode(workdir / "admission.sqlite3") == "delete"
    assert sqlite_config.enable_wal(db) == "wal" and sqlite_config.journal_mode(db) == "wal"
    assert sqlite_config.disable_wal(db) == "delete"


def test_enable_wal_refuses_missing_db_and_network_filesystem(workdir, monkeypatch):
    with pytest.raises(ValueError, match="does not exist"):
        sqlite_config.enable_wal(workdir / "missing.sqlite3")
    assert not (workdir / "missing.sqlite3").exists()
    db, _ = make_db(workdir, journal="delete")
    monkeypatch.setattr(sqlite_config, "filesystem_type", lambda path: "nfs4")
    with pytest.raises(ValueError, match="nfs4"):
        sqlite_config.enable_wal(db)
    assert sqlite_config.journal_mode(db) == "delete"


def test_readers_continue_while_writer_holds_transaction(workdir):
    # 1 + 3: dashboard/booking reads during an uncommitted booking commit.
    db, _ = make_db(workdir)
    store = DashboardStore(db)
    call = store.create_call("s1", "room-1")
    ready = CTX.Event()
    writer = start(workers.hold_write_lock, db, 1.5, ready, ("s1", PHONE))
    assert ready.wait(10)
    started = time.perf_counter()
    for _ in range(20):
        assert store.detail(call["call_id"])["call_id"] == call["call_id"]
        assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 0  # no dirty read
    assert time.perf_counter() - started < 1.0  # readers did not wait for the writer
    writer.join(10)
    assert writer.exitcode == 0


def test_two_processes_committing_same_booking_create_one_booking(workdir):
    # 2 + 9: concurrent retry of the same final turn never duplicates the booking.
    db, _ = make_db(workdir)
    begin, out = CTX.Event(), CTX.Queue()
    procs = [start(workers.persist_booking, db, "s1", PHONE, begin, out) for _ in range(4)]
    begin.set()
    results = [out.get(timeout=30) for _ in procs]
    for proc in procs:
        proc.join(10)
    booking_ids = {value for kind, value in results if kind == "ok"}
    assert len(booking_ids) == 1
    assert all("locked" not in value for kind, value in results if kind == "error")
    assert rows(db, "SELECT count(*) FROM bookings WHERE session_id='s1'")[0][0] == 1
    assert rows(db, "SELECT count(*) FROM session_messages WHERE session_id='s1'")[0][0] == 1


def test_outbox_is_written_only_with_its_transaction(workdir, monkeypatch):
    # 4: an aborted transition leaves neither state nor outbox event.
    db, _ = make_db(workdir)
    store = DashboardStore(db)
    original = DashboardStore._event

    def event_then_fail(self, conn, call_id, topic, payload):
        original(self, conn, call_id, topic, payload)
        raise RuntimeError("crash after outbox insert")

    monkeypatch.setattr(DashboardStore, "_event", event_then_fail)
    with pytest.raises(RuntimeError):
        store.create_call("s1", "room-x")
    assert rows(db, "SELECT count(*) FROM dashboard_calls")[0][0] == 0
    assert rows(db, "SELECT count(*) FROM dashboard_outbox")[0][0] == 0
    monkeypatch.setattr(DashboardStore, "_event", original)
    call = store.create_call("s1", "room-y")
    assert rows(db, "SELECT call_id, topic FROM dashboard_outbox") == [(call["call_id"], "call.created")]


@pytest.mark.parametrize("journal", ["delete", "wal"])
def test_admission_reserve_and_claim_are_atomic_across_processes(workdir, journal):
    # 5: limit 4 holds under contention; one pending room is claimed exactly once.
    admission_db = str(workdir / "admission.sqlite3")
    Admission(path=admission_db).connection().close()
    if journal == "wal":
        sqlite_config.enable_wal(admission_db)
    begin, out = CTX.Event(), CTX.Queue()
    procs = [start(workers.reserve_slot, admission_db, begin, out) for _ in range(8)]
    begin.set()
    results = [out.get(timeout=30) for _ in procs]
    for proc in procs:
        proc.join(10)
    granted = [lease for kind, lease in results if kind == "ok"]
    assert len(granted) == 4 and sum(kind == "full" for kind, _ in results) == 4
    admission = Admission(path=admission_db, limit=4)
    for lease in granted:
        admission.release(lease, "web")
    admission.reserve("pending_voice", 60, "room-1")
    begin, out = CTX.Event(), CTX.Queue()
    procs = [start(workers.claim_room, admission_db, "room-1", begin, out) for _ in range(4)]
    begin.set()
    claims = [out.get(timeout=30) for _ in procs]
    for proc in procs:
        proc.join(10)
    assert claims.count(True) == 1
    admission.release("room-1", "voice")
    assert rows(admission_db, "SELECT count(*) FROM admission")[0][0] == 0


def test_busy_timeout_waits_for_short_lock(workdir):
    # 6: a commit waits for a transient lock instead of failing.
    db, manager = make_db(workdir)
    ready = CTX.Event()
    holder = start(workers.hold_write_lock, db, 0.8, ready)
    assert ready.wait(10)
    started = time.perf_counter()
    result = manager.persist_turn(workers.booked_state("s1", 1, PHONE))
    assert time.perf_counter() - started >= 0.5
    assert result["booking_id"]
    holder.join(10)
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 1


def test_lock_beyond_timeout_fails_clearly_and_retry_succeeds(workdir, monkeypatch):
    # 7 + 9: explicit error, no partial data, later retry commits once.
    db, manager = make_db(workdir)
    monkeypatch.setattr("src.db.sqlite_manager.BOOKING_TIMEOUT_SECONDS", 0.3)
    ready = CTX.Event()
    holder = start(workers.hold_write_lock, db, 2.0, ready)
    assert ready.wait(10)
    with pytest.raises(PersistenceError, match="locked"):
        manager.persist_turn(workers.booked_state("s1", 1, PHONE))
    holder.join(10)
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 0
    assert rows(db, "SELECT count(*) FROM session_messages")[0][0] == 0
    first = manager.persist_turn(workers.booked_state("s1", 1, PHONE))["booking_id"]
    assert manager.persist_turn(workers.booked_state("s1", 1, PHONE))["booking_id"] == first
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 1


def test_failed_commit_rolls_back_whole_booking_then_retry_has_no_duplicate(workdir):
    # 8 + 9: failure on the last statement of the transaction leaves nothing behind.
    db, manager = make_db(workdir)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("CREATE TRIGGER fail_favorite BEFORE INSERT ON customer_favorites BEGIN SELECT RAISE(ABORT,'injected'); END")
    with pytest.raises(PersistenceError, match="injected"):
        manager.persist_turn(workers.booked_state("s1", 1, PHONE))
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 0
    assert rows(db, "SELECT count(*) FROM session_messages")[0][0] == 0
    assert rows(db, "SELECT count(*) FROM audit_trail")[0][0] == 0
    assert rows(db, "SELECT booking_status, total_trips FROM call_sessions JOIN customers ON phone=customer_phone") == [("collecting", 0)]
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("DROP TRIGGER fail_favorite")
    booking_id = manager.persist_turn(workers.booked_state("s1", 1, PHONE))["booking_id"]
    assert manager.persist_turn(workers.booked_state("s1", 1, PHONE))["booking_id"] == booking_id
    assert rows(db, "SELECT count(*), max(total_trips) FROM bookings JOIN customers ON phone=customer_phone") == [(1, 1)]


def test_backup_of_wal_database_includes_uncheckpointed_commits_and_restores(workdir):
    # 10 + 11: committed WAL frames are in the backup; restore is exact and standalone.
    db, manager = make_db(workdir)
    store = DashboardStore(db)
    keep_open = sqlite3.connect(db)  # keeps frames in -wal instead of a close-time checkpoint
    keep_open.execute("SELECT count(*) FROM sqlite_master").fetchone()  # must read the file to join the WAL (SQLite 3.46)
    manager.persist_turn(workers.booked_state("s1", 1, PHONE))
    store.create_call("s1", "room-1")
    assert Path(db + "-wal").stat().st_size > 0
    backup = workdir / "backup.sqlite3"
    backup_database(db, str(backup))
    keep_open.close()
    assert sqlite_config.journal_mode(backup) == "delete"
    assert not Path(str(backup) + "-wal").exists()
    verify_backup(backup)
    restored = workdir / "restored.sqlite3"
    backup_database(str(backup), str(restored))
    tables = ("bookings", "session_messages", "call_sessions", "dashboard_calls", "dashboard_outbox", "agent_requests")
    for table in tables:
        assert rows(str(restored), f"SELECT * FROM {table} ORDER BY 1") == rows(db, f"SELECT * FROM {table} ORDER BY 1")
    assert rows(str(restored), "SELECT count(*) FROM bookings")[0][0] == 1


@pytest.mark.parametrize("journal", ["delete", "wal"])
def test_killed_process_mid_transaction_leaves_no_partial_commit(workdir, journal):
    # 12: SIGKILL during a write transaction; the lock is released and nothing is visible.
    db, manager = make_db(workdir, journal=journal)
    ready = CTX.Event()
    victim = start(workers.die_mid_transaction, db, "s1", PHONE, ready)
    assert ready.wait(10)
    victim.kill()
    victim.join(10)
    assert rows(db, "PRAGMA integrity_check") == [("ok",)]
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 0
    assert rows(db, "SELECT count(*) FROM session_messages")[0][0] == 0
    started = time.perf_counter()
    assert manager.persist_turn(workers.booked_state("s1", 1, PHONE))["booking_id"]
    assert time.perf_counter() - started < 2
    assert rows(db, "SELECT count(*) FROM bookings")[0][0] == 1
