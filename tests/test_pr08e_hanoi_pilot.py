"""PR-08E: V4.1 Hanoi pilot. Nationwide search, auto-booking only for verified Hà Nội pickup and destination.

Offline, synthetic data only; the scope comes from configuration, never from the resolver.
"""

import copy
import sqlite3
from pathlib import Path

import pytest

from src.config import Settings, settings
from tests.test_pr08c_integration import live, resolve, row  # noqa: F401  (fixture re-export)

ROOT = Path(__file__).resolve().parents[1]
HN = ("Thành phố Hà Nội", {"lat": 21.0285, "lng": 105.8542})
BN = ("Tỉnh Bắc Ninh", {"lat": 21.1861, "lng": 106.0763})
PROD = dict(_env_file=None, LLM_MODE="mock", MAP_MODE="mock", RAG_ENABLED=False, APP_ENV="production",
            DASHBOARD_ENABLED=True, DASHBOARD_MODE="live", CUSTOMER_AUTH_ENABLED=True,
            CUSTOMER_ORIGIN="https://c4-app-t016.parrotgo.me", DASHBOARD_ORIGIN="https://dashboard.parrotgo.me",
            GOOGLE_CLIENT_ID="fake", GOOGLE_CLIENT_SECRET="fake", DEBUG=False,
            DASHBOARD_ALLOWED_EMAILS="a@example.test,b@example.test,c@example.test,d@example.test")


@pytest.fixture
def hanoi(monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)


# ---------------------------------------------------------------- configuration


def test_the_hanoi_pilot_configuration_starts_in_production():
    s = Settings(**PROD, SERVICE_AREA_MODE="pilot", SERVICE_AREA_PROVINCES="Hà Nội", ADDRESS_VERIFICATION_ENABLED=True)
    from src.services.admin_normalizer import parse_service_area
    assert parse_service_area(s.SERVICE_AREA_PROVINCES) == ({"ha noi"}, [])


@pytest.mark.parametrize("extra,message", [
    ({}, "must be declared"),                                                                   # mode missing
    ({"SERVICE_AREA_MODE": "pilot", "ADDRESS_VERIFICATION_ENABLED": True}, "known provinces"),   # list missing
    ({"SERVICE_AREA_MODE": "pilot", "SERVICE_AREA_PROVINCES": "Hanoi", "ADDRESS_VERIFICATION_ENABLED": True}, "known provinces"),
    ({"SERVICE_AREA_MODE": "pilot", "SERVICE_AREA_PROVINCES": "Hà Nội", "ADDRESS_VERIFICATION_ENABLED": False},
     "ADDRESS_VERIFICATION_ENABLED"),
])
def test_production_fails_closed_without_an_explicit_valid_scope(extra, message):
    with pytest.raises(ValueError, match=message):
        Settings(**PROD, **extra)


def test_production_example_declares_the_hanoi_pilot():
    lines = (ROOT / "deploy/production.env.example").read_text(encoding="utf-8").splitlines()
    assert {"SERVICE_AREA_MODE=pilot", "SERVICE_AREA_PROVINCES=Hà Nội", "ADDRESS_VERIFICATION_ENABLED=true"} <= set(lines)


def test_scope_extends_to_several_provinces_by_configuration_only(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội, Bắc Ninh")
    assert service_area.serviceable_provinces() == {"ha noi", "bac ninh"}


def test_shared_resolver_code_does_not_name_hanoi():
    for path in ("src/services/service_area.py", "src/services/vietmap_v4.py", "src/core/validators.py", "src/core/nodes/persistence.py"):
        assert "Hà Nội" not in (ROOT / path).read_text(encoding="utf-8"), path


# ---------------------------------------------------------------- route matrix at booking time


def _pending(tmp_path, pickup, destination, verification=("verified", "verified")):
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=str(tmp_path / "pilot.db"))
    runner.start_new_session()
    runner.handle_turn("chào em")
    state = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
    slots = copy.deepcopy(state["booking_slots"])
    for target, (province, coords), check in zip(("pickup", "destination"), (pickup, destination), verification):
        slots[target].update(status="confirmed", raw="Điểm thử", formatted="Điểm thử", address_name="Điểm thử",
                             components={"ward": "Phường Thử", "province_city": province}, coords=coords,
                             service_area_allowed=True, requires_confirmation=False,
                             resolution_provenance=[{"verification": check, "reason": None}] if check else [])
    slots["vehicle_type"]["value"] = "oto_4_cho"
    slots["pickup_time"]["value"] = slots["pickup_time"].get("value") or "ngay"
    candidate = {**state, "booking_slots": slots, "booking_status": "booking_pending", "turn_index": state["turn_index"] + 1,
                 "final_response_text": "Dạ em đặt xe ạ.", "messages": [{"role": "bot", "content": "Dạ em đặt xe ạ."}]}
    return runner, candidate


def _booked(tmp_path):
    with sqlite3.connect(str(tmp_path / "pilot.db")) as conn:
        return conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]


@pytest.mark.parametrize("pickup,destination,booked", [(HN, HN, True), (HN, BN, False), (BN, HN, False), (BN, BN, False)],
                         ids=["HN-HN", "HN-BN", "BN-HN", "BN-BN"])
def test_hanoi_pilot_route_matrix(tmp_path, hanoi, pickup, destination, booked):
    from src.core.nodes.persistence import persistence_node
    runner, candidate = _pending(tmp_path, pickup, destination)
    out = persistence_node(candidate, db_manager=runner.db)
    assert (out["booking_status"] == "booked") is booked and _booked(tmp_path) == int(booked)
    if not booked:
        assert out["final_response_text"].startswith("Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này.")


@pytest.mark.parametrize("verification", [(None, "verified"), ("verified", None), ("unverified", "verified")],
                         ids=["pickup-no-record", "destination-no-record", "pickup-unverified"])
def test_hanoi_addresses_without_a_positive_verification_are_not_booked(tmp_path, hanoi, verification):
    from src.core.nodes.persistence import persistence_node
    runner, candidate = _pending(tmp_path, HN, HN, verification)
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] != "booked" and out["booking_id"] is None and _booked(tmp_path) == 0


def test_missing_province_is_not_assumed_to_be_hanoi(tmp_path, hanoi):
    from src.core.nodes.persistence import persistence_node
    runner, candidate = _pending(tmp_path, (None, HN[1]), HN)       # Hanoi coordinates, but no province evidence
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] != "booked" and _booked(tmp_path) == 0


def test_resolver_never_appends_hanoi_to_a_query_without_province(live, hanoi):
    http = live(default_rows=[row("Vincom Plaza", "a", ward="Phường Cầu Giấy"),
                              row("Vincom Plaza", "b", city="Tỉnh Bắc Ninh", ward="Phường Kinh Bắc")])
    out = resolve("Vincom Plaza")
    texts = [key for endpoint, key in http.calls if endpoint == "autocomplete"]
    assert texts and not any("Hà Nội" in t for t in texts)
    assert out["slot"]["clarification_kind"] == "city" and not out["slot"].get("service_area_allowed")


# ---------------------------------------------------------------- customer-facing content


def test_landing_page_advertises_the_pilot_scope_not_nationwide(monkeypatch, hanoi):
    import asyncio
    from src.web.routes.pages import serve_landing
    body = asyncio.run(serve_landing()).body.decode("utf-8")
    assert "ParrotGo hiện hỗ trợ đặt xe trong khu vực Hà Nội. Chúng tôi sẽ từng bước mở rộng sang các tỉnh, thành khác." in body
    assert "toàn quốc" not in body


def test_landing_page_unchanged_outside_pilot(monkeypatch):
    import asyncio
    from src.web.routes.pages import NATIONWIDE_CLAIM, serve_landing
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", None)
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    assert NATIONWIDE_CLAIM in (ROOT / "src/web/static/landing.html").read_text(encoding="utf-8")
    assert str(asyncio.run(serve_landing()).path).endswith("landing.html")


def test_call_screen_does_not_claim_nationwide():
    assert "toàn quốc" not in (ROOT / "src/web/static/js/app.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("dashboard", [True, False])
def test_out_of_area_reply_is_the_approved_text(monkeypatch, dashboard):
    from src.services.templates import out_of_area_text
    monkeypatch.setattr(settings, "DASHBOARD_ENABLED", dashboard)
    expected = ("Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại địa điểm "
                "hoặc để em chuyển tổng đài viên hỗ trợ ạ." if dashboard else
                "Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại địa điểm giúp em ạ.")
    assert out_of_area_text() == expected


def test_coverage_answers_follow_the_pilot(hanoi):
    from src.services.service_area import coverage_answer, service_label
    assert service_label() == "Hà Nội"
    assert coverage_answer("Tổng đài có hỗ trợ ở Bắc Ninh không?") == "Tổng đài chưa hỗ trợ tại Bắc Ninh ạ."
    assert coverage_answer("Tổng đài có hỗ trợ ở Hà Nội không?") == "Tổng đài có hỗ trợ tại Hà Nội ạ."
