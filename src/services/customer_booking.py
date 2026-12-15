"""Customer-safe booking summary for an authenticated call owner (page reload recovery).

Only the persisted PG reference is exposed, never the internal booking UUID, operator identities, audit reasons or
internal notes. The summary states what the database records: a saved transport request handled by staff, not a
dispatched ride."""
import json

FOLLOW_UP_LABELS = {"change": "đổi thông tin", "cancel": "hủy đơn", "human": "gặp nhân viên"}
FIELD_LABELS = {"pickup": "điểm đón", "destination": "điểm đến", "vehicle_type": "loại xe", "pickup_time": "giờ đón",
                "passengers": "số khách", "general_note": "ghi chú"}


def _table(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def booking_summary(store, call_id):
    """Return the summary of the booking made in ``call_id``, or None when the call has no booking."""
    with store._connection() as conn:
        row = conn.execute(
            "SELECT b.booking_id, b.customer_reference, b.status, b.dispatch_status, b.vehicle_type, b.pickup_time, "
            "b.created_at, json_extract(b.slots_json,'$.pickup.formatted') AS pickup, "
            "json_extract(b.slots_json,'$.destination.formatted') AS destination "
            "FROM dashboard_calls c JOIN bookings b ON b.session_id = c.session_id WHERE c.call_id = ?",
            (call_id,)).fetchone()
        if row is None or not row["customer_reference"]:
            return None
        tasks = [dict(r) for r in conn.execute(
            "SELECT kind, request_kind, status, outcome FROM operator_tasks WHERE booking_id=? ORDER BY created_at",
            (row["booking_id"],))] if _table(conn, "operator_tasks") else []
        changes = [dict(r) for r in conn.execute(
            "SELECT action, after_json, created_at FROM operator_booking_changes WHERE booking_id=? ORDER BY id",
            (row["booking_id"],))] if _table(conn, "operator_booking_changes") else []
    reference, status, dispatch = row["customer_reference"], row["status"], row["dispatch_status"]
    follow_ups = [t for t in tasks if t["kind"] == "follow_up"]
    pending = [FOLLOW_UP_LABELS[f["request_kind"]] for f in follow_ups if f["status"] != "resolved"]
    # Only which fields changed and when; reasons, notes and operator identities stay internal.
    accepted = [{"fields": sorted(json.loads(c["after_json"])), "at": c["created_at"]} for c in changes if c["action"] == "modify"]
    cancel_requests = [f for f in follow_ups if f["request_kind"] == "cancel"]
    if status == "canceled":
        cancellation = "canceled"
    elif any(f["status"] != "resolved" for f in cancel_requests):
        cancellation = "pending"
    elif any(f["outcome"] == "declined" for f in cancel_requests):
        cancellation = "declined"
    else:
        cancellation = None
    confirmed_by_staff = any(t["kind"] == "new_booking" and t["outcome"] == "confirmed_with_customer" for t in tasks)
    needs_confirmation = status == "confirmed" and not confirmed_by_staff

    if status == "canceled":
        text = f"Yêu cầu đặt xe mã {reference} đã được nhân viên hủy."
    elif status == "confirmed" and dispatch in ("not_integrated", "pending"):
        text = (f"Yêu cầu đặt xe mã {reference} đã được lưu và đang chờ nhân viên xác nhận. " if needs_confirmation else
                f"Yêu cầu đặt xe mã {reference} đã được nhân viên xác nhận với mình. ")
        text += "Hiện chưa có tài xế, thời gian xe đến hay giá cuối cùng."
    else:
        # Any other state is not something the customer page can describe reliably.
        text = f"Yêu cầu đặt xe mã {reference} đã được lưu. Vui lòng liên hệ tổng đài để biết trạng thái."
    if accepted and status != "canceled":
        fields = sorted({FIELD_LABELS.get(f, f) for change in accepted for f in change["fields"]})
        text += " Nhân viên đã cập nhật " + ", ".join(fields) + "."
    if cancellation == "declined":
        text += " Yêu cầu hủy không được chấp nhận; đơn vẫn được giữ."
    if pending and status != "canceled":
        text += " Yêu cầu " + ", ".join(pending) + " đang chờ nhân viên xem; đơn chưa thay đổi."
    return {
        "booking_reference": reference,
        "booking_status": "booked" if status == "confirmed" else status,
        "dispatch_status": dispatch,
        "operator_confirmation_required": needs_confirmation,
        "cancellation": cancellation,
        "accepted_changes": accepted,
        "pickup": row["pickup"], "destination": row["destination"],
        "vehicle_type": row["vehicle_type"], "pickup_time": row["pickup_time"], "created_at": row["created_at"],
        "follow_ups": [{"request_kind": f["request_kind"], "status": f["status"]} for f in follow_ups],
        "text": text,
    }
