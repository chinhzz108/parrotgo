"""Operator task inbox: every received booking and every post-booking follow-up becomes a durable task.

ParrotGo receives booking requests; it does not dispatch. A task records how an operator handled a
request. Nothing here changes a booking row or its dispatch status."""
import json
import time
import uuid

TASK_SCHEMA = """
CREATE TABLE IF NOT EXISTS operator_tasks (
    task_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('new_booking', 'follow_up')),
    booking_id TEXT NOT NULL REFERENCES bookings(booking_id),
    request_kind TEXT CHECK (request_kind IN ('change', 'cancel', 'human')),
    detail TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'assigned', 'in_progress', 'resolved')),
    assignee_email TEXT,
    outcome TEXT CHECK (outcome IN ('confirmed_with_customer', 'could_not_reach', 'declined', 'duplicate',
                                     'change_handled', 'cancel_completed', 'other')),
    version INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS operator_task_booking ON operator_tasks(booking_id) WHERE kind = 'new_booking';
CREATE UNIQUE INDEX IF NOT EXISTS operator_task_open_follow_up
    ON operator_tasks(booking_id, request_kind) WHERE kind = 'follow_up' AND status != 'resolved';
CREATE INDEX IF NOT EXISTS operator_task_queue ON operator_tasks(status, created_at);
CREATE TABLE IF NOT EXISTS operator_task_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL REFERENCES operator_tasks(task_id),
    actor TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('created', 'assigned', 'released', 'status', 'note', 'resolved')),
    from_status TEXT, to_status TEXT,
    note TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS operator_task_event_task ON operator_task_events(task_id, id);
"""

STATUSES = ("open", "assigned", "in_progress", "resolved")
OUTCOMES = ("confirmed_with_customer", "could_not_reach", "declined", "duplicate", "change_handled",
            "cancel_completed", "other")
MAX_NOTE = 1000


class TaskConflict(Exception):
    """The task changed, is owned by someone else, or the transition is not allowed."""


class TaskNotFound(Exception):
    pass


def ensure_schema(conn):
    """Idempotent; individual statements are allowed inside an open transaction."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_task_events'").fetchone():
        for statement in TASK_SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)


def _event(conn, task_id, actor, action, from_status=None, to_status=None, note="", now=None):
    conn.execute("INSERT INTO operator_task_events(task_id,actor,action,from_status,to_status,note,created_at) "
                 "VALUES (?,?,?,?,?,?,?)", (task_id, actor, action, from_status, to_status, note, now or time.time()))


def create_booking_task(conn, booking_id, now=None):
    """Called inside the booking transaction; at most one new-booking task exists per booking."""
    ensure_schema(conn)
    now = now or time.time()
    task_id = uuid.uuid4().hex
    created = conn.execute("INSERT OR IGNORE INTO operator_tasks(task_id,kind,booking_id,created_at,updated_at) "
                           "VALUES (?,'new_booking',?,?,?)", (task_id, booking_id, now, now)).rowcount
    if created:
        _event(conn, task_id, "system", "created", None, "open", now=now)
    return created


def reconcile(conn, now=None):
    """Retry path: give every confirmed booking without a task one (e.g. operator-entered bookings)."""
    ensure_schema(conn)
    rows = conn.execute("SELECT booking_id FROM bookings b WHERE status='confirmed' AND NOT EXISTS "
                        "(SELECT 1 FROM operator_tasks t WHERE t.booking_id=b.booking_id AND t.kind='new_booking')").fetchall()
    return sum(create_booking_task(conn, row[0], now) for row in rows)


def record_follow_up(conn, booking_id, request_kind, detail, now=None):
    """Return (task_id, created). A repeated request (e.g. a duplicate STT final) reuses the open task."""
    if request_kind not in ("change", "cancel", "human"):
        raise ValueError("Invalid follow-up kind")
    ensure_schema(conn)
    now = now or time.time()
    if not conn.execute("SELECT 1 FROM bookings WHERE booking_id=? AND status='confirmed'", (booking_id,)).fetchone():
        raise TaskNotFound(booking_id)
    open_task = conn.execute("SELECT task_id FROM operator_tasks WHERE booking_id=? AND request_kind=? AND kind='follow_up' "
                             "AND status!='resolved'", (booking_id, request_kind)).fetchone()
    if open_task:
        return open_task[0], False
    task_id = uuid.uuid4().hex
    conn.execute("INSERT INTO operator_tasks(task_id,kind,booking_id,request_kind,detail,created_at,updated_at) "
                 "VALUES (?,'follow_up',?,?,?,?,?)", (task_id, booking_id, request_kind, str(detail or "")[:300], now, now))
    _event(conn, task_id, "customer", "created", None, "open", now=now)
    return task_id, True


def mask_phone(phone):
    phone = str(phone or "")
    if phone.startswith("google:"):
        return "tài khoản Google"
    return phone[:3] + "*" * max(0, len(phone) - 5) + phone[-2:] if len(phone) > 5 else ("*" * len(phone))


def _verification(slots):
    from src.services.location_evidence import location_evidence
    result, missing = {}, []
    for name in ("pickup", "destination"):
        slot = slots.get(name) or {}
        evidence = location_evidence(slot) if slot else {"level": "MISSING"}
        result[name] = {"text": slot.get("formatted") or slot.get("raw"), "status": slot.get("status"),
                        "evidence": evidence.get("level"), "exact_pin": bool(evidence.get("exact_pin")),
                        "entrance_detail": slot.get("entrance_detail")}
        if not result[name]["text"]:
            missing.append(name)
        elif evidence.get("level") not in ("EXACT_ADDRESS", "POI_LEVEL") or slot.get("entrance_verified") is False:
            missing.append(name + "_precision")
    for name in ("vehicle_type", "pickup_time"):
        if not (slots.get(name) or {}).get("value"):
            missing.append(name)
    return result, missing


class OperatorTasks:
    """Operator operations on the shared SQLite database (same file as bookings and the dashboard)."""

    def __init__(self, store):
        self.store = store

    def _write(self):
        return self.store._connection(write=True)

    def list(self, view="open", email=None, limit=50):
        if view not in ("open", "mine", "resolved", "all") or not 1 <= int(limit) <= 200:
            raise ValueError("Invalid view")
        with self._write() as conn:
            reconcile(conn, self.store.clock())
        where = {"open": "t.status!='resolved'", "mine": "t.status!='resolved' AND t.assignee_email=?",
                 "resolved": "t.status='resolved'", "all": "1=1"}[view]
        params = [email] if view == "mine" else []
        with self.store._connection() as conn:
            rows = conn.execute(f"""SELECT t.task_id,t.kind,t.request_kind,t.status,t.assignee_email,t.outcome,t.version,
                t.created_at,t.updated_at,b.booking_id,b.status AS booking_status,b.dispatch_status,b.vehicle_type,b.pickup_time,
                COALESCE(b.contact_phone,b.customer_phone) AS phone,
                json_extract(b.slots_json,'$.pickup.formatted') AS pickup,
                json_extract(b.slots_json,'$.destination.formatted') AS destination
                FROM operator_tasks t JOIN bookings b USING(booking_id) WHERE {where}
                ORDER BY CASE t.kind WHEN 'follow_up' THEN 0 ELSE 1 END, t.created_at LIMIT ?""", (*params, int(limit))).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["phone"] = mask_phone(item["phone"])     # full contact only in the detail view
            result.append(item)
        return result

    def detail(self, task_id):
        with self.store._connection() as conn:
            task = conn.execute("SELECT * FROM operator_tasks WHERE task_id=?", (task_id,)).fetchone()
            if not task:
                raise TaskNotFound(task_id)
            booking = dict(conn.execute("SELECT booking_id,customer_reference,session_id,customer_name,COALESCE(contact_phone,customer_phone) AS phone,"
                                        "vehicle_type,pickup_time,slots_json,booking_revision,status,dispatch_status,created_at "
                                        "FROM bookings WHERE booking_id=?", (task["booking_id"],)).fetchone())
            events = [dict(r) for r in conn.execute("SELECT actor,action,from_status,to_status,note,created_at FROM "
                                                     "operator_task_events WHERE task_id=? ORDER BY id", (task_id,))]
            related = [dict(r) for r in conn.execute("SELECT task_id,kind,request_kind,status,outcome,detail FROM operator_tasks "
                                                      "WHERE booking_id=? AND task_id!=? ORDER BY created_at", (task["booking_id"], task_id))]
            has_changes = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_booking_changes'").fetchone()
            changes = [dict(r) for r in conn.execute(
                "SELECT action,before_json,after_json,reason,actor_email,created_at FROM operator_booking_changes "
                "WHERE booking_id=? ORDER BY id", (task["booking_id"],))] if has_changes else []
        slots = json.loads(booking.pop("slots_json") or "{}")
        booking["editable"] = {"vehicle_type": (slots.get("vehicle_type") or {}).get("value"),
                               "pickup_time_raw": (slots.get("pickup_time") or {}).get("raw"),
                               "passengers": (slots.get("passengers") or {}).get("value"),
                               "general_note": (slots.get("general_note") or {}).get("value")}
        places, missing = _verification(slots)
        if str(booking.get("phone") or "").startswith("google:"):
            missing.append("contact_phone")
        return {"task": dict(task), "booking": booking, "places": places, "missing": missing,
                "passengers": (slots.get("passengers") or {}).get("value"),
                "note_for_driver": (slots.get("general_note") or {}).get("value"),
                "events": events, "related": related, "booking_changes": changes}

    def _locked(self, conn, task_id, version):
        task = conn.execute("SELECT * FROM operator_tasks WHERE task_id=?", (task_id,)).fetchone()
        if not task:
            raise TaskNotFound(task_id)
        if type(version) is not int or task["version"] != version:
            raise TaskConflict("Task was changed by someone else; reload it")
        return task

    def _update(self, conn, task, actor, action, *, status=None, assignee=..., outcome=None, note=""):
        new_status = status or task["status"]
        new_assignee = task["assignee_email"] if assignee is ... else assignee
        now = self.store.clock()
        changed = conn.execute("UPDATE operator_tasks SET status=?,assignee_email=?,outcome=COALESCE(?,outcome),"
                               "version=version+1,updated_at=? WHERE task_id=? AND version=?",
                               (new_status, new_assignee, outcome, now, task["task_id"], task["version"])).rowcount
        if not changed:
            raise TaskConflict("Task was changed by someone else; reload it")
        _event(conn, task["task_id"], actor, action, task["status"], new_status, note, now)
        return task["version"] + 1

    def assign(self, task_id, email, version):
        with self._write() as conn:
            task = self._locked(conn, task_id, version)
            if task["status"] == "resolved":
                raise TaskConflict("Task is already resolved")
            if task["assignee_email"] and task["assignee_email"] != email:
                raise TaskConflict("Task is assigned to another operator")
            status = "assigned" if task["status"] == "open" else task["status"]
            return {"version": self._update(conn, task, email, "assigned", status=status, assignee=email)}

    def release(self, task_id, email, version):
        with self._write() as conn:
            task = self._owned(conn, task_id, email, version)
            return {"version": self._update(conn, task, email, "released", status="open", assignee=None)}

    def set_status(self, task_id, email, version, status):
        if status not in ("in_progress", "assigned"):
            raise ValueError("Use resolve to close a task")
        with self._write() as conn:
            task = self._owned(conn, task_id, email, version)
            return {"version": self._update(conn, task, email, "status", status=status)}

    def note(self, task_id, email, version, text):
        text = str(text or "").strip()
        if not text or len(text) > MAX_NOTE:
            raise ValueError("Note must be 1-1000 characters")
        with self._write() as conn:
            task = self._locked(conn, task_id, version)
            return {"version": self._update(conn, task, email, "note", note=text)}

    def resolve(self, task_id, email, version, outcome, note=""):
        if outcome not in OUTCOMES:
            raise ValueError("Invalid outcome")
        with self._write() as conn:
            task = self._owned(conn, task_id, email, version)
            if outcome == "cancel_completed":
                # Only an executed cancellation (the authorized booking workflow) can be recorded as done.
                status = conn.execute("SELECT status FROM bookings WHERE booking_id=?", (task["booking_id"],)).fetchone()[0]
                if status != "canceled":
                    raise TaskConflict("The booking has not been canceled by the booking workflow")
            return {"version": self._update(conn, task, email, "resolved", status="resolved", outcome=outcome,
                                            note=str(note or "")[:MAX_NOTE])}

    def _owned(self, conn, task_id, email, version):
        task = self._locked(conn, task_id, version)
        if task["status"] == "resolved":
            raise TaskConflict("Task is already resolved")
        if task["assignee_email"] != email:
            raise TaskConflict("Assign the task to yourself first")
        return task
