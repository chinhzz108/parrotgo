"""Sprint 04: every received booking and follow-up becomes an operator task. Offline: real runner, SQLite, FastAPI."""
import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.db.dashboard_migrations import migrate_dashboard
from src.db.dashboard_store import DashboardStore
from tests.test_loc01_location_bilingual import _runner, _say, mock_runtime  # noqa: F401
from tests.test_prod03_journeys import _to_summary

A, B = "a@example.test", "b@example.test"


@pytest.fixture
def ops(mock_runtime, tmp_path, monkeypatch):
    for name, value in {"DASHBOARD_MODE": "live", "DASHBOARD_ALLOWED_EMAILS": f"{A},{B}",
                        "DASHBOARD_ORIGIN": "http://testserver", "CUSTOMER_ORIGIN": "http://testserver",
                        "APP_ENV": "local"}.items():
        monkeypatch.setattr(settings, name, value)
    runner = _runner(tmp_path)                         # creates the booking database
    migrate_dashboard(str(tmp_path / "db.sqlite3"))
    from src.services.dashboard_transport import DemoTransport
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    store = DashboardStore(tmp_path / "db.sqlite3")
    runtime = WebRuntime(dashboard_store=store, dashboard_transport=DemoTransport(), admission_store=Mock())
    clients = {}
    for email in (A, B):
        secret, csrf = runtime.dashboard_auth.create_session(email)
        client = TestClient(create_app(runtime))
        client.cookies.set("parrotgo_operator", secret)
        clients[email] = (client, {"Origin": "http://testserver", "X-CSRF-Token": csrf})
    yield runner, store, clients, tmp_path
    for client, _ in clients.values():
        client.close()


_keys = iter(range(10_000))


def act(clients, email, task_id, action, **body):
    client, headers = clients[email]
    return client.post(f"/api/dashboard/tasks/{task_id}/{action}", json=body,
                       headers={**headers, "Idempotency-Key": f"k{next(_keys)}"})


def inbox(clients, email=A, view="open"):
    response = clients[email][0].get(f"/api/dashboard/tasks?view={view}")
    assert response.status_code == 200, response.text
    return response.json()


def detail(clients, task_id, email=A):
    return clients[email][0].get(f"/api/dashboard/tasks/{task_id}").json()


def _book(runner):
    _to_summary(runner)
    reply, state = _say(runner, "Đúng rồi")
    assert state["booking_status"] == "booked", reply
    return state["booking_id"]


def _rows(tmp_path, sql, args=()):
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        return conn.execute(sql, args).fetchall()


def test_booking_to_inbox_review_assign_handle_and_outcome(ops):
    runner, store, clients, tmp_path = ops
    booking_id = _book(runner)
    assert _rows(tmp_path, "select kind,status from operator_tasks where booking_id=?", (booking_id,)) == [("new_booking", "open")]
    [item] = inbox(clients)
    assert item["booking_id"] == booking_id and item["kind"] == "new_booking" and item["dispatch_status"] == "not_integrated"
    assert item["phone"] != "0900000321" and item["phone"].endswith("21")       # masked in the list
    view = detail(clients, item["task_id"])
    assert view["booking"]["phone"] == "0900000321"                             # full contact in the detail
    assert "15 Lê Văn Lương" in view["places"]["pickup"]["text"] and view["places"]["destination"]["text"]
    assert {"pickup", "destination"}.isdisjoint(view["missing"])
    v = item["version"]
    v = act(clients, A, item["task_id"], "assign", version=v).json()["version"]
    v = act(clients, A, item["task_id"], "status", version=v, status="in_progress").json()["version"]
    v = act(clients, A, item["task_id"], "note", version=v, text="Đã gọi khách, xác nhận giờ đón").json()["version"]
    assert act(clients, A, item["task_id"], "resolve", version=v, outcome="confirmed_with_customer").status_code == 200
    assert inbox(clients) == [] and inbox(clients, view="resolved")[0]["outcome"] == "confirmed_with_customer"
    events = [(e["actor"], e["action"]) for e in detail(clients, item["task_id"])["events"]]
    assert events == [("system", "created"), (A, "assigned"), (A, "status"), (A, "note"), (A, "resolved")]
    assert _rows(tmp_path, "select status,dispatch_status from bookings") == [("confirmed", "not_integrated")]


def test_follow_up_is_durable_deduplicated_and_resolved_by_operator(ops):
    runner, store, clients, tmp_path = ops
    booking_id = _book(runner)
    reply = runner.post_booking_turn("Hủy đơn giúp tôi")
    assert "đã ghi nhận yêu cầu hủy đơn" in reply and "chưa bị hủy" in reply
    again = runner.post_booking_turn("Hủy đơn giúp tôi")                       # repeated STT final / repeat
    assert again == reply
    assert _rows(tmp_path, "select count(*) from operator_tasks where kind='follow_up'") == [(1,)]
    follow = inbox(clients)[0]
    assert follow["kind"] == "follow_up" and follow["request_kind"] == "cancel"   # follow-ups sort first
    assert detail(clients, follow["task_id"])["related"][0]["kind"] == "new_booking"
    v = act(clients, B, follow["task_id"], "assign", version=follow["version"]).json()["version"]
    refused = act(clients, B, follow["task_id"], "resolve", version=v, outcome="cancel_completed")
    assert refused.status_code == 409                       # the booking was not canceled by an authorized workflow
    assert act(clients, B, follow["task_id"], "resolve", version=v, outcome="could_not_reach",
               note="Không liên lạc được").status_code == 200
    assert _rows(tmp_path, "select status from bookings") == [("confirmed",)]
    runner.post_booking_turn("Hủy đơn giúp tôi")                                 # a new request after resolution
    assert _rows(tmp_path, "select count(*) from operator_tasks where kind='follow_up'") == [(2,)]


def test_cancel_completed_requires_the_booking_to_be_canceled(ops):
    runner, store, clients, tmp_path = ops
    booking_id = _book(runner)
    runner.post_booking_turn("Hủy đơn giúp tôi")
    follow = inbox(clients)[0]
    v = act(clients, A, follow["task_id"], "assign", version=follow["version"]).json()["version"]
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:            # stands in for the authorized cancel workflow
        conn.execute("update bookings set status='canceled' where booking_id=?", (booking_id,))
    assert act(clients, A, follow["task_id"], "resolve", version=v, outcome="cancel_completed").status_code == 200


def test_follow_up_acknowledged_only_after_persistence(ops, monkeypatch):
    runner, store, clients, tmp_path = ops
    _book(runner)
    import src.db.operator_tasks as tasks
    monkeypatch.setattr(tasks, "record_follow_up", Mock(side_effect=sqlite3.OperationalError("disk I/O error")))
    reply = runner.post_booking_turn("Đổi điểm đến sang 12 Cầu Giấy")
    assert "ghi nhận" not in reply and "gọi lại" in reply
    assert _rows(tmp_path, "select count(*) from operator_tasks where kind='follow_up'") == [(0,)]


def test_booking_and_task_commit_together_and_retry_books_once(ops, monkeypatch):
    runner, store, clients, tmp_path = ops
    _to_summary(runner)
    import src.db.operator_tasks as tasks
    with monkeypatch.context() as patch:
        patch.setattr(tasks, "create_booking_task", Mock(side_effect=sqlite3.OperationalError("locked")))
        reply, state = _say(runner, "Đúng rồi")
    assert state["booking_status"] != "booked" and "thành công" not in reply
    assert _rows(tmp_path, "select count(*) from bookings") == [(0,)]          # no booking without its task
    reply, state = _say(runner, "Đúng rồi")
    assert state["booking_status"] == "booked"
    assert _rows(tmp_path, "select count(*) from bookings") == [(1,)]
    assert _rows(tmp_path, "select count(*) from operator_tasks") == [(1,)]


def test_reconcile_creates_missing_tasks_once(ops):
    runner, store, clients, tmp_path = ops
    booking_id = _book(runner)
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        conn.execute("delete from operator_task_events"); conn.execute("delete from operator_tasks")
    assert [t["booking_id"] for t in inbox(clients)] == [booking_id]
    assert [t["booking_id"] for t in inbox(clients)] == [booking_id]
    assert _rows(tmp_path, "select count(*) from operator_tasks") == [(1,)]


def test_unauthorized_and_cross_operator_access_is_refused(ops, monkeypatch):
    runner, store, clients, tmp_path = ops
    _book(runner)
    task = inbox(clients)[0]
    anonymous = TestClient(clients[A][0].app)
    assert anonymous.get("/api/dashboard/tasks").status_code == 401
    assert anonymous.get(f"/api/dashboard/tasks/{task['task_id']}").status_code == 401
    client, headers = clients[A]
    assert client.post(f"/api/dashboard/tasks/{task['task_id']}/assign", json={"version": 0},
                       headers={"Origin": "http://testserver", "Idempotency-Key": "x"}).status_code == 403   # no CSRF
    assert client.post(f"/api/dashboard/tasks/{task['task_id']}/assign", json={"version": 0},
                       headers={**headers, "Origin": "https://evil.test", "Idempotency-Key": "y"}).status_code == 403
    v = act(clients, A, task["task_id"], "assign", version=task["version"]).json()["version"]
    assert act(clients, B, task["task_id"], "assign", version=v).status_code == 409       # owned by A
    assert act(clients, B, task["task_id"], "resolve", version=v, outcome="other").status_code == 409
    assert act(clients, A, task["task_id"], "status", version=v - 1, status="in_progress").status_code == 409  # stale
    assert act(clients, A, task["task_id"], "resolve", version=v, outcome="dispatched").status_code == 422
    monkeypatch.setattr(settings, "DASHBOARD_ALLOWED_EMAILS", A)                 # B removed from the allowlist
    assert clients[B][0].get("/api/dashboard/tasks").status_code == 401


def test_concurrent_operators_assign_exactly_once(ops):
    runner, store, clients, tmp_path = ops
    _book(runner)
    task = inbox(clients)[0]
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda email: act(clients, email, task["task_id"], "assign", version=task["version"]).status_code,
                              [A, B, A, B]))
    assert codes.count(200) == 1 and set(codes) <= {200, 409}
    assert len([e for e in detail(clients, task["task_id"])["events"] if e["action"] == "assigned"]) == 1


def test_idempotent_retry_does_not_apply_twice(ops):
    runner, store, clients, tmp_path = ops
    _book(runner)
    task = inbox(clients)[0]
    client, headers = clients[A]
    body, h = {"version": task["version"]}, {**headers, "Idempotency-Key": "retry-1"}
    first = client.post(f"/api/dashboard/tasks/{task['task_id']}/assign", json=body, headers=h)
    second = client.post(f"/api/dashboard/tasks/{task['task_id']}/assign", json=body, headers=h)
    assert first.json() == second.json() and first.status_code == second.status_code == 200
    assert detail(clients, task["task_id"])["task"]["version"] == task["version"] + 1


def test_voice_duplicate_finals_create_one_follow_up(ops, monkeypatch):
    from src.services.voice_controller import VoiceController
    from tests.test_voice_controller import Session, eventually
    runner, store, clients, tmp_path = ops
    for key, value in {"VOICE_SHORT_ENDPOINT_SECONDS": .005, "VOICE_ADDRESS_ENDPOINT_SECONDS": .005,
                       "ANSWER_WAIT_SECONDS": 100, "VOICE_FILLER_DELAY_SECONDS": .01}.items():
        monkeypatch.setattr(settings, key, value)
    _book(runner)
    state = runner.voice_snapshot()

    async def exercise():
        session, events = Session(), []
        c = VoiceController(session, runner, events.append)
        session.controller = c
        c.terminal = True
        c.notify_terminal(state)
        c.terminal_delivery["finished"] = True
        c.terminal_callback = lambda reason="x": None
        assert c.enter_support_mode()
        for _ in range(3):                           # the same STT final arrives three times
            c.on_speech_start(); c.on_transcript("Cho tôi gặp nhân viên", True, "same"); c.on_speech_end()
        await eventually(lambda: session.speeches)
        session.speeches[-1][2].finish()
        await asyncio.sleep(.05)
        assert len(session.speeches) == 1 and "đã ghi nhận yêu cầu gặp nhân viên" in session.speeches[0][0]
        await c.aclose()
    asyncio.run(exercise())
    assert _rows(tmp_path, "select request_kind from operator_tasks where kind='follow_up'") == [("human",)]
