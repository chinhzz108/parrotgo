"""Product readiness P2: operator booking lifecycle (modify, cancel, reject) from tasks. Offline, real SQLite + FastAPI."""
import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.db.dashboard_migrations import migrate_dashboard
from src.db.dashboard_store import DashboardStore
from src.db.sqlite_manager import SQLiteManager
from tests.test_loc01_location_bilingual import _say, mock_runtime  # noqa: F401
from tests.test_prod03_journeys import FORBIDDEN, _to_summary
from tests.test_production_features import identity

A, B = "a@example.test", "b@example.test"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32}")


@pytest.fixture
def ops(mock_runtime, tmp_path, monkeypatch):
    for key, value in {"APP_ENV": "local", "CUSTOMER_AUTH_ENABLED": True, "DASHBOARD_MODE": "live",
                       "CUSTOMER_ORIGIN": "http://testserver", "DASHBOARD_ORIGIN": "http://testserver",
                       "DASHBOARD_ALLOWED_EMAILS": f"{A},{B}"}.items():
        monkeypatch.setattr(settings, key, value)
    path = tmp_path / "db.sqlite3"
    SQLiteManager(str(path)); migrate_dashboard(str(path))
    store = DashboardStore(path)
    account, secret, _ = identity(store, "owner")
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0900000000", name="Customer", db_path=str(path), account_id=account)
    runner.start_new_session()
    call = store.create_call(runner.session_id, "room-p2")
    from src.services.dashboard_auth import digest
    with store._connection(write=True) as conn:
        conn.execute("UPDATE dashboard_calls SET account_id=?,owner_auth_hash=? WHERE call_id=?", (account, digest(secret), call["call_id"]))
    from src.services.dashboard_transport import DemoTransport
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    runtime = WebRuntime(dashboard_store=store, dashboard_transport=DemoTransport(), admission_store=Mock())
    app = create_app(runtime)
    operators = {}
    for email in (A, B):
        s, csrf = runtime.dashboard_auth.create_session(email)
        client = TestClient(app)
        client.cookies.set("parrotgo_operator", s)
        operators[email] = (client, {"Origin": "http://testserver", "X-CSRF-Token": csrf})
    customer = TestClient(app)
    customer.cookies.set("parrotgo_account", secret)
    customer.cookies.set("parrotgo_customer", call["access_token"])
    _to_summary(runner)
    reply, state = _say(runner, "Đúng rồi")
    assert state["booking_status"] == "booked", reply
    yield {"runner": runner, "store": store, "ops": operators, "customer": customer, "app": app, "path": path,
           "state": state, "runtime": runtime}
    for client, _ in operators.values():
        client.close()
    customer.close()


_keys = iter(range(100_000))


def act(w, email, task_id, action, key=None, **body):
    client, headers = w["ops"][email]
    return client.post(f"/api/dashboard/tasks/{task_id}/{action}", json=body,
                       headers={**headers, "Idempotency-Key": key or f"k{next(_keys)}"})


def task_of(w, kind="new_booking", request_kind=None, email=A):
    rows = w["ops"][email][0].get("/api/dashboard/tasks?view=all").json()
    return next(t for t in rows if t["kind"] == kind and t["request_kind"] == request_kind)


def detail(w, task_id, email=A):
    return w["ops"][email][0].get(f"/api/dashboard/tasks/{task_id}").json()


def claim(w, task, email=A):
    response = act(w, email, task["task_id"], "assign", version=task["version"])
    assert response.status_code == 200, response.text
    return response.json()["version"]


def booking_row(w):
    with sqlite3.connect(w["path"]) as conn:
        conn.row_factory = sqlite3.Row
        return dict(conn.execute("select * from bookings").fetchone())


def summary(w):
    response = w["customer"].get("/api/customer/booking")
    assert response.status_code == 200, response.text
    assert not UUID.search(response.text) and "@example.test" not in response.text
    return response.json()


# 1. Valid operator updates pickup/dropoff (customer change request) -------------------------------------
def test_operator_applies_a_requested_address_change(ops):
    w = ops
    w["runner"].post_booking_turn("Đổi điểm đến sang 12 Cầu Giấy, Hà Nội")
    task = task_of(w, "follow_up", "change")
    v = claim(w, task)
    before = booking_row(w)
    response = act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=before["booking_revision"],
                   changes={"destination": "12 Cầu Giấy, Hà Nội"}, reason="Khách yêu cầu qua điện thoại", confirmed=True)
    assert response.status_code == 200, response.text
    assert response.json()["task_resolved"] is True
    after = booking_row(w)
    slots = json.loads(after["slots_json"])
    assert "Cầu Giấy" in slots["destination"]["formatted"] and slots["destination"]["status"] == "confirmed"
    assert after["booking_revision"] == before["booking_revision"] + 1
    assert after["status"] == "confirmed" and after["dispatch_status"] == "not_integrated"
    assert after["booking_id"] == before["booking_id"] and after["customer_reference"] == before["customer_reference"]
    view = detail(w, task["task_id"])
    assert view["task"]["status"] == "resolved" and view["task"]["outcome"] == "change_handled"
    [change] = view["booking_changes"]
    assert change["action"] == "modify" and change["actor_email"] == A and change["reason"] == "Khách yêu cầu qua điện thoại"
    assert "Ga Hà Nội" in change["before_json"] and "Cầu Giấy" in change["after_json"]


# 2. Invalid address or unsupported field is rejected -------------------------------------------------------
@pytest.mark.parametrize("changes,code", [
    ({"destination": "zzzz không có địa chỉ này zzzz"}, 422),
    ({"destination": "Đà Nẵng"}, 422),
    ({"dispatch_status": "accepted"}, 422),
    ({"booking_id": "x"}, 422),
    ({"vehicle_type": "limousine"}, 422),
    ({"passengers": 40}, 422),
    ({"pickup_time": "hôm qua"}, 422),
    ({}, 422),
])
def test_invalid_changes_are_rejected_without_side_effects(ops, changes, code):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    before = booking_row(w)
    response = act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=before["booking_revision"],
                   changes=changes, reason="Thử", confirmed=True)
    assert response.status_code == code, response.text
    assert booking_row(w) == before
    assert detail(w, task["task_id"])["task"]["version"] == v and detail(w, task["task_id"])["booking_changes"] == []


def test_change_requires_explicit_confirmation_and_reason(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    for body in ({"confirmed": False, "reason": "x"}, {"reason": "x"}, {"confirmed": True, "reason": ""}):
        response = act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=rev,
                       changes={"vehicle_type": "oto_7_cho"}, **body)
        assert response.status_code == 422, response.text
    assert booking_row(w)["vehicle_type"] == "oto_4_cho"


def test_editing_from_the_new_booking_task_does_not_resolve_unrelated_tasks(ops):
    w = ops
    w["runner"].post_booking_turn("Cho tôi gặp nhân viên")
    task = task_of(w)
    v = claim(w, task)
    response = act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=booking_row(w)["booking_revision"],
                   changes={"vehicle_type": "oto_7_cho", "passengers": 5}, reason="Khách đi đông hơn", confirmed=True)
    assert response.status_code == 200 and response.json()["task_resolved"] is False
    assert detail(w, task["task_id"])["task"]["status"] != "resolved"
    assert task_of(w, "follow_up", "human")["status"] == "open"
    assert booking_row(w)["vehicle_type"] == "oto_7_cho"


# 3/4/5. Cancellation: confirm, reject, customer request alone -------------------------------------------
def test_customer_request_alone_never_cancels(ops):
    w = ops
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    assert booking_row(w)["status"] == "confirmed"
    s = summary(w)
    assert s["booking_status"] == "booked" and s["cancellation"] == "pending" and "đơn chưa thay đổi" in s["text"]


def test_operator_confirms_cancellation(ops):
    w = ops
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    task = task_of(w, "follow_up", "cancel")
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    response = act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev,
                   reason="Khách xác nhận hủy qua điện thoại", confirmed=True)
    assert response.status_code == 200, response.text
    row = booking_row(w)
    assert row["status"] == "canceled" and row["booking_revision"] == rev + 1 and row["dispatch_status"] == "not_integrated"
    view = detail(w, task["task_id"])
    assert view["task"]["outcome"] == "cancel_completed"
    assert view["booking_changes"][-1]["action"] == "cancel" and view["booking_changes"][-1]["reason"].startswith("Khách xác nhận")
    assert task_of(w)["status"] != "resolved"                                  # the new-booking task is not silently closed
    s = summary(w)
    assert s["booking_status"] == "canceled" and s["cancellation"] == "canceled" and "đã được nhân viên hủy" in s["text"]
    assert "đã được nhân viên hủy" in w["runner"].post_booking_turn("Xe tới chưa?")


def test_operator_rejects_cancellation_with_reason(ops):
    w = ops
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    task = task_of(w, "follow_up", "cancel")
    v = claim(w, task)
    assert act(w, A, task["task_id"], "reject_request", version=v, reason="").status_code == 422
    response = act(w, A, task["task_id"], "reject_request", version=v, reason="Khách gọi lại và muốn giữ đơn")
    assert response.status_code == 200, response.text
    assert booking_row(w)["status"] == "confirmed"
    view = detail(w, task["task_id"])
    assert view["task"]["outcome"] == "declined" and view["booking_changes"][-1]["action"] == "reject_cancel"
    s = summary(w)
    assert s["booking_status"] == "booked" and s["cancellation"] == "declined" and "không được chấp nhận" in s["text"]
    assert "Khách gọi lại" not in json.dumps(s, ensure_ascii=False)          # internal reasons stay internal


def test_only_change_or_cancel_requests_can_be_rejected(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    assert act(w, A, task["task_id"], "reject_request", version=v, reason="x").status_code == 409


# 6. Duplicate submissions ----------------------------------------------------------------------------------
def test_retry_with_same_key_applies_once(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    body = dict(version=v, booking_revision=rev, changes={"vehicle_type": "oto_7_cho"}, reason="Đổi xe", confirmed=True)
    first = act(w, A, task["task_id"], "modify_booking", key="same", **body)
    second = act(w, A, task["task_id"], "modify_booking", key="same", **body)
    assert first.status_code == second.status_code == 200 and first.json() == second.json()
    assert booking_row(w)["booking_revision"] == rev + 1
    assert len(detail(w, task["task_id"])["booking_changes"]) == 1
    third = act(w, A, task["task_id"], "modify_booking", **body)                  # new key, stale versions
    assert third.status_code == 409 and booking_row(w)["booking_revision"] == rev + 1


# 7. Concurrent operators -------------------------------------------------------------------------------------
def test_concurrent_mutations_have_exactly_one_winner(ops):
    w = ops
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    task = task_of(w, "follow_up", "cancel")
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    calls = [("cancel_booking", dict(reason="Hủy", confirmed=True)),
             ("modify_booking", dict(changes={"vehicle_type": "oto_7_cho"}, reason="Đổi", confirmed=True))] * 3
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda c: act(w, A, task["task_id"], c[0], version=v, booking_revision=rev, **c[1]).status_code, calls))
    assert codes.count(200) == 1 and set(codes) <= {200, 409}
    assert booking_row(w)["booking_revision"] == rev + 1
    assert len(detail(w, task["task_id"])["booking_changes"]) == 1


def test_stale_booking_revision_is_rejected(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    assert act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=rev - 1,
               changes={"vehicle_type": "oto_7_cho"}, reason="x", confirmed=True).status_code == 409
    assert act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev + 5,
               reason="x", confirmed=True).status_code == 409
    assert booking_row(w)["status"] == "confirmed" and booking_row(w)["vehicle_type"] == "oto_4_cho"


# 8. Mutation failure does not resolve the task ---------------------------------------------------------------
def test_failed_mutation_leaves_task_and_booking_unchanged(ops, monkeypatch):
    w = ops
    w["runner"].post_booking_turn("Hủy đơn giúp tôi")
    task = task_of(w, "follow_up", "cancel")
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    import src.services.booking_operations as operations
    with monkeypatch.context() as patch:
        patch.setattr(operations, "_audit", Mock(side_effect=sqlite3.OperationalError("disk I/O error")))
        with pytest.raises(sqlite3.OperationalError):
            act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev, reason="Hủy", confirmed=True, key="fail-1")
    assert booking_row(w)["status"] == "confirmed" and booking_row(w)["booking_revision"] == rev
    view = detail(w, task["task_id"])
    assert view["task"]["status"] == "assigned" and view["task"]["version"] == v and view["task"]["outcome"] is None
    retry = act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev, reason="Hủy", confirmed=True, key="fail-1")
    assert retry.status_code == 200 and booking_row(w)["status"] == "canceled"   # the failed attempt left no idempotency record


# 9. Unauthorized operator cannot change booking --------------------------------------------------------------
def test_unauthorized_or_unassigned_operators_cannot_mutate(ops, monkeypatch):
    w = ops
    task = task_of(w)
    v = claim(w, task, A)
    rev = booking_row(w)["booking_revision"]
    body = dict(version=v, booking_revision=rev, changes={"vehicle_type": "oto_7_cho"}, reason="x", confirmed=True)
    assert act(w, B, task["task_id"], "modify_booking", **body).status_code == 409             # not the assignee
    assert act(w, B, task["task_id"], "cancel_booking", version=v, booking_revision=rev, reason="x", confirmed=True).status_code == 409
    client, headers = w["ops"][A]
    assert client.post(f"/api/dashboard/tasks/{task['task_id']}/modify_booking", json=body,
                       headers={"Origin": "http://testserver", "Idempotency-Key": "nocsrf"}).status_code == 403
    assert client.post(f"/api/dashboard/tasks/{task['task_id']}/modify_booking", json=body,
                       headers={**headers, "Origin": "https://evil.test", "Idempotency-Key": "origin"}).status_code == 403
    anonymous = TestClient(w["app"])
    assert anonymous.post(f"/api/dashboard/tasks/{task['task_id']}/cancel_booking", json=body,
                          headers={"Origin": "http://testserver", "Idempotency-Key": "anon"}).status_code == 401
    anonymous.close()
    as_customer = w["customer"].post(f"/api/dashboard/tasks/{task['task_id']}/cancel_booking", json=body,
                                     headers={"Origin": "http://testserver", "Idempotency-Key": "cust"})
    assert as_customer.status_code == 401                                       # customer cookies carry no operator power
    monkeypatch.setattr(settings, "DASHBOARD_ALLOWED_EMAILS", B)                                   # A removed from the allowlist
    assert act(w, A, task["task_id"], "modify_booking", **body).status_code == 401
    assert booking_row(w)["vehicle_type"] == "oto_4_cho" and booking_row(w)["status"] == "confirmed"


# 10/11. Customer sees updates after authenticated reload; reference is not a credential --------------------
def test_customer_summary_reflects_operator_actions_after_reload(ops):
    w = ops
    s = summary(w)
    assert s["operator_confirmation_required"] is True and s["accepted_changes"] == []
    w["runner"].post_booking_turn("Đổi điểm đến sang 12 Cầu Giấy, Hà Nội")
    change = task_of(w, "follow_up", "change")
    v = claim(w, change)
    act(w, A, change["task_id"], "modify_booking", version=v, booking_revision=booking_row(w)["booking_revision"],
        changes={"destination": "12 Cầu Giấy, Hà Nội"}, reason="Khách đổi điểm đến", confirmed=True)
    new = task_of(w)
    v = claim(w, new)
    act(w, A, new["task_id"], "resolve", version=v, outcome="confirmed_with_customer")
    s = summary(w)
    assert "Cầu Giấy" in s["destination"] and s["accepted_changes"][0]["fields"] == ["destination"]
    assert s["operator_confirmation_required"] is False and "đã được nhân viên xác nhận" in s["text"]
    assert "Nhân viên đã cập nhật điểm đến" in s["text"] and s["follow_ups"] == [{"request_kind": "change", "status": "resolved"}]
    raw = w["customer"].get("/api/customer/booking").text
    assert "Khách đổi điểm đến" not in raw and "before" not in raw and "actor" not in raw
    assert not any(word in raw.lower() for word in FORBIDDEN)


def test_reference_and_other_accounts_never_unlock_the_summary(ops):
    w = ops
    reference = booking_row(w)["customer_reference"]
    guess = TestClient(w["app"])
    guess.cookies.set("parrotgo_customer", reference)
    assert guess.get("/api/customer/booking").status_code in (401, 404)
    _, other, _ = identity(w["store"], "other", "0911111111")
    guess.cookies.set("parrotgo_account", other)
    assert guess.get("/api/customer/booking").status_code == 404
    guess.close()


# 12. Canceled booking is terminal ---------------------------------------------------------------------------
def test_canceled_booking_cannot_be_modified_or_canceled_again(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    rev = booking_row(w)["booking_revision"]
    response = act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev, reason="Khách hủy", confirmed=True)
    assert response.status_code == 200
    v, rev = response.json()["version"], response.json()["booking_revision"]
    assert act(w, A, task["task_id"], "modify_booking", version=v, booking_revision=rev,
               changes={"vehicle_type": "oto_7_cho"}, reason="x", confirmed=True).status_code == 409
    assert act(w, A, task["task_id"], "cancel_booking", version=v, booking_revision=rev, reason="x", confirmed=True).status_code == 409
    assert booking_row(w)["booking_revision"] == rev and booking_row(w)["vehicle_type"] == "oto_4_cho"
    assert "đã được nhân viên hủy" in w["runner"].post_booking_turn("Đổi điểm đến sang 12 Cầu Giấy")
    with sqlite3.connect(w["path"]) as conn:                 # no follow-up is recorded against a canceled booking
        assert conn.execute("select count(*) from operator_tasks where kind='follow_up'").fetchone() == (0,)


# 13/14. Existing flows stay compatible ----------------------------------------------------------------------
def test_existing_task_actions_and_booking_flow_are_unchanged(ops):
    w = ops
    task = task_of(w)
    v = claim(w, task)
    v = act(w, A, task["task_id"], "note", version=v, text="Đã gọi khách").json()["version"]
    assert act(w, A, task["task_id"], "resolve", version=v, outcome="confirmed_with_customer").status_code == 200
    with sqlite3.connect(w["path"]) as conn:
        assert conn.execute("select count(*), status, dispatch_status from bookings").fetchone() == (1, "confirmed", "not_integrated")
        assert conn.execute("select count(*) from operator_tasks where kind='new_booking'").fetchone() == (1,)
