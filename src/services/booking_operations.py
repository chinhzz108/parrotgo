"""Operator booking lifecycle: modify, cancel, or reject a customer request from an operator task.

Every action runs in one SQLite write transaction together with the task outcome, the audit row and (via the
caller) the idempotency record, so a failure changes nothing and a retry cannot repeat the mutation.

Booking states: ``confirmed`` (saved request) -> ``canceled`` (terminal). Only an assigned operator's explicit,
confirmed action changes a booking. ``dispatch_status`` is never touched."""
import copy
import json

from src.db.operator_tasks import OperatorTasks, TaskConflict, ensure_schema

AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS operator_booking_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id TEXT NOT NULL REFERENCES bookings(booking_id),
    task_id TEXT NOT NULL REFERENCES operator_tasks(task_id),
    action TEXT NOT NULL CHECK (action IN ('modify', 'cancel', 'reject_change', 'reject_cancel')),
    before_json TEXT NOT NULL,
    after_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor_email TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS operator_booking_changes_booking ON operator_booking_changes(booking_id, id)
"""

EDITABLE = ("pickup", "destination", "vehicle_type", "pickup_time", "passengers", "general_note")
VEHICLES = ("oto_4_cho", "oto_7_cho")
MAX_REASON = 500


def ensure_audit(conn):
    ensure_schema(conn)
    for statement in AUDIT_SCHEMA.split(";"):
        if statement.strip():
            conn.execute(statement)


def _reason(reason):
    reason = str(reason or "").strip()
    if not reason or len(reason) > MAX_REASON:
        raise ValueError("Cần lý do (1–500 ký tự)")
    return reason


def _audit(conn, booking_id, task_id, action, before, after, reason, actor, now):
    conn.execute("INSERT INTO operator_booking_changes(booking_id,task_id,action,before_json,after_json,reason,actor_email,created_at) "
                 "VALUES (?,?,?,?,?,?,?,?)", (booking_id, task_id, action, json.dumps(before, ensure_ascii=False, sort_keys=True),
                                              json.dumps(after, ensure_ascii=False, sort_keys=True), reason, actor, now))


class BookingOperations:
    def __init__(self, store, booking=None):
        from src.services.dashboard_booking import DashboardBooking
        self.store = store
        self.tasks = OperatorTasks(store)
        self.booking = booking or DashboardBooking(store)

    # Validation happens before the write transaction (address lookups must not hold the SQLite write lock).
    def prepare_changes(self, changes):
        if not isinstance(changes, dict) or not changes:
            raise ValueError("Không có thay đổi")
        unknown = set(changes) - set(EDITABLE)
        if unknown:
            raise ValueError("Trường không được sửa: " + ", ".join(sorted(unknown)))
        prepared = {}
        for role in ("pickup", "destination"):
            if role in changes:
                raw = str(changes[role] or "").strip()
                if not raw or len(raw) > 300:
                    raise ValueError("Địa chỉ không hợp lệ")
                slot = self.booking.address(raw, role)
                if (not slot.get("formatted") or not slot.get("service_area_allowed")
                        or slot.get("clarification_kind") not in (None, "confirm_place")):
                    raise ValueError("Địa chỉ chưa xác minh được hoặc ngoài vùng phục vụ")
                slot.update(status="confirmed", requires_confirmation=False)
                prepared[role] = slot
        if "vehicle_type" in changes:
            if changes["vehicle_type"] not in VEHICLES:
                raise ValueError("Loại xe không hợp lệ")
            prepared["vehicle_type"] = {"value": changes["vehicle_type"], "status": "confirmed"}
        if "passengers" in changes:
            value = changes["passengers"]
            if type(value) is not int or not 1 <= value <= 7:
                raise ValueError("Số khách không hợp lệ")
            prepared["passengers"] = {"value": value, "status": "confirmed"}
        if "pickup_time" in changes:
            prepared["pickup_time"] = {"raw": str(changes["pickup_time"] or "").strip()}
        if "general_note" in changes:
            note = str(changes["general_note"] or "").strip()
            if len(note) > 500:
                raise ValueError("Ghi chú quá dài")
            prepared["general_note"] = {"value": note or None, "status": "confirmed" if note else "empty"}
        return prepared

    def _target(self, conn, task_id, email, version, booking_revision):
        task = self.tasks._owned(conn, task_id, email, version)
        booking = conn.execute("SELECT * FROM bookings WHERE booking_id=?", (task["booking_id"],)).fetchone()
        if booking["status"] != "confirmed":
            raise TaskConflict("Đơn đã hủy; không thể thay đổi")
        if type(booking_revision) is not int or booking["booking_revision"] != booking_revision:
            raise TaskConflict("Đơn đã được người khác thay đổi; tải lại")
        return task, booking

    def modify(self, task_id, email, version, booking_revision, prepared, reason, confirmed):
        if confirmed is not True:
            raise ValueError("Cần xác nhận trước khi lưu thay đổi")
        reason = _reason(reason)
        from src.core.time_utils import now_iso, normalize_pickup_time
        from src.core.validators import check_is_ready_to_book
        with self.store._connection(write=True) as conn:
            ensure_audit(conn)
            task, booking = self._target(conn, task_id, email, version, booking_revision)
            slots = json.loads(booking["slots_json"])
            before = {name: copy.deepcopy(slots.get(name)) for name in prepared}
            stamp = now_iso("Asia/Ho_Chi_Minh")
            for name, value in prepared.items():
                if name == "pickup_time":
                    value = normalize_pickup_time(value["raw"] or None, value["raw"], stamp)
                    if value.get("status") != "extracted":
                        raise ValueError("Giờ đón không hợp lệ hoặc đã qua")
                    value["status"] = "confirmed"
                slots[name] = value
            if not check_is_ready_to_book(slots, stamp):
                raise ValueError("Đơn sau khi sửa chưa hợp lệ (giờ đón, số khách hoặc vùng phục vụ)")
            after = {name: slots.get(name) for name in prepared}
            now = self.store.clock()
            conn.execute("UPDATE bookings SET slots_json=?,vehicle_type=?,pickup_time=?,booking_revision=booking_revision+1 "
                         "WHERE booking_id=? AND booking_revision=?",
                         (json.dumps(slots, ensure_ascii=False), slots["vehicle_type"]["value"], slots["pickup_time"]["value"],
                          booking["booking_id"], booking_revision))
            _audit(conn, booking["booking_id"], task_id, "modify", before, after, reason, email, now)
            note = "Đã sửa đơn: " + ", ".join(sorted(prepared)) + " · " + reason
            resolve = task["kind"] == "follow_up" and task["request_kind"] == "change"
            version = self.tasks._update(conn, task, email, "resolved" if resolve else "note",
                                         status="resolved" if resolve else None,
                                         outcome="change_handled" if resolve else None, note=note[:1000])
            return {"version": version, "booking_revision": booking_revision + 1, "task_resolved": resolve}

    def cancel(self, task_id, email, version, booking_revision, reason, confirmed):
        if confirmed is not True:
            raise ValueError("Cần xác nhận trước khi hủy đơn")
        reason = _reason(reason)
        with self.store._connection(write=True) as conn:
            ensure_audit(conn)
            task, booking = self._target(conn, task_id, email, version, booking_revision)
            now = self.store.clock()
            conn.execute("UPDATE bookings SET status='canceled',booking_revision=booking_revision+1 "
                         "WHERE booking_id=? AND booking_revision=? AND status='confirmed'", (booking["booking_id"], booking_revision))
            conn.execute("UPDATE call_sessions SET booking_status='canceled' WHERE session_id=?", (booking["session_id"],))
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dashboard_calls'").fetchone():
                conn.execute("UPDATE dashboard_calls SET booking_status='canceled' WHERE session_id=?", (booking["session_id"],))
            _audit(conn, booking["booking_id"], task_id, "cancel", {"status": "confirmed"}, {"status": "canceled"}, reason, email, now)
            resolve = task["kind"] == "follow_up" and task["request_kind"] == "cancel"
            version = self.tasks._update(conn, task, email, "resolved" if resolve else "note",
                                         status="resolved" if resolve else None,
                                         outcome="cancel_completed" if resolve else None, note=("Đã hủy đơn · " + reason)[:1000])
            return {"version": version, "booking_revision": booking_revision + 1, "task_resolved": resolve}

    def reject(self, task_id, email, version, reason):
        reason = _reason(reason)
        with self.store._connection(write=True) as conn:
            ensure_audit(conn)
            task = self.tasks._owned(conn, task_id, email, version)
            if task["kind"] != "follow_up" or task["request_kind"] not in ("change", "cancel"):
                raise TaskConflict("Chỉ từ chối được yêu cầu đổi hoặc hủy của khách")
            booking = conn.execute("SELECT status FROM bookings WHERE booking_id=?", (task["booking_id"],)).fetchone()
            action = "reject_" + task["request_kind"]
            _audit(conn, task["booking_id"], task_id, action, {"status": booking["status"]}, {"status": booking["status"]},
                   reason, email, self.store.clock())
            version = self.tasks._update(conn, task, email, "resolved", status="resolved", outcome="declined",
                                         note=("Từ chối yêu cầu · " + reason)[:1000])
            return {"version": version, "task_resolved": True}
