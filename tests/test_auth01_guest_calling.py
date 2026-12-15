"""AUTH-01 (test-first): frictionless guest calling; operator OAuth stays mandatory. Offline, no live providers.

Proposed contract (not implemented yet):
- CUSTOMER_GUEST_CALLING_ENABLED (default False). When on, POST /api/livekit/token works without the contact form:
  same Origin + X-Customer-Request checks, per-IP guest limit, one active call per guest, call-scoped cookie.
- Guest identity/room are random server values; client-supplied phone/name never become identity or account.
- Production may run guest calling with CUSTOMER_AUTH_ENABLED=false, but dashboard OAuth (4 allowlisted Google
  emails, Google credentials, HTTPS origins, live mode) stays required."""

import base64
import json

import pytest
from fastapi.testclient import TestClient

from src.config import Settings, settings
from tests.test_account_admin import env, login, operator  # noqa: F401  (fixture re-export)

ORIGIN = {"Origin": "http://testserver", "X-Customer-Request": "1"}


def _claims(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


@pytest.fixture
def guest(env, monkeypatch):
    """Production-like customer gate (customer_required() is True in production) with guest calling enabled."""
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "CUSTOMER_AUTH_ENABLED", False)
    if "CUSTOMER_GUEST_CALLING_ENABLED" in type(settings).model_fields:   # absent before implementation: RED below
        monkeypatch.setattr(settings, "CUSTOMER_GUEST_CALLING_ENABLED", True)
    return env


def _call(client, **body):
    return client.post("/api/livekit/token", json=body, headers=ORIGIN)


# ---------------------------------------------------------------- 1, 4, 5: guest call, room scope, expiry


def test_1_anonymous_customer_can_request_a_voice_call(guest):
    _store, _admission, _runtime, client, _now = guest
    response = _call(client)
    assert response.status_code == 200, response.text
    assert response.json()["room_name"].startswith("parrotgo-call-")


def test_4_guest_token_is_scoped_to_one_room_without_admin_grants(guest):
    _store, _admission, _runtime, client, _now = guest
    body = _call(client).json()
    video = _claims(body["token"])["video"]
    assert video["room"] == body["room_name"] and video.get("roomJoin") is True
    assert not any(video.get(k) for k in ("roomAdmin", "roomCreate", "roomList", "roomRecord", "ingressAdmin", "hidden", "agent"))
    assert body["identity"].startswith("guest-") and len(body["identity"]) >= len("guest-") + 32


def test_5_guest_token_is_short_lived(guest):
    _store, _admission, _runtime, client, _now = guest
    claims = _claims(_call(client).json()["token"])
    assert 0 < claims["exp"] - claims.get("nbf", claims["exp"] - 60) <= 60


# ---------------------------------------------------------------- 2, 3, 8, 9: isolation and authorization


def test_2_guest_cannot_access_the_operator_dashboard(guest):
    _store, _admission, _runtime, client, _now = guest
    assert _call(client).status_code == 200
    for path in ("/api/dashboard/calls", "/api/dashboard/readiness", "/api/dashboard/metrics"):
        assert client.get(path).status_code in (401, 403), path


def test_3_guest_cannot_reach_another_guests_call(guest):
    _store, _admission, runtime, client, _now = guest
    from src.web.application import create_app
    first = _call(client).json()
    other = TestClient(create_app(runtime))
    try:
        assert _call(other).status_code == 200
        assert other.delete("/api/livekit/reservations/" + first["room_name"], headers=ORIGIN).status_code in (403, 404)
        restored = other.post("/api/customer/restore", json={"access_token": "guessed-" + first["room_name"]}, headers=ORIGIN)
        assert restored.status_code in (401, 403, 404)
    finally:
        other.close()


def test_8_client_supplied_identity_cannot_impersonate_an_operator(guest):
    _store, _admission, _runtime, client, _now = guest
    body = _call(client, name="operator-admin", phone="0900000001").json()
    assert body["identity"].startswith("guest-")
    metadata = json.loads(_claims(body["token"]).get("metadata") or "{}")
    assert metadata.get("phone") in (None, "") and "operator" not in json.dumps(metadata)


def test_9_cancel_requires_the_callers_own_call_cookie(guest):
    _store, _admission, runtime, client, _now = guest
    from src.web.application import create_app
    assert _call(client).status_code == 200
    stranger = TestClient(create_app(runtime))
    try:
        assert stranger.post("/api/customer/cancel", json={}, headers=ORIGIN).status_code in (401, 403, 404)
    finally:
        stranger.close()


# ---------------------------------------------------------------- 6, 7: abuse and replay bounds


def test_6_per_ip_guest_limit_stops_unlimited_calls(guest):
    _store, admission, runtime, client, now = guest
    from src.web.application import create_app
    statuses = []
    for _ in range(8):
        browser = TestClient(create_app(runtime))
        try:
            response = _call(browser)
            statuses.append(response.status_code)
            if response.status_code == 200:
                browser.delete("/api/livekit/reservations/" + response.json()["room_name"], headers=ORIGIN)
        finally:
            browser.close()
    assert 429 in statuses and statuses.index(429) <= 6          # limited before the 7th call from one IP
    limited = statuses.index(429)
    assert all(s == 429 for s in statuses[limited:])


def test_6b_guest_call_requires_customer_origin_and_request_header(guest):
    _store, _admission, _runtime, client, _now = guest
    assert client.post("/api/livekit/token", json={}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/livekit/token", json={}, headers={"Origin": "http://testserver"}).status_code == 403


def test_7_one_active_call_per_guest_and_no_replay_after_end(guest):
    _store, _admission, _runtime, client, _now = guest
    first = _call(client)
    assert first.status_code == 200
    assert _call(client).status_code == 409                      # same guest cookie: one active call
    assert client.delete("/api/livekit/reservations/" + first.json()["room_name"], headers=ORIGIN).status_code == 200
    replay = client.post("/api/customer/restore", json={"access_token": first.json().get("access_token", "")}, headers=ORIGIN)
    assert replay.status_code in (401, 403, 404, 409, 410)


# ---------------------------------------------------------------- 10: production startup


PRODUCTION = dict(APP_ENV="production", DASHBOARD_ENABLED=True, DASHBOARD_MODE="live",
                  DASHBOARD_ALLOWED_EMAILS="a@example.test,b@example.test,c@example.test,d@example.test",
                  GOOGLE_CLIENT_ID="placeholderKEY-client", GOOGLE_CLIENT_SECRET="fake-secret-long-enough",
                  DASHBOARD_ORIGIN="https://ops.example.test", CUSTOMER_ORIGIN="https://call.example.test",
                  DEBUG=False, SERVICE_AREA_MODE="pilot", SERVICE_AREA_PROVINCES="Hà Nội")


def test_10_production_accepts_guest_calling_while_operator_oauth_stays_mandatory():
    Settings(**PRODUCTION, CUSTOMER_AUTH_ENABLED=False, CUSTOMER_GUEST_CALLING_ENABLED=True)
    with pytest.raises(ValueError):
        Settings(**{**PRODUCTION, "GOOGLE_CLIENT_SECRET": ""}, CUSTOMER_AUTH_ENABLED=False, CUSTOMER_GUEST_CALLING_ENABLED=True)
    with pytest.raises(ValueError):
        Settings(**{**PRODUCTION, "DASHBOARD_ALLOWED_EMAILS": "a@example.test"}, CUSTOMER_AUTH_ENABLED=False,
                 CUSTOMER_GUEST_CALLING_ENABLED=True)


def test_10b_production_without_guest_flag_still_requires_customer_contact_auth():
    with pytest.raises(ValueError):
        Settings(**PRODUCTION, CUSTOMER_AUTH_ENABLED=False)
    assert Settings.model_fields.get("CUSTOMER_GUEST_CALLING_ENABLED") is not None
    assert Settings.model_fields["CUSTOMER_GUEST_CALLING_ENABLED"].default is False
