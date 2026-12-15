"""PR-09A: "đổi sang/thành X" while an address is being asked changes only the slot X names. Offline, mock providers."""

import pytest

from src.cli.runner import SessionRunner


@pytest.fixture
def runner(tmp_path):
    r = SessionRunner(phone="0900000901", name="Khách thử", db_path=str(tmp_path / "pr09a.db"))
    r.start_new_session()
    return r


def _slots(runner):
    return runner.voice_snapshot()["booking_slots"]


def _asking_pickup(runner):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    action = runner.voice_snapshot()["last_bot_action"]
    assert action["action_type"] == "ask_slot" and action["target_slots"] == ["pickup"]
    before = _slots(runner)
    assert before["pickup"]["status"] == "empty" and before["pickup"]["raw"] is None
    return before


def _pickup_untouched(slots):
    assert slots["pickup"]["status"] == "empty" and slots["pickup"]["raw"] is None


def test_change_to_vehicle_updates_only_the_vehicle(runner):
    before = _asking_pickup(runner)
    runner.handle_turn("Đổi sang xe 7 chỗ.")
    slots = _slots(runner)
    assert slots["vehicle_type"]["value"] == "oto_7_cho"
    _pickup_untouched(slots)
    assert slots["destination"] == before["destination"] and slots["passengers"] == before["passengers"]


def test_change_to_time_updates_only_the_pickup_time(runner):
    before = _asking_pickup(runner)
    runner.handle_turn("Đổi sang 8 giờ sáng mai.")
    slots = _slots(runner)
    assert slots["pickup_time"]["value"] and slots["pickup_time"]["value"].endswith("T08:00:00+07:00")
    _pickup_untouched(slots)
    assert slots["vehicle_type"] == before["vehicle_type"] and slots["passengers"] == before["passengers"]


def test_change_to_passenger_count_updates_only_the_passengers(runner):
    before = _asking_pickup(runner)
    runner.handle_turn("Đổi thành 3 người.")
    slots = _slots(runner)
    assert slots["passengers"]["value"] == 3
    _pickup_untouched(slots)
    assert slots["vehicle_type"] == before["vehicle_type"] and slots["destination"] == before["destination"]


@pytest.mark.parametrize("utterance,place", [("Đổi sang Hồ Gươm.", "Hồ Gươm"), ("Đổi sang Hoàng Mai.", "Hoàng Mai")])
def test_change_to_a_place_still_updates_the_asked_address(runner, utterance, place):
    _asking_pickup(runner)
    runner.handle_turn(utterance)
    assert _slots(runner)["pickup"]["raw"] == place


def test_change_to_vehicle_keeps_an_existing_pickup(runner):
    runner.handle_turn("Đón tôi tại Hồ Gươm.")
    pickup = _slots(runner)["pickup"]
    assert pickup["raw"] and pickup["status"] != "empty"
    action = runner.voice_snapshot()["last_bot_action"]
    assert action["target_slots"] == ["pickup"]          # the bot is still asking about the pickup
    runner.handle_turn("Đổi sang xe 7 chỗ.")
    slots = _slots(runner)
    assert slots["vehicle_type"]["value"] == "oto_7_cho" and slots["pickup"]["raw"] == pickup["raw"]


def test_extractor_routes_change_requests_to_their_own_slot():
    from src.core.state import get_initial_booking_slots
    from src.services.address_dialogue import focused_reply
    context = {"booking_slots": get_initial_booking_slots(), "booking_revision": 0,
               "last_bot_action": {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {}}}
    for text in ("Đổi sang xe 7 chỗ.", "Đổi sang 8 giờ sáng mai.", "Đổi thành 3 người.", "Chuyển sang 7 chỗ, đón ở Hồ Gươm.",
                 "Đổi sang chiều nay.", "Đổi sang 8h.", "Đổi sang ngày mai."):
        reply = focused_reply({**context, "user_text": text})
        assert reply is None or not any(u["slot_name"] == "pickup" for u in reply["extracted_slots"]), text
    for text, place in (("Đổi sang Hồ Gươm.", "Hồ Gươm"), ("Đổi sang Hoàng Mai.", "Hoàng Mai"),
                        ("Đổi sang Bến xe Mỹ Đình.", "Bến xe Mỹ Đình"), ("Đổi sang số 8 Tràng Tiền.", "số 8 Tràng Tiền")):
        reply = focused_reply({**context, "user_text": text})
        assert [(u["slot_name"], u["value"]) for u in reply["extracted_slots"]] == [("pickup", place)], text
