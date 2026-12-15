"""Spawn-safe worker stand-ins that mirror livekit_agent's handoff steps up to a crash point."""

import time

HANDOFF_UTTERANCE = "cho tôi gặp tổng đài viên"


def worker_until(db, admission_db, call_id, room, stop_after, ready, out):
    """Claim the room lease, run the real runner to commit operator_required, then hang.

    stop_after='commit'  -> die before request_handoff (window W1)
    stop_after='enqueue' -> request_handoff committed, outbox not yet published (window W3)
    """
    from src.cli.runner import SessionRunner
    from src.db.dashboard_store import DashboardStore
    from src.services.admission import Admission
    assert Admission(path=admission_db).claim_voice(room)
    store = DashboardStore(db)
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=db)
    runner.start_new_session()
    store.update_snapshot(call_id, runner.session_id, {"booking_status": "collecting"})
    runner.handle_turn(HANDOFF_UTTERANCE)
    state = runner.voice_snapshot()
    if stop_after == "enqueue":
        store.request_handoff(call_id, state.get("handoff_reason") or "operator_requested")
    out.put((runner.session_id, state["booking_status"]))
    ready.set()
    time.sleep(120)  # still reading the transfer announcement when killed


def recover_once(db, admission_db, start, out):
    from src.db.dashboard_store import DashboardStore
    store = DashboardStore(db)
    start.wait(10)
    out.put(store.recover_handoffs(lambda room: False))
