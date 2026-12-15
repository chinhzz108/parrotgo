"""Test evidence integrity and isolation rather than provider behavior."""

import base64
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.testing import store
from src.testing.api import router
from src.testing.catalog import CASES

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l9sAAAAASUVORK5CYII="


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path / "acceptance")
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        yield client


def new_case(client, case="M01"):
    data = client.post("/api/testing/runs", json={"tester": "Người thử"}).json()
    path = f"/api/testing/runs/{data['id']}/cases/{case}"
    assert client.post(path + "/begin", json={}).status_code == 200
    return data, path


def test_catalog_has_five_manual_and_sixteen_voice_cases(client):
    rows = client.get("/api/testing/catalog").json()["cases"]
    assert len(rows) == len({r["id"] for r in rows}) == 21
    assert sum(r["suite"] == "manual" for r in rows) == 5
    assert sum(r["suite"] == "voice" for r in rows) == 16
    assert all(r["turns"] and r["expected"] and r["checks"] for r in rows)
    assert sum(r["suite"] == "voice" and r.get("booking_expected") for r in rows) >= 12
    bookings = [r for r in rows if r["suite"] == "voice" and r.get("booking_expected")]
    assert len({len(r["turns"]) for r in bookings}) >= 3
    assert any("giá cước" in t.lower() for r in bookings for t in r["turns"])
    assert any("loại xe" in t.lower() for r in bookings for t in r["turns"])
    assert any("đổi điểm đón" in t.lower() for r in bookings for t in r["turns"])
    assert any("đổi điểm đến" in t.lower() for r in bookings for t in r["turns"])


def test_atomic_save_recovers_from_transient_windows_reader_lock(tmp_path, monkeypatch):
    from pathlib import Path
    original = Path.replace
    attempts = []

    def replace(self, target):
        attempts.append(target)
        if len(attempts) == 1:
            raise PermissionError("Windows sharing violation")
        return original(self, target)

    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(store.time, "sleep", lambda delay: None)
    target = tmp_path / "run.json"
    store._atomic(target, '{"saved": true}')
    assert json.loads(target.read_text()) == {"saved": True}


def test_not_run_is_preserved_and_path_traversal_rejected(client):
    data, path = new_case(client)
    assert all(r["status"] == "NOT_RUN" for id, r in data["cases"].items())
    with pytest.raises(ValueError):
        store.run_dir("../secrets")
    assert client.post(path.replace("M01", "not-a-case") + "/begin", json={}).status_code == 400
    assert client.get("/api/testing/runs/invalid").status_code == 400


def test_web_verdict_requires_actual_evidence_screenshot_and_checks(client):
    data, path = new_case(client)
    verdict = {"status": "PASS", "actual": "Quan sát thật", "checks": {"0": True, "1": True, "2": True}}
    assert client.post(path + "/finish", json=verdict).status_code == 400
    assert client.post(path + "/events", json={"type": "http_text_turn", "data": {"bot_response": "Xin chào"}}).status_code == 200
    assert client.post(path + "/finish", json=verdict).status_code == 400
    assert client.post(path + "/screenshots", json={"png": PNG}).status_code == 200
    incomplete = {**verdict, "checks": {"0": True}}
    assert client.post(path + "/finish", json=incomplete).status_code == 400
    assert client.post(path + "/finish", json=verdict).status_code == 200
    assert client.post(path + "/events", json={"type": "tamper", "data": {}}).status_code == 400
    assert client.post(path + "/begin", json={}).status_code == 400


def test_voice_cannot_pass_with_text_replay(client):
    data, path = new_case(client, "V01")
    client.post(path + "/events", json={"type": "http_text_turn", "data": {"bot_response": "OK"}})
    client.post(path + "/screenshots", json={"png": PNG})
    verdict = {"status": "PASS", "actual": "Kết quả", "checks": {"0": True, "1": True, "2": True}}
    assert client.post(path + "/finish", json=verdict).status_code == 400
    client.post(path + "/events", json={"type": "call_start", "data": {"pipeline": "livekit"}})
    client.post(path + "/events", json={"type": "turn_event", "data": {"bot_response": "Đã nhận"}})
    assert client.post(path + "/finish", json=verdict).status_code == 200


def test_blocked_can_report_missing_mic_without_execution(client):
    data, path = new_case(client, "V16")
    result = client.post(path + "/finish", json={"status": "BLOCKED", "actual": "Không có microphone"})
    assert result.status_code == 200
    assert result.json()["cases"]["V16"]["status"] == "BLOCKED"


def test_bundle_preserves_transcripts_images_and_separate_database(client):
    data, path = new_case(client)
    client.post(path + "/events", json={"type": "turn", "data": {"user_message": "Đón tôi ở Hà Nội", "booking_state": {"booking_id": "test-123"}}})
    shot = client.post(path + "/screenshots", json={"png": PNG}).json()["file"]
    db = store.test_db(data["id"], "M01")
    from src.db.sqlite_manager import SQLiteManager
    SQLiteManager(db_path=db)
    response = client.get(f"/api/testing/runs/{data['id']}/bundle")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert {"run.json", "results.csv", "report.md", shot, "M01/bookings.sqlite3"} <= set(archive.namelist())
        report = archive.read("report.md").decode("utf-8")
        assert "Đón tôi ở Hà Nội" in report and "test-123" in report
        assert ".env" not in archive.namelist()
        assert json.loads(archive.read("run.json"))["cases"]["M02"]["status"] == "NOT_RUN"
    image_response = client.get(f"/api/testing/runs/{data['id']}/screenshot", params={"file": shot})
    assert image_response.content == base64.b64decode(PNG)
    assert client.get(f"/api/testing/runs/{data['id']}/screenshot", params={"file": "../../.env"}).status_code == 404


def test_rejects_invalid_and_oversized_evidence(client):
    data, path = new_case(client)
    assert client.post(path + "/screenshots", json={"png": "not base64"}).status_code == 400
    assert client.post(path + "/screenshots", json={"png": base64.b64encode(b"not PNG").decode()}).status_code == 400
    assert client.post(path + "/events", json={"type": "note", "data": {"text": "x" * 100_001}}).status_code == 400


def test_cli_does_not_require_browser_screenshot(client):
    data = store.create("CLI tester", "cli")
    store.begin(data["id"], "M04")
    store.event(data["id"], "M04", {"type": "cli_turn", "data": {"bot_response": "Hủy"}})
    data = store.finish(data["id"], "M04", "FAIL", "Không chuyển trạng thái canceled", {})
    assert data["cases"]["M04"]["status"] == "FAIL"


def test_database_summary_is_read_only_and_per_case(client):
    data, path = new_case(client)
    summary = client.get(path + "/database").json()
    assert summary == {"exists": False, "booking_count": 0, "bookings": []}
    assert not (store.run_dir(data["id"]) / "M01" / "bookings.sqlite3").exists()
    from src.db.sqlite_manager import SQLiteManager
    db_path = store.test_db(data["id"], "M01")
    db = SQLiteManager(db_path=db_path)
    db.start_session(session_id="synthetic", phone="0900000000", name="Test", session_city=None, timezone="Asia/Ho_Chi_Minh", started_at=store.timestamp())
    summary = client.get(path + "/database").json()
    assert summary["exists"] and summary["booking_count"] == 0
    assert summary["sessions"][0]["session_id"] == "synthetic"
    assert store.database_summary(data["id"], "M02")["exists"] is False


def test_web_session_uses_test_database_and_rejects_bad_context(client, monkeypatch):
    from src.web.application import create_app
    from src.web.runtime import WebRuntime
    from src.services.admission import Admission
    runtime = WebRuntime(admission_store=Admission(store.ROOT / "admission.sqlite3"))
    data, path = new_case(client)
    created = []

    class Runner:
        session_id = None

        def __init__(self, **kwargs):
            created.append(kwargs)

        def start_new_session(self):
            return "isolated-test-session"

    runtime.runner_factory = Runner
    with TestClient(create_app(runtime)) as web:
        response = web.post("/api/sessions", json={"test_run": data["id"], "test_case": "M01"})
        assert response.status_code == 200
        assert created[-1]["db_path"] == str(store.run_dir(data["id"]) / "M01" / "bookings.sqlite3")
        assert web.post("/api/sessions", json={"test_run": "../bad", "test_case": "M01"}).status_code == 400
        assert web.post("/api/sessions", json={"test_run": data["id"]}).status_code == 400
        assert web.get("/testing").status_code == 200
    runtime.sessions.pop("isolated-test-session", None)


def test_locked_csv_does_not_fail_committed_events_or_export_stale_report(client, monkeypatch):
    data, path = new_case(client)
    original = store._atomic

    def locked_csv(target, content):
        if target.name == "results.csv":
            raise PermissionError("File held open by desktop application")
        return original(target, content)

    monkeypatch.setattr(store, "_atomic", locked_csv)
    response = client.post(path + "/events", json={"type": "turn", "data": {"text": "evidence survived CSV lock"}})
    assert response.status_code == 200
    saved = store.load(data["id"])
    assert saved["cases"]["M01"]["events"][-1]["data"]["text"] == "evidence survived CSV lock"
    client.post(path + "/finish", json={"status": "BLOCKED", "actual": "current observation despite locked CSV"})
    response = client.get(f"/api/testing/runs/{data['id']}/bundle")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "current observation despite locked CSV" in archive.read("results.csv").decode("utf-8-sig")
        assert "evidence survived CSV lock" in archive.read("report.md").decode("utf-8")


def test_canonical_file_write_error_returns_json_service_error(client, monkeypatch):
    data, path = new_case(client)
    original = store._atomic

    def locked_json(target, content):
        if target.name == "run.json":
            raise PermissionError("Locked canonical evidence")
        return original(target, content)

    monkeypatch.setattr(store, "_atomic", locked_json)
    response = client.post(path + "/events", json={"type": "turn", "data": {}})
    assert response.status_code == 503
    assert isinstance(response.json()["detail"], str)
    assert store.load(data["id"])["cases"]["M01"]["events"] == []
