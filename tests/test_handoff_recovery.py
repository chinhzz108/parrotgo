"""PR-03: committed handoff intents survive worker loss and are queued exactly once."""

import asyncio
import json
import logging
import multiprocessing as mp
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import handoff_workers as workers
from src.cli.runner import SessionRunner
from src.config import settings
from src.db.dashboard_migrations import migrate_dashboard
from src.db.dashboard_store import DashboardConflict, DashboardStore
from src.db.sqlite_manager import SQLiteManager
from src.services import dashboard_transport, handoff_metrics
from src.services.admission import VOICE_TTL, Admission
from src.services.dashboard_transport import DemoTransport, lifecycle

ROOT = Path(__file__).resolve().parents[1]
CTX = mp.get_context("spawn")


@pytest.fixture
def env():
    root = ROOT / ".tmp" / "handoff-tests" / uuid.uuid4().hex
    root.mkdir(parents=True)
    db, admission_db = str(root / "bookings.sqlite3"), str(root / "admission.sqlite3")
    SQLiteManager(db_path=db)
    migrate_dashboard(db)
    later = [0.0]  # seconds added to the admission clock to expire a dead worker's lease
    admission = Admission(path=admission_db, clock=lambda: time.time() + later[0])
    store = DashboardStore(db)
    return SimpleNamespace(db=db, admission_db=admission_db, admission=admission, store=store, later=later,
                           alive=lambda room: admission.is_active(room, "voice") or admission.is_active(room, "pending_voice"))


def new_call(env):
    room = "room-" + uuid.uuid4().hex
    call = env.store.create_call(None, room)  # as at token time, before the worker attaches
    env.admission.reserve("pending_voice", 60, room)
    return call["call_id"], room


def run_worker(env, call_id, room, stop_after):
    ready, out = CTX.Event(), CTX.Queue()
    proc = CTX.Process(target=workers.worker_until, args=(env.db, env.admission_db, call_id, room, stop_after, ready, out))
    proc.start()
    assert ready.wait(60), "worker did not reach the crash point"
    session_id, status = out.get(timeout=10)
    assert status == "operator_required"
    proc.kill()  # SIGKILL: no shutdown callbacks, no lease release, no end_customer
    proc.join(10)
    return session_id


def commit_in_process(env, call_id):
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=env.db)
    runner.start_new_session()
    env.store.update_snapshot(call_id, runner.session_id, {"booking_status": "collecting"})
    runner.handle_turn(workers.HANDOFF_UTTERANCE)
    return runner


def request(env, call_id):
    with closing(sqlite3.connect(env.db)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM dashboard_requests WHERE call_id=?", (call_id,)).fetchone()
        return dict(row) if row else None


def topics(env, call_id):
    return [e["topic"] for e in env.store.events() if e["call_id"] == call_id]


def test_worker_killed_after_commit_before_enqueue_is_recovered(env):
    # 1 + 5: SIGKILL in window W1; the intent is recovered once the dead worker's lease lapses.
    call_id, room = new_call(env)
    session_id = run_worker(env, call_id, room, "commit")
    assert request(env, call_id) is None
    assert env.store.recover_handoffs(env.alive) == []  # lease still valid: a live worker would own it
    env.later[0] = VOICE_TTL + 1
    assert env.store.recover_handoffs(env.alive) == [call_id]
    req = request(env, call_id)
    assert req["status"] == "callback" and req["reason"] == "recovered:operator_requested"
    detail = env.store.detail(call_id)
    assert detail["lifecycle"] == "ended" and detail["booking_status"] == "operator_required"
    assert topics(env, call_id).count("handoff.recovered") == 1
    assert [c["call_id"] for c in env.store.list_calls("callback")] == [call_id]
    # worker restart / repeated ticks / a fresh process: no duplicate, no new event
    for _ in range(3):
        assert DashboardStore(env.db).recover_handoffs(env.alive) == []
    assert topics(env, call_id).count("handoff.recovered") == 1
    with closing(sqlite3.connect(env.db)) as conn:
        assert conn.execute("SELECT booking_status FROM call_sessions WHERE session_id=?", (session_id,)).fetchone()[0] == "operator_required"


def test_worker_killed_after_enqueue_before_redis_publish(env):
    # 2: the request is durable; the outbox is still pending and is published later; no recovery needed.
    call_id, room = new_call(env)
    run_worker(env, call_id, room, "enqueue")
    assert request(env, call_id)["status"] == "waiting"
    pending = [e for e in env.store.events(pending_only=True) if e["call_id"] == call_id and e["topic"] == "handoff.requested"]
    assert len(pending) == 1
    env.later[0] = VOICE_TTL + 1
    assert env.store.recover_handoffs(env.alive) == []
    assert request(env, call_id)["status"] == "waiting"


def test_handoff_enqueue_twice_and_reconcile_twice_are_single(env):
    # 3: duplicate enqueue is rejected; reconciliation never adds a second request.
    call_id, _ = new_call(env)
    commit_in_process(env, call_id)
    env.store.request_handoff(call_id, "operator_requested")
    with pytest.raises(DashboardConflict):
        env.store.request_handoff(call_id, "operator_requested")
    assert env.store.recover_handoffs(lambda room: False) == []
    assert topics(env, call_id).count("handoff.requested") == 1
    with closing(sqlite3.connect(env.db)) as conn:
        assert conn.execute("SELECT count(*) FROM dashboard_requests").fetchone()[0] == 1


def test_live_worker_keeps_ownership_and_finishes_announcement(env):
    # A worker that still holds its lease is never pre-empted (transfer announcement not cut).
    call_id, room = new_call(env)
    env.admission.claim_voice(room)
    commit_in_process(env, call_id)
    assert env.store.recover_handoffs(env.alive) == []
    assert env.store.detail(call_id)["lifecycle"] == "bot"
    env.store.request_handoff(call_id, "operator_requested")  # the worker's own enqueue
    assert request(env, call_id)["status"] == "waiting"


def test_customer_hangup_during_announcement_is_recovered(env):
    # W1b: graceful end_customer + lease release before the worker enqueued.
    call_id, room = new_call(env)
    env.admission.claim_voice(room)
    commit_in_process(env, call_id)
    env.store.end_customer(call_id)
    env.admission.release(room, "voice")
    assert env.store.recover_handoffs(env.alive) == [call_id]
    assert request(env, call_id)["status"] == "callback"


class FlakyTransport:
    def __init__(self):
        self.down, self.published = True, []

    async def publish(self, event):
        if self.down:
            raise ConnectionError("redis unavailable")
        self.published.append(event["event_id"])

    async def close(self):
        pass


def run_lifecycle(runtime, seconds):
    async def main():
        task = asyncio.create_task(lifecycle(runtime))
        await asyncio.sleep(seconds)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    asyncio.run(main())


def test_redis_outage_does_not_block_recovery_and_outbox_publishes_once(env):
    # 4: recovery and DB state progress while Redis is down; events publish exactly once afterwards.
    call_id, room = new_call(env)
    env.admission.claim_voice(room)
    commit_in_process(env, call_id)
    env.admission.release(room, "voice")
    transport = FlakyTransport()
    runtime = SimpleNamespace(dashboard=env.store, dashboard_demo=False, admission=env.admission,
                              dashboard_transport=transport, dashboard_transport_ok=True)
    run_lifecycle(runtime, 1.3)
    assert request(env, call_id)["status"] == "callback"
    assert runtime.dashboard_transport_ok is False and transport.published == []
    transport.down = False
    run_lifecycle(runtime, 1.3)
    recovered = [e["event_id"] for e in env.store.events() if e["topic"] == "handoff.recovered"]
    assert runtime.dashboard_transport_ok is True
    assert len(recovered) == 1 and transport.published.count(recovered[0]) == 1
    assert env.store.events(pending_only=True) == []


def test_operator_claim_before_reconciliation_is_untouched(env):
    # 6: a claimed request is never re-queued or reset.
    call_id, _ = new_call(env)
    commit_in_process(env, call_id)
    env.store.request_handoff(call_id, "operator_requested")
    token = env.store.claim(call_id, "op@example.test", "desk")
    assert env.store.recover_handoffs(lambda room: False) == []
    detail = env.store.detail(call_id)
    assert detail["lifecycle"] == "connecting" and detail["owner_email"] == "op@example.test"
    env.store.acknowledge_claim(call_id, "op@example.test", "desk", token)  # claim token still enforced
    with pytest.raises(DashboardConflict):
        env.store.acknowledge_claim(call_id, "op@example.test", "desk", "stale-token")


@pytest.mark.parametrize("final", ["canceled", "closed"])
def test_cancelled_or_closed_requests_are_not_revived(env, final):
    # 7
    call_id, _ = new_call(env)
    commit_in_process(env, call_id)
    env.store.request_handoff(call_id, "operator_requested")
    with closing(sqlite3.connect(env.db)) as conn, conn:
        conn.execute("UPDATE dashboard_requests SET status=? WHERE call_id=?", (final, call_id))
        conn.execute("UPDATE dashboard_calls SET lifecycle='ended' WHERE call_id=?", (call_id,))
    assert env.store.recover_handoffs(lambda room: False) == []
    assert request(env, call_id)["status"] == final


def test_booked_or_canceled_sessions_are_not_queued(env):
    # 8: a committed booking/terminal booking state wins over a stale handoff intent.
    booked, _ = new_call(env)
    runner = commit_in_process(env, booked)
    with closing(sqlite3.connect(env.db)) as conn, conn:
        conn.execute("INSERT INTO bookings(booking_id,session_id,customer_phone,customer_name,vehicle_type,pickup_time,slots_json,booking_revision,created_at)"
                     " SELECT 'b1',session_id,customer_phone,'x','oto_4_cho','t','{}',1,'t' FROM call_sessions WHERE session_id=?", (runner.session_id,))
    canceled, _ = new_call(env)
    commit_in_process(env, canceled)
    with closing(sqlite3.connect(env.db)) as conn, conn:
        conn.execute("UPDATE dashboard_calls SET booking_status='canceled' WHERE call_id=?", (canceled,))
    assert env.store.recover_handoffs(lambda room: False) == []
    assert request(env, booked) is None and request(env, canceled) is None


def test_stale_generation_is_not_queued(env):
    # 9: the request was resumed by a newer session; only that generation may hand off.
    call_id, _ = new_call(env)
    runner = commit_in_process(env, call_id)
    newer = SQLiteManager(db_path=env.db)
    newer.start_session("newer", "0900000001", "Khách thử", None, "Asia/Ho_Chi_Minh", "2026-10-16T02:00:00+07:00")
    with closing(sqlite3.connect(env.db)) as conn, conn:
        request_id = conn.execute("SELECT request_id FROM agent_request_sessions WHERE session_id=?", (runner.session_id,)).fetchone()[0]
        conn.execute("UPDATE agent_requests SET owner_session_id='newer', generation=generation+1 WHERE request_id=?", (request_id,))
    assert env.store.recover_handoffs(lambda room: False) == []
    assert request(env, call_id) is None


def test_two_processes_reconciling_queue_once(env):
    # 10
    call_ids = []
    for _ in range(3):
        call_id, _ = new_call(env)
        commit_in_process(env, call_id)
        call_ids.append(call_id)
    start, out = CTX.Event(), CTX.Queue()
    procs = [CTX.Process(target=workers.recover_once, args=(env.db, env.admission_db, start, out)) for _ in range(4)]
    for proc in procs:
        proc.start()
    start.set()
    results = [out.get(timeout=60) for _ in procs]
    for proc in procs:
        proc.join(10)
    recovered = [call_id for result in results for call_id in result]
    assert sorted(recovered) == sorted(call_ids)
    for call_id in call_ids:
        assert topics(env, call_id).count("handoff.recovered") == 1


def test_transaction_failure_rolls_back_and_retries_next_tick(env, monkeypatch):
    # 11: failure inside the recovery transaction leaves no partial request; the next tick succeeds.
    call_id, room = new_call(env)
    commit_in_process(env, call_id)
    env.admission.release(room, "pending_voice")  # worker gone
    original, before = DashboardStore._event, handoff_metrics.snapshot()["handoff_recovery_failed"]

    def fail(self, conn, call_id, topic, payload):
        original(self, conn, call_id, topic, payload)
        raise sqlite3.OperationalError("injected")

    monkeypatch.setattr(DashboardStore, "_event", fail)
    runtime = SimpleNamespace(dashboard=env.store, admission=env.admission)
    assert dashboard_transport.recover_handoffs(runtime) == []
    assert request(env, call_id) is None and "handoff.recovered" not in topics(env, call_id)
    assert env.store.detail(call_id)["lifecycle"] == "bot"
    assert handoff_metrics.snapshot()["handoff_recovery_failed"] == before + 1
    monkeypatch.setattr(DashboardStore, "_event", original)
    assert dashboard_transport.recover_handoffs(runtime) == [call_id]


def test_failed_turn_commit_creates_no_intent(env):
    # Invariant D: persistence failure never becomes a handoff.
    call_id, _ = new_call(env)
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=env.db)
    runner.start_new_session()
    env.store.update_snapshot(call_id, runner.session_id, {"booking_status": "collecting"})
    with closing(sqlite3.connect(env.db)) as conn, conn:
        conn.execute("CREATE TRIGGER fail_turn BEFORE INSERT ON session_messages BEGIN SELECT RAISE(ABORT,'injected'); END")
    runner.handle_turn(workers.HANDOFF_UTTERANCE)
    assert runner.voice_snapshot()["booking_status"] != "operator_required"
    assert env.store.recover_handoffs(lambda room: False) == []
    assert env.store.handoff_backlog()["handoff_unqueued_intents"] == 0


def test_dashboard_reload_after_sse_loss_sees_recovered_handoff(env, monkeypatch):
    # 12: the dashboard reads SQLite; a missed SSE stream does not hide the recovered request.
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    for name, value in {"DASHBOARD_MODE": "live", "DASHBOARD_ALLOWED_EMAILS": "operator@example.test",
                        "DASHBOARD_ORIGIN": "http://testserver", "CUSTOMER_ORIGIN": "http://testserver"}.items():
        monkeypatch.setattr(settings, name, value)
    cursor = env.store.event_cursor()
    call_id, room = new_call(env)
    env.admission.claim_voice(room)
    commit_in_process(env, call_id)
    env.admission.release(room, "voice")
    env.store.recover_handoffs(env.alive)  # happened while the operator's SSE was disconnected
    runtime = WebRuntime(dashboard_store=env.store, dashboard_transport=DemoTransport(), admission_store=Mock())
    secret, _ = runtime.dashboard_auth.create_session("operator@example.test")
    with TestClient(create_app(runtime)) as client:
        client.cookies.set("parrotgo_operator", secret)
        rows = client.get("/api/dashboard/calls", params={"tab": "callback"}).json()
        listed = rows["calls"] if isinstance(rows, dict) else rows
        assert [c["call_id"] for c in listed] == [call_id]
        assert listed[0]["request_status"] == "callback" and "0900000001" not in json.dumps(
            [e for e in env.store.events(after_sequence=cursor) if e["topic"] == "handoff.recovered"])
        readiness = client.get("/api/dashboard/readiness").json()["handoff"]
        assert readiness["handoff_unqueued_intents"] == 0 and readiness["handoff_recovered"] >= 1


def test_metrics_and_backlog_without_customer_data(env, caplog):
    caplog.set_level(logging.INFO, logger="parrotgo.handoff")
    call_id, room = new_call(env)
    env.admission.claim_voice(room)
    before = handoff_metrics.snapshot()
    commit_in_process(env, call_id)
    backlog = env.store.handoff_backlog()
    assert backlog["handoff_unqueued_intents"] == 1 and backlog["handoff_unqueued_oldest_age_s"] is not None
    env.store.request_handoff(call_id, "operator_requested")
    after = handoff_metrics.snapshot()
    assert after["handoff_intent_persisted"] == before["handoff_intent_persisted"] + 1
    assert after["handoff_queued"] == before["handoff_queued"] + 1
    backlog = env.store.handoff_backlog()
    assert backlog["handoff_unqueued_intents"] == 0 and backlog["handoff_waiting"] == 1
    text = caplog.text
    assert "0900000001" not in text and "Khách" not in text and workers.HANDOFF_UTTERANCE not in text
