"""Check shared capacity, expiry, and API admission without calling providers."""

import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from src.services.admission import Admission, CapacityFull, TOKEN_TTL, VOICE_TTL, WEB_TTL


def test_parallel_clients_share_four_slots(tmp_path):
    path = tmp_path / "admission.sqlite3"
    def reserve(index):
        try:
            return Admission(path).reserve("web" if index % 2 else "pending_voice", 60)
        except CapacityFull:
            return None
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(reserve, range(24)))
    assert len([value for value in results if value]) == 4


def test_four_voice_rooms_claim_independently_and_release_capacity(tmp_path):
    path = tmp_path / 'voice-rooms.sqlite3'
    owner = Admission(path)
    rooms = [owner.reserve('pending_voice', TOKEN_TTL) for _ in range(4)]
    assert len(set(rooms)) == 4
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(pool.map(lambda room: Admission(path).claim_voice(room), rooms))
    assert all(owner.is_active(room, 'voice') for room in rooms)
    with pytest.raises(CapacityFull):
        owner.reserve('pending_voice', TOKEN_TTL)
    owner.release(rooms[0], 'voice')
    replacement = owner.reserve('pending_voice', TOKEN_TTL)
    assert owner.claim_voice(replacement)
    assert all(owner.is_active(room, 'voice') for room in rooms[1:])


def test_expiry_claim_and_release_are_fail_closed(tmp_path):
    now = [100.0]
    store = Admission(tmp_path / "slots.sqlite3", clock=lambda: now[0])
    room = store.reserve("pending_voice", TOKEN_TTL)
    assert store.claim_voice(room)
    assert not store.claim_voice(room)
    store.release(room, "pending_voice")
    assert store.is_active(room, "voice")
    now[0] += 30
    assert store.renew(room, "voice", VOICE_TTL)
    now[0] += VOICE_TTL + 1
    assert not store.renew(room, "voice", VOICE_TTL)
    assert not store.claim_voice(room)
    for _ in range(4):
        store.reserve("web", WEB_TTL)
    with pytest.raises(CapacityFull):
        store.reserve("pending_voice", TOKEN_TTL)


def test_validated_ended_call_lease_replacement_uses_same_capacity_transaction(tmp_path):
    store = Admission(tmp_path / 'replace.db')
    rooms = [store.reserve('pending_voice', TOKEN_TTL) for _ in range(4)]
    assert store.claim_voice(rooms[0])
    new = store.reserve('pending_voice', TOKEN_TTL, replaces=rooms[0])
    assert not store.renew(rooms[0], 'voice', VOICE_TTL)
    assert store.claim_voice(new)
    assert all(store.is_active(room, 'pending_voice') for room in rooms[1:])
    with pytest.raises(CapacityFull):
        store.reserve('pending_voice', TOKEN_TTL)


@pytest.fixture
def web(tmp_path, monkeypatch):
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    now = [100.0]
    store = Admission(tmp_path / "slots.sqlite3", clock=lambda: now[0])

    class Runner:
        session_id = None
        last_latency_ms = {}

        def __init__(self, **kwargs):
            pass

        def start_new_session(self):
            return uuid.uuid4().hex

        def is_session_terminal(self):
            return False

        def handle_turn(self, message):
            return "Xin chào"

        def voice_snapshot(self):
            return {}

    runtime = WebRuntime(admission_store=store, runner_factory=Runner)
    monkeypatch.setenv("LIVEKIT_API_KEY", "test-key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "test-secret-at-least-32-characters")
    with TestClient(create_app(runtime)) as client:
        yield client, store, now, runtime


def test_api_combines_chat_and_voice_and_frees_slots(web):
    client, store, now, server = web
    sessions = [client.post("/api/sessions", json={}).json()["session_id"] for _ in range(2)]
    rooms = [client.post("/api/livekit/token", json={}).json()["room_name"] for _ in range(2)]
    for endpoint in ("/api/sessions", "/api/livekit/token"):
        response = client.post(endpoint, json={})
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "30"
    assert client.delete(f"/api/sessions/{sessions[0]}").status_code == 200
    assert client.post("/api/sessions", json={}).status_code == 200
    assert store.claim_voice(rooms[0])
    client.delete(f"/api/livekit/reservations/{rooms[0]}")
    assert client.post("/api/sessions", json={}).status_code == 429
    client.delete(f"/api/livekit/reservations/{rooms[1]}")
    assert not store.claim_voice(rooms[1])
    assert client.post("/api/sessions", json={}).status_code == 200


def test_expired_session_cannot_process_and_heartbeat_keeps_live_session(web):
    client, store, now, server = web
    session = client.post("/api/sessions", json={}).json()["session_id"]
    now[0] += WEB_TTL - 1
    assert client.post(f"/api/sessions/{session}/heartbeat").status_code == 200
    now[0] += 2
    assert client.post(f"/api/sessions/{session}/turns", json={"message": "hello"}).status_code == 200
    now[0] += WEB_TTL + 1
    assert client.post(f"/api/sessions/{session}/turns", json={"message": "hello"}).status_code == 410
    assert session not in server.sessions


def test_failed_initialization_does_not_leak_slots(web, monkeypatch):
    client, store, now, server = web
    monkeypatch.setattr(server, "runner_factory", Mock(side_effect=RuntimeError("initialization failed")))
    for _ in range(5):
        with pytest.raises(RuntimeError, match="initialization failed"):
            client.post("/api/sessions", json={})
    for _ in range(4):
        store.reserve("web", WEB_TTL)


def test_expired_voice_token_reservation_returns_capacity(web):
    import jwt
    client, store, now, server = web
    tokens = [client.post("/api/livekit/token", json={}).json() for _ in range(4)]
    claims = jwt.decode(tokens[0]["token"], options={"verify_signature": False})
    assert claims["exp"] - claims["nbf"] == TOKEN_TTL
    assert client.post("/api/sessions", json={}).status_code == 429
    now[0] += TOKEN_TTL + 1
    assert not store.claim_voice(tokens[0]["room_name"])
    assert client.post("/api/sessions", json={}).status_code == 200


def test_terminal_session_cannot_call_provider_again(web, monkeypatch):
    client, store, now, server = web
    session = client.post("/api/sessions", json={}).json()["session_id"]
    runner = server.sessions[session]["runner"]
    monkeypatch.setattr(runner, "is_session_terminal", lambda: True)
    handle = Mock()
    monkeypatch.setattr(runner, "handle_turn", handle)
    assert client.post(f"/api/sessions/{session}/turns", json={"message": "hello"}).status_code == 409
    handle.assert_not_called()


def test_same_session_turns_are_serialized(web, monkeypatch):
    import threading
    import time

    client, _, _, runtime = web
    session = client.post("/api/sessions", json={}).json()["session_id"]
    runner = runtime.sessions[session]["runner"]
    counter_lock = threading.Lock()
    active = peak = 0

    def handle_turn(message):
        nonlocal active, peak
        with counter_lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.02)
        with counter_lock:
            active -= 1
        return "Xin chào"

    monkeypatch.setattr(runner, "handle_turn", handle_turn)
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda i: client.post(
            f"/api/sessions/{session}/turns", json={"message": f"turn {i}"}
        ), range(4)))
    assert all(response.status_code == 200 for response in responses)
    assert peak == 1
    assert len(runtime.sessions[session]["history"]) == 9


def test_failed_token_signing_releases_reservation(web, monkeypatch):
    from livekit import api
    client, store, now, server = web
    monkeypatch.setattr(api, "AccessToken", Mock(side_effect=ValueError("signing failed")))
    for _ in range(5):
        with pytest.raises(ValueError, match="signing failed"):
            client.post("/api/livekit/token", json={})
    for _ in range(4):
        store.reserve("web", WEB_TTL)


def test_voice_rejects_room_without_valid_reservation(monkeypatch):
    from src import livekit_agent as voice
    store = Mock()
    store.claim_voice.return_value = False
    monkeypatch.setattr(voice, "admission", store)
    ctx = SimpleNamespace(connect=AsyncMock(), room=SimpleNamespace(name="unreserved-room"),
                          shutdown=Mock(), wait_for_participant=AsyncMock())
    asyncio.run(voice.entrypoint(ctx))
    ctx.shutdown.assert_called_once()
    ctx.wait_for_participant.assert_not_called()
