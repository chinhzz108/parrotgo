"""PR-04: operator booking edits win over AI checkpoints on resume and on late commits."""

import copy
import json
import sqlite3
import threading
import time
import uuid
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.cli.runner import SessionRunner
from src.core.state import create_initial_state
from src.db.dashboard_migrations import migrate_dashboard
from src.db.dashboard_store import DashboardConflict, DashboardStore
from src.db.sqlite_manager import PersistenceError, SQLiteManager
from src.services.dashboard_booking import DashboardBooking

ROOT = Path(__file__).resolve().parents[1]
PHONE, NAME, OPERATOR, DEVICE = "0900000001", "Khách thử", "op@example.test", "desk"
STAMP = "2026-10-16T02:00:00+07:00"


def address(text):
    return {"raw": text, "formatted": text, "status": "confirmed", "lat": 21.0, "lng": 105.8}


def trip(pickup="Hồ Gươm, Hà Nội", destination="Bệnh viện E, Hà Nội", time_value="2026-10-16T09:00:00+07:00", vehicle="oto_4_cho"):
    return {"pickup": address(pickup), "destination": address(destination), "vehicle_type": {"value": vehicle, "status": "confirmed"},
            "pickup_time": {"value": time_value, "status": "confirmed"}, "passengers": {"value": 1, "status": "confirmed"}}


@pytest.fixture
def env():
    root = ROOT / ".tmp" / "checkpoint-tests" / uuid.uuid4().hex
    root.mkdir(parents=True)
    db = str(root / "bookings.sqlite3")
    SQLiteManager(db_path=db)
    migrate_dashboard(db)
    store = DashboardStore(db)
    return SimpleNamespace(db=db, store=store, booking=DashboardBooking(store))


def ai_session(env, session_id, slots=None, status="collecting", turn=1, account=None):
    """An AI session whose last committed turn is `status` with the given slots."""
    manager = SQLiteManager(db_path=env.db)
    manager.account_id = account
    manager.start_session(session_id, PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    state = create_initial_state(session_id, PHONE, NAME, STAMP)
    if slots:
        state["booking_slots"].update(copy.deepcopy(slots))
    state.update(turn_index=turn, user_current_input="synthetic", final_response_text="synthetic",
                 booking_status=status, is_terminal=status in {"booked", "operator_required"}, booking_revision=3)
    result = manager.persist_turn(state)
    state["booking_id"] = result["booking_id"]
    return manager, state


def take_over(env, session_id):
    call_id = env.store.create_call(session_id, "room-" + session_id)["call_id"]
    env.store.request_handoff(call_id, "customer_requested")  # UI button: no graph commit
    token = env.store.claim(call_id, OPERATOR, DEVICE)
    env.store.acknowledge_claim(call_id, OPERATOR, DEVICE, token)
    return call_id, token


def operator(env, call_id, token, action, slots=None, reason="khách đổi ý"):
    revision = env.store.detail(call_id)["draft"]["revision"] if "draft" in env.store.detail(call_id) else 0
    validated = (PHONE, NAME, slots, STAMP) if slots else None
    return env.booking.commit(call_id, OPERATOR, DEVICE, token, action, {}, revision,
                              "" if action == "confirm" else reason, validated=validated)


def rows(env, sql, *args):
    with closing(sqlite3.connect(env.db)) as conn:
        return conn.execute(sql, args).fetchall()


def resume_and_book(env, old_session, new_session):
    """Customer continues the old request in a new call and the AI completes a booking."""
    manager = SQLiteManager(db_path=env.db)
    manager.start_session(new_session, PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    if not manager.resumable_request(authorized_session_id=old_session):
        raise PersistenceError("no resume offer")
    offer = manager.resumable_request(authorized_session_id=old_session)
    restored = manager.resume_request(offer["request_id"], new_session, authorized_session_id=old_session)
    restored.update(session_id=new_session, turn_index=1, booking_status="booked", is_terminal=True,
                    user_current_input="đúng rồi", final_response_text="đã đặt", booking_id=None)
    restored["booking_slots"].update(trip())
    return manager.persist_turn(restored)


# 1-4 + 15: operator edits each field; a stale checkpoint never resumes or books again.
@pytest.mark.parametrize("field,value", [
    ("pickup", address("Văn Miếu, Hà Nội")),
    ("destination", address("Sân bay Nội Bài")),
    ("pickup_time", {"value": "2026-10-16T11:30:00+07:00", "status": "confirmed"}),
    ("vehicle_type", {"value": "oto_7_cho", "status": "confirmed"}),
])
def test_operator_modify_wins_over_resume(env, field, value):
    _, ai = ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    edited = trip()
    edited[field] = value
    result = operator(env, call_id, token, "modify", edited)
    assert result["revision"] == 2
    with pytest.raises(PersistenceError):
        resume_and_book(env, "s1", "s2")
    assert rows(env, "SELECT count(*) FROM bookings") == [(1,)]
    slots = json.loads(rows(env, "SELECT slots_json FROM bookings")[0][0])
    assert slots[field]["value" if "value" in value and field in ("pickup_time", "vehicle_type") else "formatted"] == \
        value.get("value", value.get("formatted"))


def test_operator_confirm_alone_blocks_duplicate_booking_on_resume(env):
    # Root cause: customer UI handoff leaves the checkpoint `collecting`; resume booked a second trip.
    ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    assert SQLiteManager(db_path=env.db).resumable_request(authorized_session_id="s1") is None
    with pytest.raises(PersistenceError):
        resume_and_book(env, "s1", "s2")
    assert rows(env, "SELECT count(*) FROM bookings") == [(1,)]


def test_operator_cancel_is_never_rebooked_by_checkpoint(env):
    # 5 + C6
    ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    operator(env, call_id, token, "cancel")
    with pytest.raises(PersistenceError):
        resume_and_book(env, "s1", "s2")
    assert rows(env, "SELECT status FROM bookings") == [("canceled",)]


def test_untouched_ai_booking_still_resumes_without_rebooking(env):
    # Compatibility: no operator action → existing resume of a committed AI booking is unchanged.
    _, ai = ai_session(env, "s1", slots=trip(), status="booked")
    manager = SQLiteManager(db_path=env.db)
    manager.start_session("s2", PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    offer = manager.resumable_request(authorized_session_id="s1")
    restored = manager.resume_request(offer["request_id"], "s2", authorized_session_id="s1")
    assert restored["is_terminal"] and restored["booking_id"] == ai["booking_id"]
    assert rows(env, "SELECT count(*) FROM bookings") == [(1,)]


def prepared_runner(env):
    runner = SessionRunner(phone=PHONE, name=NAME, db_path=env.db)
    runner.start_new_session()
    runner.handle_turn("Đón tôi ở Hồ Gươm")
    turn = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn("đi Bệnh viện E", turn)
    assert prepared is not None
    return runner, prepared


def test_operator_edit_fences_prepared_voice_turn(env):
    # 7 + C3: even without the worker's invalidate (worst case), the late commit cannot write.
    runner, prepared = prepared_runner(env)
    prepared.state.update(booking_status="booking_pending")
    prepared.state["booking_slots"].update(trip())
    call_id, token = take_over(env, runner.session_id)
    operator(env, call_id, token, "confirm", trip(pickup="Văn Miếu, Hà Nội"))
    reply = runner.commit_voice_turn(prepared)
    assert "chưa lưu được" in reply
    assert rows(env, "SELECT count(*), json_extract(slots_json,'$.pickup.formatted') FROM bookings") == [(1, "Văn Miếu, Hà Nội")]
    assert runner.voice_snapshot()["booking_status"] != "booked"


def test_operator_edit_while_bot_speaking_blocks_next_bot_commit(env):
    # 6: the bot already committed and is playing audio; its next commit is fenced by generation.
    runner = SessionRunner(phone=PHONE, name=NAME, db_path=env.db)
    runner.start_new_session()
    runner.handle_turn("Đón tôi ở Hồ Gươm")  # committed; TTS of this reply would be playing now
    call_id, token = take_over(env, runner.session_id)
    operator(env, call_id, token, "confirm", trip())
    reply = runner.handle_turn("đi Bệnh viện E")
    assert "chưa lưu được" in reply
    assert rows(env, "SELECT count(*) FROM session_messages WHERE session_id=?", runner.session_id) == [(1,)]
    assert rows(env, "SELECT count(*) FROM bookings") == [(1,)]


class PauseAt:
    """Pause a connection's statement stream at `marker` while it holds its write lock."""

    def __init__(self, marker):
        self.marker, self.reached, self.release = marker, threading.Event(), threading.Event()

    def install(self, conn):
        def trace(sql):
            if self.marker in sql and not self.reached.is_set():
                self.reached.set()
                self.release.wait(10)
        conn.set_trace_callback(trace)
        return conn


def test_race_ai_commit_holds_lock_then_operator_confirm_conflicts(env, monkeypatch):
    # 8a: fault injection inside the AI booking transaction (after BEGIN IMMEDIATE, at INSERT bookings).
    manager, ai = ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    pause = PauseAt("INSERT INTO bookings")
    original = SQLiteManager.get_connection
    monkeypatch.setattr(SQLiteManager, "get_connection", lambda self: pause.install(original(self)))
    booked = dict(ai, turn_index=2, booking_status="booked", is_terminal=True, user_current_input="đúng", booking_id=None)
    result = {}
    worker = threading.Thread(target=lambda: result.update(ai=manager.persist_turn(booked)))
    worker.start()
    assert pause.reached.wait(10)
    monkeypatch.setattr(SQLiteManager, "get_connection", original)
    outcome = {}

    def operator_confirm():
        try:
            outcome["op"] = operator(env, call_id, token, "confirm", trip(pickup="Văn Miếu, Hà Nội"))
        except DashboardConflict as error:
            outcome["op"] = error
    op = threading.Thread(target=operator_confirm)
    op.start()
    time.sleep(0.3)  # operator is now blocked on the AI's write lock
    assert "op" not in outcome
    pause.release.set()
    worker.join(10)
    op.join(15)
    assert result["ai"]["booking_id"] and isinstance(outcome["op"], DashboardConflict)
    assert rows(env, "SELECT count(*) FROM bookings") == [(1,)]


def test_race_operator_holds_lock_then_ai_commit_is_superseded(env, monkeypatch):
    # 8b: fault injection inside the operator transaction; the waiting AI commit is fenced afterwards.
    manager, ai = ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    pause = PauseAt("INSERT INTO dashboard_booking_audit")
    original = DashboardStore._connection

    from contextlib import contextmanager

    @contextmanager
    def paused(self, *, write=False):
        with original(self, write=write) as conn:
            if write:
                pause.install(conn)
            yield conn
    monkeypatch.setattr(DashboardStore, "_connection", paused)
    op = threading.Thread(target=lambda: operator(env, call_id, token, "confirm", trip(pickup="Văn Miếu, Hà Nội")))
    op.start()
    assert pause.reached.wait(10)
    booked = dict(ai, turn_index=2, booking_status="booked", is_terminal=True, user_current_input="đúng", booking_id=None)
    errors = []
    worker = threading.Thread(target=lambda: errors.append(pytest.raises(PersistenceError, manager.persist_turn, booked)))
    worker.start()
    time.sleep(0.3)
    pause.release.set()
    op.join(10)
    worker.join(15)
    assert errors and "superseded" in str(errors[0].value)
    assert rows(env, "SELECT count(*), json_extract(slots_json,'$.pickup.formatted') FROM bookings") == [(1, "Văn Miếu, Hà Nội")]


def test_two_operators_cannot_edit_same_booking(env):
    # 9 + 18 + C8
    ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    with pytest.raises(DashboardConflict):
        env.booking.commit(call_id, "other@example.test", "laptop", "forged", "modify", {}, 0, "x", validated=(PHONE, NAME, trip(), STAMP))
    with pytest.raises(DashboardConflict, match="revision"):
        env.booking.commit(call_id, OPERATOR, DEVICE, token, "modify", {}, 99, "x", validated=(PHONE, NAME, trip(), STAMP))
    assert rows(env, "SELECT booking_revision FROM bookings") == [(1,)]


def test_resume_after_worker_restart_and_generation_bump(env):
    # 10 + 11: the old worker's runner is fenced; the stale checkpoint is not offered.
    old, ai = ai_session(env, "s1", slots=trip(), status="collecting")
    generation = rows(env, "SELECT generation FROM agent_requests")[0][0]
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    assert rows(env, "SELECT generation FROM agent_requests")[0][0] == generation + 1
    with pytest.raises(PersistenceError, match="superseded"):
        old.persist_turn(dict(ai, turn_index=2, user_current_input="tiếp"))
    restarted = SQLiteManager(db_path=env.db)  # fresh process after restart
    restarted.start_session("s3", PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    assert restarted.resumable_request(authorized_session_id="s1") is None


def test_resume_after_recovered_handoff_does_not_revive_or_duplicate(env):
    # 12 + 13 + C7: PR-03 recovered the handoff; resume neither re-queues nor reopens it.
    runner = SessionRunner(phone=PHONE, name=NAME, db_path=env.db)
    runner.start_new_session()
    call_id = env.store.create_call(runner.session_id, "room-x")["call_id"]
    runner.handle_turn("cho tôi gặp tổng đài viên")
    assert env.store.recover_handoffs(lambda room: False) == [call_id]
    env.store.close_request(call_id)
    manager = SQLiteManager(db_path=env.db)
    manager.start_session("s2", PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    offer = manager.resumable_request(authorized_session_id=runner.session_id)
    if offer:
        restored = manager.resume_request(offer["request_id"], "s2", authorized_session_id=runner.session_id)
        assert restored["is_terminal"] and restored["booking_status"] == "operator_required"
    assert env.store.recover_handoffs(lambda room: False) == []
    assert rows(env, "SELECT status FROM dashboard_requests") == [("closed",)]
    assert rows(env, "SELECT count(*) FROM bookings") == [(0,)]


def test_operator_edit_transaction_failure_changes_nothing(env, monkeypatch):
    # 14
    ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    before = rows(env, "SELECT slots_json, booking_revision, status FROM bookings"), rows(env, "SELECT generation FROM agent_requests")
    original = DashboardStore._event

    def fail(self, conn, call, topic, payload):
        original(self, conn, call, topic, payload)
        raise sqlite3.OperationalError("injected")
    monkeypatch.setattr(DashboardStore, "_event", fail)
    with pytest.raises(sqlite3.OperationalError):
        operator(env, call_id, token, "modify", trip(pickup="Văn Miếu, Hà Nội"))
    assert (rows(env, "SELECT slots_json, booking_revision, status FROM bookings"), rows(env, "SELECT generation FROM agent_requests")) == before
    assert rows(env, "SELECT count(*) FROM dashboard_booking_audit") == [(1,)]


def test_dashboard_disabled_database_keeps_legacy_behaviour(tmp_path):
    # 16: no dashboard migration → no agent_requests; persistence and booking work as before.
    db = str(Path(ROOT / ".tmp" / "checkpoint-tests" / uuid.uuid4().hex / "legacy.sqlite3"))
    Path(db).parent.mkdir(parents=True)
    manager = SQLiteManager(db_path=db)
    manager.start_session("s1", PHONE, NAME, None, "Asia/Ho_Chi_Minh", STAMP)
    assert manager.request_id is None and manager.resumable_request(authorized_session_id="s1") is None
    state = create_initial_state("s1", PHONE, NAME, STAMP)
    state["booking_slots"].update(trip())
    state.update(turn_index=1, user_current_input="x", final_response_text="y", booking_status="booked", is_terminal=True)
    assert manager.persist_turn(state)["booking_id"]
    assert manager.persist_turn(state)["booking_id"]  # idempotent replay
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT count(*) FROM bookings").fetchone() == (1,)


def test_outbox_order_and_audit_carry_request_revision(env):
    # 17 + C9
    ai_session(env, "s1", slots=trip(), status="collecting")
    call_id, token = take_over(env, "s1")
    operator(env, call_id, token, "confirm", trip())
    operator(env, call_id, token, "modify", trip(pickup="Văn Miếu, Hà Nội"))
    operator(env, call_id, token, "cancel")
    events = [e for e in env.store.events() if e["call_id"] == call_id]
    assert [e["topic"] for e in events] == ["call.created", "handoff.requested", "handoff.claimed", "handoff.active",
                                            "booking.confirm", "booking.modify", "booking.cancel"]
    assert [e["sequence"] for e in events] == sorted(e["sequence"] for e in events)
    payloads = [json.loads(e["payload_json"]) if isinstance(e.get("payload_json"), str) else e.get("payload", {}) for e in events[4:]]
    request_id = rows(env, "SELECT request_id FROM agent_requests")[0][0]
    assert [p["revision"] for p in payloads] == [1, 2, 3]
    assert {p["request_id"] for p in payloads} == {request_id}
    audit = rows(env, "SELECT action, actor_email, reason, created_at FROM dashboard_booking_audit ORDER BY id")
    assert [a[0] for a in audit] == ["confirm", "modify", "cancel"] and all(a[1] == OPERATOR and a[3] for a in audit)
