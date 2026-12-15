"""Child-process entry points for SQLite concurrency tests (spawn-safe, importable)."""

import sqlite3
import time


def booked_state(session_id, turn_index, phone, booked=True):
    return {
        "session_id": session_id, "turn_index": turn_index, "customer_phone": phone,
        "customer_name": "Khách thử", "user_current_input": f"lượt {turn_index}",
        "final_response_text": f"đáp {turn_index}", "turn_received_at": "2026-10-16T02:00:00+07:00",
        "intents": ["provide_info"], "last_bot_action": {"action_type": "inform_success" if booked else "ask_slot"},
        "booking_status": "booked" if booked else "collecting", "is_terminal": booked,
        "booking_revision": turn_index, "timezone": "Asia/Ho_Chi_Minh",
        "booking_slots": {
            "vehicle_type": {"value": "oto_4_cho"}, "pickup_time": {"value": "2026-10-16T03:00:00+07:00"},
            "destination": {"raw": "Điểm đến thử", "formatted": "Điểm đến thử"},
        },
    }


def hold_write_lock(db, seconds, ready, insert_booking_for=None):
    """Hold a write transaction (optionally with an uncommitted booking), then roll back."""
    conn = sqlite3.connect(db, timeout=5, isolation_level=None)
    conn.execute("BEGIN IMMEDIATE")
    if insert_booking_for:
        session_id, phone = insert_booking_for
        conn.execute("INSERT INTO bookings(booking_id,session_id,customer_phone,customer_name,vehicle_type,pickup_time,slots_json,booking_revision,created_at)"
                     " VALUES ('uncommitted',?,?,'x','oto_4_cho','t','{}',1,'t')", (session_id, phone))
    ready.set()
    time.sleep(seconds)
    conn.execute("ROLLBACK")
    conn.close()


def persist_booking(db, session_id, phone, start, out):
    from src.db.sqlite_manager import SQLiteManager, PersistenceError
    manager = SQLiteManager(db_path=db)
    start.wait(10)
    try:
        out.put(("ok", manager.persist_turn(booked_state(session_id, 1, phone))["booking_id"]))
    except PersistenceError as error:
        out.put(("error", str(error)))


def reserve_slot(admission_db, start, out):
    from src.services.admission import Admission, CapacityFull
    admission = Admission(path=admission_db, limit=4)
    start.wait(10)
    try:
        out.put(("ok", admission.reserve("web", 60)))
    except CapacityFull:
        out.put(("full", None))


def claim_room(admission_db, room, start, out):
    from src.services.admission import Admission
    admission = Admission(path=admission_db, limit=4)
    start.wait(10)
    out.put(admission.claim_voice(room))


def die_mid_transaction(db, session_id, phone, ready):
    """Write a booking and its turn without committing, then wait to be killed."""
    conn = sqlite3.connect(db, timeout=5, isolation_level=None)
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("INSERT INTO session_messages(session_id,turn_index,turn_received_at,user_input,bot_response,intents_json,action_json,payload_hash,created_at)"
                 " VALUES (?,1,'t','u','b','[]','{}','h','t')", (session_id,))
    conn.execute("INSERT INTO bookings(booking_id,session_id,customer_phone,customer_name,vehicle_type,pickup_time,slots_json,booking_revision,created_at)"
                 " VALUES ('half',?,?,'x','oto_4_cho','t','{}',1,'t')", (session_id, phone))
    ready.set()
    time.sleep(60)
