"""PR-08K: stopovers in the Hà Nội-only pilot. Offline, synthetic data; scope is exactly "Hà Nội".

The base trip is genuinely ready to book (check_is_ready_to_book is True), so each case isolates the stopover.
"""

import pytest

from src.config import settings
from src.core.validators import check_is_ready_to_book
from tests.test_pr08e_hanoi_pilot import HN, _booked, _pending

HP = ("Thành phố Hải Phòng", {"lat": 20.8449, "lng": 106.6881})


@pytest.fixture
def hanoi_only(monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)


def _stopover(province, coords, verification):
    return {"address": {
        "status": "confirmed", "raw": "Điểm dừng thử", "formatted": "Điểm dừng thử", "address_name": "Điểm dừng thử",
        "components": {"ward": "Phường Thử", "province_city": province}, "coords": coords,
        "service_area_allowed": True, "requires_confirmation": False, "needs_pickup_detail": False,
        "location_precision": "poi",
        "resolution_provenance": [{"verification": verification, "reason": None}] if verification else [],
    }}


def _ready_trip(tmp_path, stopover):
    runner, candidate = _pending(tmp_path, HN, HN)
    slots = candidate["booking_slots"]
    for role in ("pickup", "destination"):
        slots[role]["location_precision"] = "poi"
    slots["vehicle_type"]["status"] = "confirmed"
    slots["pickup_time"] = {"value": "now", "raw": "bây giờ", "anchored_at": None, "status": "confirmed"}
    slots["stopovers"] = [stopover]
    return runner, candidate


@pytest.mark.parametrize("province,coords,verification", [
    (*HP, "verified"),                  # outside Hà Nội, even with a positive verification
    (None, HN[1], "verified"),          # Hà Nội coordinates but no province evidence: never assumed Hà Nội
    (*HN, None),                        # inside Hà Nội but no verification record
    (*HN, "unverified"),                # inside Hà Nội, latest verification negative
], ids=["outside-hanoi", "missing-province", "no-verification", "unverified"])
def test_unsafe_stopover_blocks_readiness_and_booking(tmp_path, hanoi_only, province, coords, verification):
    from src.core.nodes.persistence import persistence_node
    runner, candidate = _ready_trip(tmp_path, _stopover(province, coords, verification))
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] != "booked" and out["booking_id"] is None and not out["is_terminal"]
    assert _booked(tmp_path) == 0
    if verification == "verified":
        # Scope failures are caught before booking readiness, not only by persistence.
        assert not check_is_ready_to_book(candidate["booking_slots"], candidate["turn_received_at"])


def test_verified_hanoi_stopover_still_books(tmp_path, hanoi_only):
    from src.core.nodes.persistence import persistence_node
    runner, candidate = _ready_trip(tmp_path, _stopover(*HN, "verified"))
    assert check_is_ready_to_book(candidate["booking_slots"], candidate["turn_received_at"])
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] == "booked" and out["booking_id"] and _booked(tmp_path) == 1
