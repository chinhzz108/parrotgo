"""Product readiness phase 1: PG reference everywhere, reload recovery for the owner, text post-booking support.
Offline: real runner, SQLite, FastAPI and voice controller with a fake LiveKit session."""
import asyncio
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

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32}")
PG = re.compile(r"PG-[0-9A-F]{12}")


@pytest.fixture
def world(mock_runtime, tmp_path, monkeypatch):
    for key, value in {"APP_ENV": "local", "CUSTOMER_AUTH_ENABLED": True, "DASHBOARD_MODE": "live",
                       "CUSTOMER_ORIGIN": "http://testserver", "DASHBOARD_ORIGIN": "http://testserver",
                       "DASHBOARD_ALLOWED_EMAILS": "operator@example.test", "VOICE_SHORT_ENDPOINT_SECONDS": .005,
                       "VOICE_ADDRESS_ENDPOINT_SECONDS": .005, "ANSWER_WAIT_SECONDS": 100,
                       "VOICE_FILLER_DELAY_SECONDS": .01}.items():
        monkeypatch.setattr(settings, key, value)
    path = tmp_path / "db.sqlite3"
    SQLiteManager(str(path)); migrate_dashboard(str(path))
    store = DashboardStore(path)
    account, secret, csrf = identity(store, "owner")
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0900000000", name="Customer", db_path=str(path), account_id=account)
    runner.start_new_session()
    call = store.create_call(runner.session_id, "room-p1")
    from src.services.dashboard_auth import digest
    with store._connection(write=True) as conn:
        conn.execute("UPDATE dashboard_calls SET account_id=?,owner_auth_hash=? WHERE call_id=?",
                     (account, digest(secret), call["call_id"]))
    from src.services.dashboard_transport import DemoTransport
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    app = create_app(WebRuntime(dashboard_store=store, dashboard_transport=DemoTransport(), admission_store=Mock()))
    client = TestClient(app)
    client.cookies.set("parrotgo_account", secret)
    client.cookies.set("parrotgo_customer", call["access_token"])
    yield {"store": store, "runner": runner, "call": call, "client": client, "app": app, "path": path, "account": account}
    client.close()


def _book(runner):
    _to_summary(runner)
    reply, state = _say(runner, "Đúng rồi")
    assert state["booking_status"] == "booked", reply
    return reply, state


def _rows(path, sql, args=()):
    with sqlite3.connect(path) as conn:
        return conn.execute(sql, args).fetchall()


# --- 1/2: PG reference, never the UUID ------------------------------------------------------------------

def test_confirmation_and_support_replies_use_the_persisted_pg_reference(world):
    runner = world["runner"]
    reply, state = _book(runner)
    [(reference,)] = _rows(world["path"], "select customer_reference from bookings")
    assert PG.fullmatch(reference) and reference == state["booking_reference"]
    assert reference in reply and state["booking_id"] not in reply and not UUID.search(reply)
    for text in ("Xe tới chưa?", "Đúng rồi", "Hủy đơn giúp tôi", "Giá bao nhiêu?"):
        answer = runner.post_booking_turn(text)
        assert reference in answer and not UUID.search(answer), answer


def test_client_payloads_carry_the_reference_not_the_uuid(world):
    from src.web.presentation import extract_booking_state
    from src import livekit_agent
    runner = world["runner"]
    _, state = _book(runner)
    for payload in (extract_booking_state(runner), livekit_agent.extract_booking_state(runner)):
        assert "booking_id" not in payload and payload["booking_reference"] == state["booking_reference"]
        assert state["booking_id"] not in json.dumps(payload, ensure_ascii=False)


def test_booking_result_event_and_ack_use_the_reference(world):
    from src.services.voice_controller import VoiceController
    from tests.test_voice_controller import Session
    runner = world["runner"]
    _, state = _book(runner)

    async def exercise():
        session, events = Session(), []
        c = VoiceController(session, runner, events.append)
        session.controller = c
        c.delivery.required = True
        c.notify_terminal(state)
        [result] = [e for e in events if e.get("type") == "booking_result"]
        assert "booking_id" not in result and result["booking_reference"] == state["booking_reference"]
        assert state["booking_id"] not in json.dumps(result, ensure_ascii=False)
        c.on_booking_result_ack({"result_id": result["result_id"], "booking_reference": "PG-000000000000"})
        assert not c.terminal_delivery["acknowledged"]                      # a different reference is ignored
        c.on_booking_result_ack({"result_id": "forged", "booking_reference": result["booking_reference"]})
        assert not c.terminal_delivery["acknowledged"]                      # the random result id fences the ack
        c.on_booking_result_ack({"result_id": result["result_id"], "booking_reference": result["booking_reference"]})
        assert c.terminal_delivery["acknowledged"]
        await c.aclose()
    asyncio.run(exercise())


# --- 3: reload recovery for the authenticated owner only ------------------------------------------------

def test_owner_recovers_a_read_only_summary_after_reload(world):
    client, runner = world["client"], world["runner"]
    assert client.get("/api/customer/booking").status_code == 404           # nothing booked yet
    _, state = _book(runner)
    before = _rows(world["path"], "select * from bookings")
    response = client.get("/api/customer/booking")
    assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
    summary = response.json()
    assert summary["booking_reference"] == state["booking_reference"] and summary["booking_status"] == "booked"
    assert summary["dispatch_status"] == "not_integrated" and "15 Lê Văn Lương" in summary["pickup"]
    assert "chờ nhân viên xác nhận" in summary["text"] and "chưa có tài xế" in summary["text"].lower()
    raw = response.text
    assert state["booking_id"] not in raw and "booking_id" not in raw and not UUID.search(raw)
    assert not any(word in raw.lower() for word in FORBIDDEN)
    assert _rows(world["path"], "select * from bookings") == before                     # read-only
    assert client.get("/api/customer/booking").json() == summary                        # reload again: identical


def test_other_users_guests_and_reference_holders_get_nothing(world, monkeypatch):
    store, client, runner = world["store"], world["client"], world["runner"]
    _, state = _book(runner)
    app = world["app"]
    anonymous = TestClient(app)
    assert anonymous.get("/api/customer/booking").status_code == 404                    # no cookies at all
    stranger = TestClient(app)
    _, other_secret, _ = identity(store, "stranger", "0911111111")
    stranger.cookies.set("parrotgo_account", other_secret)
    stranger.cookies.set("parrotgo_customer", world["call"]["access_token"])           # even with the call link
    assert stranger.get("/api/customer/booking").status_code == 404
    link_only = TestClient(app)
    link_only.cookies.set("parrotgo_customer", world["call"]["access_token"])           # call link, no account
    assert link_only.get("/api/customer/booking").status_code == 401
    guessing = TestClient(app)
    guessing.cookies.set("parrotgo_account", client.cookies.get("parrotgo_account"))
    guessing.cookies.set("parrotgo_customer", state["booking_reference"])               # the PG code is not a key
    assert guessing.get("/api/customer/booking").status_code == 404
    for c in (anonymous, stranger, link_only, guessing):
        c.close()
    monkeypatch.setattr(settings, "CUSTOMER_AUTH_ENABLED", False)                       # no account system: no summary
    assert client.get("/api/customer/booking").status_code == 404


def test_guest_calls_never_recover_booking_details(world, monkeypatch):
    store = world["store"]
    monkeypatch.setattr(settings, "CUSTOMER_GUEST_CALLING_ENABLED", True)
    _book(world["runner"])
    with store._connection(write=True) as conn:                                          # make it a guest call
        conn.execute("UPDATE dashboard_calls SET account_id=NULL WHERE call_id=?", (world["call"]["call_id"],))
    assert world["client"].get("/api/customer/booking").status_code == 404


def test_summary_reports_pending_follow_up_without_claiming_cancellation(world):
    client, runner = world["client"], world["runner"]
    _book(runner)
    runner.post_booking_turn("Hủy đơn giúp tôi")
    summary = client.get("/api/customer/booking").json()
    assert summary["booking_status"] == "booked" and summary["follow_ups"] == [{"request_kind": "cancel", "status": "open"}]
    assert "hủy đơn đang chờ nhân viên xem; đơn chưa thay đổi" in summary["text"]
    assert _rows(world["path"], "select status, dispatch_status from bookings") == [("confirmed", "not_integrated")]


# --- 4/5: text post-booking questions through the real dispatcher -----------------------------------------

def test_text_questions_after_booking_get_truthful_status_and_one_follow_up(world):
    from src.services.dashboard_text import dispatch_one_async, enqueue
    from src.services.voice_controller import VoiceController
    from tests.test_voice_controller import Session, eventually
    store, runner, call_id = world["store"], world["runner"], world["call"]["call_id"]
    _, state = _book(runner)

    async def exercise():
        session, events = Session(), []
        c = VoiceController(session, runner, events.append)
        session.controller = c
        c.terminal = True
        c.notify_terminal(state)
        c.terminal_delivery["finished"] = True
        c.terminal_callback = lambda reason="x": None
        assert c.enter_support_mode()

        async def type_message(message_id, text, repeats=1):
            before = len(session.speeches)
            for _ in range(repeats):                         # retried submit / duplicate delivery
                enqueue(store, call_id, "customer:" + call_id, "customer", message_id, text)
                await dispatch_one_async(store, call_id, c)
            await eventually(lambda: len(session.speeches) > before)
            session.speeches[-1][2].finish()
            await eventually(lambda: c.playback is None)
            for _ in range(3):
                await dispatch_one_async(store, call_id, c)  # nothing left to dispatch
            await asyncio.sleep(.05)
            assert len(session.speeches) == before + 1
            return session.speeches[-1][0]

        status = await type_message("m-status", "Xe tới chưa?", repeats=3)
        assert state["booking_reference"] in status and "chưa có thông tin tài xế" in status
        assert not any(word in status.lower() for word in FORBIDDEN) and not UUID.search(status)
        assert c.text_mode and c.support_mode
        follow = await type_message("m-staff", "Cho tôi gặp nhân viên", repeats=2)
        assert "đã ghi nhận yêu cầu gặp nhân viên" in follow
        again = await type_message("m-staff-2", "Cho tôi gặp nhân viên")         # a second, distinct request
        assert "đã ghi nhận" in again
        await c.aclose()
    asyncio.run(exercise())
    assert _rows(world["path"], "select count(*) from bookings") == [(1,)]
    assert _rows(world["path"], "select request_kind from operator_tasks where kind='follow_up'") == [("human",)]
    assert _rows(world["path"], "select count(*) from dashboard_text_messages where dispatched_at is null") == [(0,)]


def test_text_support_waits_longer_than_voice_but_still_ends(world, monkeypatch):
    from src.services.voice_controller import VoiceController
    from tests.test_voice_controller import Session, eventually
    monkeypatch.setattr(settings, "VOICE_POST_BOOKING_IDLE_SECONDS", .02)
    monkeypatch.setattr(settings, "VOICE_POST_BOOKING_TEXT_IDLE_SECONDS", .2)
    _, state = _book(world["runner"])

    async def exercise():
        session = Session()
        c = VoiceController(session, world["runner"], lambda e: None)
        session.controller = c
        closes = []
        c.terminal = True
        c.notify_terminal(state)
        c.terminal_delivery["finished"] = True
        c.terminal_callback = lambda reason="x": closes.append(reason)
        c.set_text_mode(True)
        assert c.enter_support_mode()
        await asyncio.sleep(.08)
        assert not closes                                    # the voice idle limit does not cut a typing customer
        await eventually(lambda: closes)
        assert closes == ["post-booking support idle"]
        await c.aclose()
    asyncio.run(exercise())


def test_concurrent_follow_up_requests_create_one_task(world):
    runner = world["runner"]
    _book(runner)
    with ThreadPoolExecutor(6) as pool:
        replies = list(pool.map(lambda _: runner.post_booking_turn("Hủy đơn giúp tôi"), range(6)))
    assert all("đã ghi nhận yêu cầu hủy đơn" in r for r in replies)
    assert _rows(world["path"], "select count(*) from operator_tasks where kind='follow_up'") == [(1,)]
    assert _rows(world["path"], "select count(*) from bookings") == [(1,)]
    assert world["client"].get("/api/customer/booking").json()["follow_ups"] == [{"request_kind": "cancel", "status": "open"}]
