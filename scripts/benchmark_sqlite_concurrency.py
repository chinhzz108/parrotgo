"""Offline multi-process SQLite benchmark for booking, dashboard outbox and admission.

Uses only throwaway databases under .tmp/sqlite-bench/. Never point it at a
runtime database. Results on a developer machine are not VPS capacity evidence.

    python scripts/benchmark_sqlite_concurrency.py --journal delete --label before
    python scripts/benchmark_sqlite_concurrency.py --journal wal --label after
"""

import argparse
import json
import multiprocessing as mp
import os
import sqlite3
import statistics
import sys
import time
import uuid
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PARROTGO_DISABLE_DOTENV", "1")
os.environ.setdefault("LLM_MODE", "mock")
os.environ.setdefault("MAP_MODE", "mock")
os.environ.setdefault("RAG_ENABLED", "false")


def booked_state(session_id, turn_index, phone, booked):
    return {
        "session_id": session_id, "turn_index": turn_index, "customer_phone": phone,
        "customer_name": "Bench", "user_current_input": f"turn {turn_index}",
        "final_response_text": f"reply {turn_index}", "turn_received_at": "2026-10-16T02:00:00+07:00",
        "intents": ["provide_info"], "last_bot_action": {"action_type": "inform_success" if booked else "ask_slot"},
        "booking_status": "booked" if booked else "collecting", "is_terminal": booked,
        "booking_revision": turn_index, "timezone": "Asia/Ho_Chi_Minh",
        "booking_slots": {
            "vehicle_type": {"value": "oto_4_cho"}, "pickup_time": {"value": "2026-10-16T03:00:00+07:00"},
            "destination": {"raw": "Bench destination", "formatted": "Bench destination"},
        },
    }


def _setup(db, journal):
    from src.db.sqlite_manager import SQLiteManager
    from src.db.dashboard_migrations import migrate_dashboard
    SQLiteManager(db_path=str(db))
    migrate_dashboard(str(db))
    with closing(sqlite3.connect(str(db))) as conn:
        mode = conn.execute(f"PRAGMA journal_mode={journal}").fetchone()[0]
    return mode


def _locked(error):
    return "locked" in str(error).lower() or "busy" in str(error).lower()


def session_worker(db, admission_db, turns, readers_stop, out, worker):
    """One simulated call: admission lease, session, turns, dashboard snapshot/outbox, booking."""
    from src.db.sqlite_manager import SQLiteManager, PersistenceError
    from src.db.dashboard_store import DashboardStore
    from src.services.admission import Admission, CapacityFull
    result = {"latencies": [], "ok": 0, "failed": 0, "locked": 0, "capacity_full": 0, "sessions": [], "calls": []}
    manager, store = SQLiteManager(db_path=str(db)), DashboardStore(str(db))
    admission = Admission(path=str(admission_db), limit=4)
    lease = None
    try:
        lease = admission.reserve("web", 60)
    except CapacityFull:
        result["capacity_full"] += 1
    except sqlite3.OperationalError as error:
        result["locked"] += _locked(error)
    session_id, phone = f"bench-{worker}-{uuid.uuid4().hex[:8]}", f"09{worker:08d}"
    try:
        manager.start_session(session_id, phone, "Bench", None, "Asia/Ho_Chi_Minh", "2026-10-16T02:00:00+07:00")
        call = store.create_call(session_id, "room-" + session_id)
        result["sessions"].append(session_id)
        result["calls"].append(call["call_id"])
    except Exception as error:  # noqa: BLE001 - counted, not hidden
        result["failed"] += 1
        result["locked"] += _locked(error)
        out.put(result)
        return
    for turn in range(1, turns + 1):
        started = time.perf_counter()
        try:
            manager.persist_turn(booked_state(session_id, turn, phone, turn == turns))
            store.update_snapshot(call["call_id"], session_id, {"turn": turn})
            if lease:
                admission.renew(lease, "web", 60)
            result["ok"] += 1
        except (PersistenceError, sqlite3.Error) as error:
            result["failed"] += 1
            result["locked"] += _locked(error)
        result["latencies"].append((time.perf_counter() - started) * 1000)
    if lease:
        admission.release(lease, "web")
    out.put(result)


def reader_worker(db, stop, out):
    from src.db.dashboard_store import DashboardStore
    store = DashboardStore(str(db))
    result = {"latencies": [], "ok": 0, "failed": 0, "locked": 0}
    while not stop.is_set():
        started = time.perf_counter()
        try:
            store.list_calls("history", limit=20)
            with closing(sqlite3.connect(str(db), timeout=5)) as conn:
                conn.execute("SELECT count(*) FROM bookings").fetchone()
            result["ok"] += 1
        except sqlite3.Error as error:
            result["failed"] += 1
            result["locked"] += _locked(error)
        result["latencies"].append((time.perf_counter() - started) * 1000)
    out.put(result)


def same_booking_worker(db, session_id, phone, out):
    from src.db.sqlite_manager import SQLiteManager, PersistenceError
    try:
        out.put(SQLiteManager(db_path=str(db)).persist_turn(booked_state(session_id, 1, phone, True))["booking_id"])
    except (PersistenceError, sqlite3.Error) as error:
        text = str(error).lower()
        out.put("error:" + ("unique" if "unique" in text else "locked" if _locked(error) else "other"))


def _pct(values, p):
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))], 2)


def run_scenario(name, root, journal, writers, readers, turns):
    db, admission_db = root / f"{name}.sqlite3", root / f"{name}-admission.sqlite3"
    mode = _setup(db, journal)
    if journal == "wal":
        with closing(sqlite3.connect(str(admission_db))) as conn:
            conn.execute("PRAGMA journal_mode=wal")
    ctx = mp.get_context("spawn")
    out, stop = ctx.Queue(), ctx.Event()
    reader_procs = [ctx.Process(target=reader_worker, args=(db, stop, out)) for _ in range(readers)]
    writer_procs = [ctx.Process(target=session_worker, args=(db, admission_db, turns, stop, out, i)) for i in range(writers)]
    for proc in reader_procs + writer_procs:
        proc.start()
    writer_results = [out.get(timeout=300) for _ in writer_procs]
    stop.set()
    reader_results = [out.get(timeout=60) for _ in reader_procs]
    for proc in reader_procs + writer_procs:
        proc.join(30)
    w_lat = [v for r in writer_results for v in r["latencies"]]
    r_lat = [v for r in reader_results for v in r["latencies"]]
    with closing(sqlite3.connect(str(db))) as conn:
        duplicate = conn.execute("SELECT count(*) FROM (SELECT session_id FROM bookings GROUP BY session_id HAVING count(*)>1)").fetchone()[0]
        bookings = conn.execute("SELECT count(*) FROM bookings").fetchone()[0]
        booked_sessions = conn.execute("SELECT count(*) FROM call_sessions WHERE booking_status='booked'").fetchone()[0]
        calls = conn.execute("SELECT count(*) FROM dashboard_calls").fetchone()[0]
        created_events = conn.execute("SELECT count(*) FROM dashboard_outbox WHERE topic='call.created'").fetchone()[0]
        orphan_events = conn.execute("SELECT count(*) FROM dashboard_outbox o LEFT JOIN dashboard_calls c USING(call_id) WHERE c.call_id IS NULL").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    with closing(sqlite3.connect(str(admission_db))) as conn:
        leftover = conn.execute("SELECT count(*) FROM admission").fetchone()[0]
    capacity_full = sum(r["capacity_full"] for r in writer_results)
    return {
        "scenario": name, "journal_mode": mode, "writers": writers, "readers": readers, "turns_per_writer": turns,
        "write_p50_ms": _pct(w_lat, 50), "write_p95_ms": _pct(w_lat, 95), "write_max_ms": _pct(w_lat, 100),
        "read_p50_ms": _pct(r_lat, 50), "read_p95_ms": _pct(r_lat, 95), "reads": len(r_lat),
        "commits_ok": sum(r["ok"] for r in writer_results), "commits_failed": sum(r["failed"] for r in writer_results),
        "lock_errors": sum(r["locked"] for r in writer_results + reader_results),
        "reader_failures": sum(r["failed"] for r in reader_results),
        "bookings": bookings, "booked_sessions": booked_sessions, "duplicate_bookings": duplicate,
        "outbox_consistent": calls == created_events and orphan_events == 0,
        "admission_capacity_full": capacity_full,
        # Every granted lease was released; CapacityFull is the expected refusal above limit 4.
        "admission_consistent": leftover == 0 and (writers > 4 or capacity_full == 0),
        "integrity": integrity,
    }


def run_same_booking(root, journal, contenders=2, rounds=20):
    db = root / "same-booking.sqlite3"
    _setup(db, journal)
    from src.db.sqlite_manager import SQLiteManager
    manager = SQLiteManager(db_path=str(db))
    ctx = mp.get_context("spawn")
    outcomes = {"rounds": rounds, "contenders": contenders, "single_booking_rounds": 0, "errors": 0, "error_kinds": {}}
    for index in range(rounds):
        session_id, phone = f"same-{index}", f"0911{index:06d}"
        manager.start_session(session_id, phone, "Bench", None, "Asia/Ho_Chi_Minh", "2026-10-16T02:00:00+07:00")
        out = ctx.Queue()
        procs = [ctx.Process(target=same_booking_worker, args=(db, session_id, phone, out)) for _ in range(contenders)]
        for proc in procs:
            proc.start()
        results = [out.get(timeout=60) for _ in procs]
        for proc in procs:
            proc.join(30)
        for r in results:
            if str(r).startswith("error:"):
                outcomes["errors"] += 1
                outcomes["error_kinds"][r[6:]] = outcomes["error_kinds"].get(r[6:], 0) + 1
        with closing(sqlite3.connect(str(db))) as conn:
            count = conn.execute("SELECT count(*) FROM bookings WHERE session_id=?", (session_id,)).fetchone()[0]
        ids = {r for r in results if not str(r).startswith("error:")}
        outcomes["single_booking_rounds"] += count == 1 and len(ids) <= 1
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", choices=["delete", "wal"], required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--turns", type=int, default=20)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    root = ROOT / ".tmp" / "sqlite-bench" / f"{args.label}-{args.journal}-{uuid.uuid4().hex[:6]}"
    root.mkdir(parents=True)
    scenarios = [("1w_4r", 1, 4), ("2w", 2, 0), ("4_sessions", 4, 2), ("10_writers", 10, 2)]
    report = {"label": args.label, "journal": args.journal, "sqlite_version": sqlite3.sqlite_version,
              "python": sys.version.split()[0], "platform": sys.platform, "turns": args.turns,
              "scenarios": [run_scenario(name, root, args.journal, w, r, args.turns) for name, w, r in scenarios],
              "same_booking": run_same_booking(root, args.journal)}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
