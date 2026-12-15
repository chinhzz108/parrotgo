import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from src.testing import offline, store


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path / "acceptance")


def test_html_uses_actual_text_and_escapes_untrusted_markup():
    payload = {"user_message": '<script>alert("x")</script>', "bot_response": "Đúng địa chỉ\nXin xác nhận", "booking_state": {"booking_status": "collecting"}}
    page = offline.turn_html("M01", "Đặt xe", 1, payload, {"llm_mode": "cerebras", "model": "qwen-3.8-27b"})
    assert '<script>' not in page
    assert '&lt;script&gt;' in page
    assert 'Đúng địa chỉ\nXin xác nhận' in page
    assert 'CLI' in page and 'STT/TTS' in page
    assert 'id="user-subtitle-text"' in page
    assert 'class="captions-bubble"' in page
    assert 'class="action-svg hangup-svg"' in page
    assert 'class="screen active-call-screen speaking"' in page
    assert 'class="card"' not in page
    assert 'livekit-client.umd.min.js' not in page
    assert '<script src=' not in page
    assert (offline.WEB_STATIC / 'css' / 'style.css').read_text(encoding='utf-8') in page


def test_case_selection():
    assert len(offline.selected_cases("all")) == 21
    assert len(offline.selected_cases("manual")) == 5
    assert len(offline.selected_cases("voice")) == 16
    assert [c["id"] for c in offline.selected_cases("M04,V13,M04")] == ["M04", "V13"]
    with pytest.raises(ValueError):
        offline.selected_cases("M99")


def test_booking_verification_rejects_wrong_passenger_count(isolated, monkeypatch):
    r = store.create("Tester", "cli")
    store.begin(r["id"], "V01")
    store.event(r["id"], "V01", {"type": "cli_turn", "data": {
        "booking_state": {"booking_status": "booked", "booking_id": "id-1"}}})
    expected = r["cases"]["V01"]["definition"]["booking_assertions"]
    slots = {"vehicle_type": {"value": expected["vehicle_type"]},
             "passengers": {"value": expected["passengers"] + 1},
             "pickup": {"formatted": expected["pickup"]},
             "destination": {"formatted": expected["destination"]},
             "pickup_time": {"value": "now"}}
    monkeypatch.setattr(store, "database_summary", lambda *args: {
        "bookings": [{"booking_id": "id-1", "slots": slots}]})
    report = offline.verify_bookings(r["id"])
    assert report["voice_bookings_verified"] == 0
    assert report["results"][0]["checks"]["passengers"] is False
    slots["passengers"]["value"] = expected["passengers"]
    assert offline.verify_bookings(r["id"])["voice_bookings_verified"] == 1


@pytest.mark.parametrize("fault", [None, "unanswered", "missing_source", "changed_slot", "early_booking"])
def test_booking_verification_checks_questions_and_confirmation_order(isolated, monkeypatch, fault):
    from copy import deepcopy
    r = store.create("Tester", "cli")
    store.begin(r["id"], "V02")
    expected = r["cases"]["V02"]["definition"]["booking_assertions"]
    slots = {"vehicle_type": {"value": expected["vehicle_type"]},
             "passengers": {"value": expected["passengers"]},
             "pickup": {"formatted": expected["pickup"]},
             "destination": {"formatted": expected["destination"]},
             "pickup_time": {"value": "now"}}
    initial = {"booking_slots": deepcopy(slots)}
    if fault == "early_booking":
        initial["booking_id"] = "id-1"
    question = {"booking_slots": deepcopy(slots), "qa_response": {
        "success": fault != "unanswered", "source": None if fault == "missing_source" else "approved_faq",
        "answer_text": "Cước theo chính sách"}}
    if fault == "changed_slot":
        question["booking_slots"]["passengers"]["value"] = 1
    final = {"booking_slots": slots, "booking_status": "booked", "booking_id": "id-1"}
    for text, state in [("Đặt xe", initial), ("Giá cước như thế nào?", question), ("Đúng rồi.", final)]:
        store.event(r["id"], "V02", {"type": "cli_turn", "data": {
            "user_message": text, "booking_state": state}})
    monkeypatch.setattr(store, "database_summary", lambda *args: {
        "bookings": [{"booking_id": "id-1", "slots": slots}]})
    report = offline.verify_bookings(r["id"])
    assert report["voice_bookings_verified"] == (1 if fault is None else 0)
    assert len(report["results"][0]["questions"]) == 1


def test_render_only_never_calls_model_and_packages_html(isolated, monkeypatch):
    r = store.create("Tester", "cli")
    store.begin(r["id"], "M04")
    store.event(r["id"], "M04", {"type": "cli_turn", "data": {"user_message": "Hủy giúp tôi", "bot_response": "Đã hủy", "booking_state": {"booking_status": "canceled"}}})
    import src.cli.runner
    monkeypatch.setattr(src.cli.runner, "SessionRunner", lambda **kw: pytest.fail("Render must not replay provider calls"))
    images = offline.render_run(r["id"], images=False)
    assert len(images) == 1 and images[0]["png"] is None
    directory = store.run_dir(r["id"])
    assert "Hủy giúp tôi" in (directory / images[0]["html"]).read_text(encoding="utf-8")
    secret = directory / ".renderer-profile" / "private.json"
    secret.parent.mkdir(); secret.write_text("private")
    with zipfile.ZipFile(io.BytesIO(store.bundle(r["id"]))) as a:
        assert "index.html" in a.namelist()
        assert images[0]["html"] in a.namelist()
        assert not any(".renderer-profile" in name for name in a.namelist())


def test_execution_preserves_turns_stops_on_terminal_and_does_not_fake_pass(isolated, monkeypatch):
    import src.cli.runner
    received = []

    class Runner:
        def __init__(self, **kwargs):
            self.session_id = "test-session"
            self.last_latency_ms = {}
            self.terminal = False
            self.graph = SimpleNamespace(get_state=lambda config: SimpleNamespace(values={"booking_status": "canceled", "is_terminal": self.terminal}))

        def start_new_session(self):
            return self.session_id

        def is_session_terminal(self):
            return self.terminal

        def handle_turn(self, utterance):
            received.append(utterance)
            self.terminal = len(received) == 2
            return "Phản hồi thật từ runner"

    monkeypatch.setattr(src.cli.runner, "SessionRunner", Runner)
    run_id = offline.execute("M04", "Tester")
    result = store.load(run_id)["cases"]["M04"]
    turns = [e for e in result["events"] if e["type"] == "cli_turn"]
    assert len(turns) == 2
    assert turns[0]["data"]["user_message"] == received[0]
    assert turns[0]["data"]["bot_response"] == "Phản hồi thật từ runner"
    assert result["status"] == "RUNNING"
    assert any(e["type"] == "script_stopped" for e in result["events"])


def test_service_failure_is_recorded_and_remaining_cases_are_blocked(isolated, monkeypatch):
    import src.cli.runner
    received = []

    class Runner:
        def __init__(self, **kwargs):
            self.session_id = "failed-service"
            self.last_latency_ms = {}
            self.graph = SimpleNamespace(get_state=lambda config: SimpleNamespace(values={"booking_status": "collecting", "nlu_error": {"provider": "cerebras", "code": "provider_error"}}))

        def start_new_session(self):
            return self.session_id

        def is_session_terminal(self):
            return False

        def handle_turn(self, utterance):
            received.append(utterance)
            return "Dịch vụ chưa xử lý được"

    monkeypatch.setattr(src.cli.runner, "SessionRunner", Runner)
    run_id = offline.execute("M01,M04", "Tester")
    r = store.load(run_id)
    assert len(received) == 1
    assert r["cases"]["M01"]["status"] == r["cases"]["M04"]["status"] == "BLOCKED"
    assert r["cases"]["M04"]["events"] == []


def test_render_failure_keeps_html_and_reports_missing_png(isolated, monkeypatch):
    r = store.create("Tester", "cli")
    store.begin(r["id"], "M01")
    store.event(r["id"], "M01", {"type": "cli_turn", "data": {"user_message": "Khách", "bot_response": "Bot", "booking_state": {}}})
    monkeypatch.setattr(offline, "render_png", lambda *args: "Renderer unavailable")
    manifest = offline.render_run(r["id"])
    assert manifest[0]["png"] is None
    assert manifest[0]["render_error"] == "Renderer unavailable"
    assert (store.run_dir(r["id"]) / manifest[0]["html"]).exists()
