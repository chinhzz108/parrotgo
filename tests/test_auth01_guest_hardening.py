"""AUTH-01 hardening: guest calling abuse, isolation, contact capture and booking ownership. Offline only.

Phone numbers are business contact data collected in the call, never authentication."""

import base64
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from src.config import Settings, settings
from tests.test_account_admin import env, login, operator  # noqa: F401  (fixture re-export)
from tests.test_auth01_guest_calling import ORIGIN, PRODUCTION, guest  # noqa: F401

FAKE = "0988888888"


def _claims(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def _browser(runtime, peer="203.0.113.10"):
    from src.web.application import create_app
    return TestClient(create_app(runtime), client=(peer, 50000))


def _call(client, headers=None):
    return client.post("/api/livekit/token", json={}, headers={**ORIGIN, **(headers or {})})


# ---------------------------------------------------------------- concurrency and capacity


def test_concurrent_guests_get_distinct_rooms_and_capacity_holds(guest, monkeypatch):
    _store, _admission, runtime, _client, _now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 50)
    browsers = [_browser(runtime, f"198.51.100.{i}") for i in range(6)]
    try:
        with ThreadPoolExecutor(6) as pool:
            responses = list(pool.map(_call, browsers))
        ok = [r.json() for r in responses if r.status_code == 200]
        assert len(ok) == settings.MAX_CONCURRENT_USERS                       # admission bound (4)
        assert {r.status_code for r in responses} <= {200, 429}
        assert len({c["room_name"] for c in ok}) == len({c["identity"] for c in ok}) == len(ok)
    finally:
        for b in browsers:
            b.close()


# ---------------------------------------------------------------- shared NAT / proxy and forged headers


def test_shared_nat_ip_is_limited_per_ip_not_per_browser(guest, monkeypatch):
    _store, _admission, runtime, _client, _now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 2)
    statuses = []
    for _ in range(3):                                                       # 3 browsers behind one NAT address
        b = _browser(runtime, "192.0.2.50")
        try:
            r = _call(b)
            statuses.append(r.status_code)
            if r.status_code == 200:
                b.delete("/api/livekit/reservations/" + r.json()["room_name"], headers=ORIGIN)
        finally:
            b.close()
    assert statuses == [200, 200, 429]
    other = _browser(runtime, "192.0.2.51")
    try:
        assert _call(other).status_code == 200                               # a different client IP is unaffected
    finally:
        other.close()


def test_forged_forwarded_for_from_an_untrusted_peer_does_not_bypass_the_limit(guest, monkeypatch):
    _store, _admission, runtime, _client, _now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 1)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_NETWORKS", "")
    codes = []
    for i in range(2):
        b = _browser(runtime, "192.0.2.60")
        try:
            r = _call(b, {"X-Forwarded-For": f"10.9.9.{i}"})
            codes.append(r.status_code)
            if r.status_code == 200:
                b.delete("/api/livekit/reservations/" + r.json()["room_name"], headers=ORIGIN)
        finally:
            b.close()
    assert codes == [200, 429]


def test_trusted_proxy_forwarded_clients_are_counted_separately(guest, monkeypatch):
    _store, _admission, runtime, _client, _now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 1)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_NETWORKS", "172.18.0.0/16")
    codes = []
    for client_ip in ("203.0.113.1", "203.0.113.2", "203.0.113.1"):
        b = _browser(runtime, "172.18.0.5")                                  # Caddy peer
        try:
            r = _call(b, {"X-Forwarded-For": client_ip})
            codes.append(r.status_code)
            if r.status_code == 200:
                b.delete("/api/livekit/reservations/" + r.json()["room_name"], headers=ORIGIN)
        finally:
            b.close()
    assert codes == [200, 200, 429]


def test_global_guest_ceiling_bounds_provider_cost_across_ips(guest, monkeypatch):
    _store, _admission, runtime, _client, _now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_GLOBAL", 3)
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 50)
    codes = []
    for i in range(5):
        b = _browser(runtime, f"198.51.100.{100 + i}")
        try:
            r = _call(b)
            codes.append(r.status_code)
            if r.status_code == 200:
                b.delete("/api/livekit/reservations/" + r.json()["room_name"], headers=ORIGIN)
        finally:
            b.close()
    assert codes == [200, 200, 200, 429, 429]
    assert "Retry-After" in r.headers


def test_limit_window_expires(guest, monkeypatch):
    _store, _admission, runtime, _client, now = guest
    monkeypatch.setattr(settings, "GUEST_CALLS_PER_IP", 1)
    for expected in (200, 429):
        b = _browser(runtime, "192.0.2.70")
        try:
            r = _call(b)
            assert r.status_code == expected
            if r.status_code == 200:
                b.delete("/api/livekit/reservations/" + r.json()["room_name"], headers=ORIGIN)
        finally:
            b.close()
    now[0] += settings.GUEST_LIMIT_WINDOW_SECONDS + 1
    b = _browser(runtime, "192.0.2.70")
    try:
        assert _call(b).status_code == 200
    finally:
        b.close()


# ---------------------------------------------------------------- cookie theft, replay, expiry, reconnect


def test_stolen_call_cookie_reaches_only_that_call_and_dies_with_it(guest):
    _store, _admission, runtime, _client, _now = guest
    victim = _browser(runtime, "192.0.2.80")
    thief = _browser(runtime, "192.0.2.81")
    try:
        call = _call(victim).json()
        assert _call(thief).status_code == 200                                # thief's own call
        stolen = call["access_token"]
        # A stolen secret maps to exactly one call; it grants no operator or listing access.
        assert thief.get("/api/dashboard/calls").status_code in (401, 403)
        assert victim.delete("/api/livekit/reservations/" + call["room_name"], headers=ORIGIN).status_code == 200
        replay = thief.post("/api/customer/restore", json={"access_token": stolen}, headers=ORIGIN)
        assert replay.status_code == 410                                      # ended call cannot be resumed
    finally:
        victim.close()
        thief.close()


def test_reconnect_while_active_is_refused_and_allowed_after_end(guest):
    _store, _admission, runtime, _client, _now = guest
    b = _browser(runtime, "192.0.2.90")
    try:
        first = _call(b)
        assert first.status_code == 200
        busy = _call(b)
        assert busy.status_code == 409 and busy.json()["detail"]["code"] == "guest_call_active"
        assert b.delete("/api/livekit/reservations/" + first.json()["room_name"], headers=ORIGIN).status_code == 200
        again = _call(b)
        assert again.status_code == 200 and again.json()["room_name"] != first.json()["room_name"]
        claims = _claims(again.json()["token"])
        assert claims["exp"] - claims["nbf"] <= 60
    finally:
        b.close()


def test_guest_call_cookie_is_httponly_and_never_in_the_url(guest):
    _store, _admission, runtime, _client, _now = guest
    b = _browser(runtime, "192.0.2.95")
    try:
        r = _call(b)
        cookie = r.headers.get("set-cookie", "")
        assert "HttpOnly" in cookie and "SameSite=lax" in cookie
        assert r.json()["access_token"] not in r.json()["url"]
    finally:
        b.close()


# ---------------------------------------------------------------- customer / operator separation and compatibility


def test_guest_never_gets_operator_grants_and_operator_routes_still_need_oauth(guest):
    _store, _admission, runtime, client, _now = guest
    call = _call(client).json()
    video = _claims(call["token"])["video"]
    assert video["room"] == call["room_name"] and not call["identity"].startswith(("operator-", "monitor-"))
    assert client.get("/api/dashboard/calls").status_code in (401, 403)
    session, _headers = operator(runtime, client)
    assert client.get("/api/dashboard/calls").status_code == 200               # OAuth operator unaffected


def test_signed_in_contact_account_keeps_its_flow_in_guest_mode(env, monkeypatch):
    _store, _admission, _runtime, client, _now = env
    monkeypatch.setattr(settings, "CUSTOMER_GUEST_CALLING_ENABLED", True)
    account, headers = login(client)
    created = client.post("/api/livekit/token", json={}, headers=headers)
    assert created.status_code == 200 and created.json()["identity"].startswith("customer-")
    assert created.json()["phone"] == account["phone"]


def test_guest_mode_off_keeps_production_contact_auth(env, monkeypatch):
    _store, _admission, _runtime, client, _now = env
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert settings.CUSTOMER_GUEST_CALLING_ENABLED is False
    assert client.post("/api/livekit/token", json={}, headers=ORIGIN).status_code == 401


def test_guest_calling_requires_dashboard_persistence():
    with pytest.raises(ValueError):
        Settings(APP_ENV="local", DASHBOARD_ENABLED=False, CUSTOMER_GUEST_CALLING_ENABLED=True)


def test_health_exposes_only_the_guest_flag(guest):
    _store, _admission, _runtime, client, _now = guest
    health = client.get("/api/health").json()
    assert health["customer_guest_calling"] is True


# ---------------------------------------------------------------- contact capture (deterministic)


@pytest.mark.parametrize("text,expected", [
    ("0912345678", "0912345678"),
    ("0912 345 678", "0912345678"),
    ("+84 912 345 678", "0912345678"),
    ("Số của tôi là 0912.345.678 nhé", "0912345678"),
    ("không chín một hai ba bốn năm sáu bảy tám", "0912345678"),
    ("đón tôi ở 15 Lê Văn Lương", None),                                   # an address is not a number
    ("091234567", None),                                                    # 9 digits
    ("xe 4 chỗ", None),
    ("", None),
])
def test_parse_contact_phone(text, expected):
    from src.services.contact_capture import parse_contact_phone
    assert parse_contact_phone(text) == expected


# ---------------------------------------------------------------- booking ownership through the real graph


def _runner(tmp_path, key, name="db.sqlite3"):
    """Guest mode requires the dashboard schema (v5 contact_phone columns), as in production."""
    from src.cli.runner import SessionRunner
    from src.db.dashboard_migrations import migrate_dashboard
    from src.db.sqlite_manager import SQLiteManager
    path = tmp_path / name
    if not path.exists():
        SQLiteManager(str(path)); migrate_dashboard(str(path))
    return SessionRunner(phone="", name="Quý khách", db_path=str(path), guest_key=key)


def _say(runner, text):
    state = runner.voice_snapshot()
    question = state.get("presented_question") or {}
    reply = runner.handle_turn(text, question.get("response_id"), True if question else None)
    return reply, runner.voice_snapshot()


def _ready_trip(runner):
    for text in ["Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.",
                 "Vâng, đúng rồi.", "Vâng, đúng rồi."]:
        reply, state = _say(runner, text)
    return reply, state


def _bookings(tmp_path, name="db.sqlite3"):
    with sqlite3.connect(tmp_path / name) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM bookings")]


@pytest.fixture
def mock_runtime(monkeypatch, tmp_path):
    for key, value in {"LLM_MODE": "mock", "MAP_MODE": "mock", "RAG_ENABLED": False,
                       "GEO_DATA_PATH": str(tmp_path / "places.json")}.items():
        monkeypatch.setattr(settings, key, value)


def test_guest_is_asked_for_a_contact_number_before_the_trip_confirmation(mock_runtime, tmp_path):
    r = _runner(tmp_path, "guest:call-a")
    r.start_new_session()
    reply, state = _ready_trip(r)
    assert state["last_bot_action"]["metadata"].get("type") == "ask_contact" and "số điện thoại" in reply
    assert state["booking_status"] != "booked" and _bookings(tmp_path) == []
    reply, state = _say(r, "Vâng, đúng rồi.")                              # no number given: still no booking
    assert state["booking_status"] != "booked" and _bookings(tmp_path) == []
    reply, state = _say(r, "0912 345 678")
    assert state["customer_phone"] == "0912345678" and "0912 345 678" in reply and "đúng chưa" in reply
    reply, state = _say(r, "Vâng, đúng rồi.")
    assert state["booking_status"] == "booked"
    [booking] = _bookings(tmp_path)
    assert booking["customer_phone"] == "guest:call-a" and booking["contact_phone"] == "0912345678"
    assert FAKE not in json.dumps(booking, ensure_ascii=False)


def test_unrelated_guests_with_the_same_number_are_not_merged(mock_runtime, tmp_path):
    keys = []
    for key in ("guest:call-b", "guest:call-c"):
        r = _runner(tmp_path, key)
        r.start_new_session()
        _ready_trip(r)
        _say(r, "0912345678")
        _say(r, "Vâng, đúng rồi.")
        keys.append(key)
    rows = _bookings(tmp_path)
    assert sorted(b["customer_phone"] for b in rows) == keys and {b["contact_phone"] for b in rows} == {"0912345678"}
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM customers WHERE phone IN ('0912345678', ?)", (FAKE,)).fetchone()[0] == 0


def test_persistence_never_books_a_guest_without_a_contact_number(mock_runtime, tmp_path):
    from src.core.nodes.persistence import persistence_node
    r = _runner(tmp_path, "guest:call-d")
    r.start_new_session()
    _ready_trip(r)
    state = r.voice_snapshot()
    state.update(booking_status="booking_pending", turn_index=state["turn_index"] + 1,   # any path that reaches booking
                 user_current_input="Vâng.")
    out = persistence_node(state, r.db)
    assert out["booking_status"] != "booked" and out["booking_id"] is None
    assert out["last_bot_action"]["metadata"]["type"] == "ask_contact" and _bookings(tmp_path) == []


def test_repeated_missing_contact_offers_support_instead_of_looping(mock_runtime, tmp_path):
    r = _runner(tmp_path, "guest:call-e")
    r.start_new_session()
    _ready_trip(r)
    for _ in range(3):
        reply, state = _say(r, "Tôi không muốn nói.")
    assert state["last_bot_action"]["metadata"].get("type") == "support_choice"
    assert _bookings(tmp_path) == []


def test_non_guest_sessions_are_unchanged(mock_runtime, tmp_path):
    from src.cli.runner import SessionRunner
    r = SessionRunner(phone="0900000123", name="Khách thử", db_path=str(tmp_path / "plain.sqlite3"))
    r.start_new_session()
    reply, state = _ready_trip(r)
    assert state["last_bot_action"]["action_type"] == "confirm_booking" and "Số điện thoại liên hệ" not in reply
    assert state.get("contact_required") is False


def test_guest_handoff_reaches_an_authorized_operator(guest):
    _store, _admission, runtime, client, _now = guest
    call = _call(client).json()
    handoff = client.post("/api/customer/handoff", json={}, headers={**ORIGIN, "Idempotency-Key": "guest-handoff-1"})
    assert handoff.status_code == 200, handoff.text
    stranger = _browser(runtime, "192.0.2.99")
    try:
        assert stranger.get(f"/api/dashboard/calls/{call['call_id']}").status_code in (401, 403)
    finally:
        stranger.close()
    session, _headers = operator(runtime, client)
    detail = client.get(f"/api/dashboard/calls/{call['call_id']}")
    assert detail.status_code == 200 and detail.json()["request"]["status"] == "waiting"
