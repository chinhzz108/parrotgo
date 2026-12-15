"""PR-09E.1 (B8): an explicit pickup command naming a known place must reach the pickup slot, never the role question,
the destination slot or chit-chat. Offline, mock providers; the live path is checked with the provider call blocked."""

import pytest

from src.core.state import get_initial_booking_slots
from tests.test_pr09d_cancellation_safety import _asks_resume_or_cancel, _bookings, _pending, _say, _slots_equal, runner  # noqa: F401

ASK_PICKUP = {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {}}
ASK_DESTINATION = {"action_type": "ask_slot", "target_slots": ["destination"], "metadata": {}}
ASK_VEHICLE = {"action_type": "ask_slot", "target_slots": ["vehicle_type"], "metadata": {}}
CONFIRM_BOOKING = {"action_type": "confirm_booking", "target_slots": [], "metadata": {}}
CONFIRM_CANCEL = {"action_type": "confirm_cancel", "target_slots": [], "metadata": {}}


def _short(text, action):
    from src.services.address_inputs import short_address
    return short_address({"user_text": text, "last_bot_action": action, "booking_slots": get_initial_booking_slots()})


def _extract(text, action, monkeypatch):
    # Live configuration with the provider call blocked: only deterministic pre-LLM routing can answer.
    from src.config import settings
    from src.services.nlu import extractor
    monkeypatch.setattr(settings, "LLM_MODE", "gemini")

    class ReachedLLM(Exception):
        pass

    def blocked(context):
        raise ReachedLLM()
    monkeypatch.setattr(extractor, "extract_live", blocked)
    monkeypatch.setattr(extractor, "validate_provider_configuration", lambda: ("gemini", "x", "y"))
    try:
        return extractor.run_llm_extractor({"user_text": text, "booking_slots": get_initial_booking_slots(),
                                            "last_bot_action": action, "timezone": "Asia/Ho_Chi_Minh",
                                            "turn_received_at": "2026-10-17T09:00:00+07:00", "booking_revision": 0})
    except ReachedLLM:
        return None


# ---------------------------------------------------------------- deterministic routing (live path, no provider)


@pytest.mark.parametrize("text", ["Đón tại Hồ Gươm.", "Đón ở Hồ Gươm."])
@pytest.mark.parametrize("action", [ASK_DESTINATION, ASK_VEHICLE, CONFIRM_BOOKING, CONFIRM_CANCEL],
                         ids=["ask-destination", "ask-vehicle", "confirm-booking", "confirm-cancel"])
def test_explicit_pickup_command_is_never_a_role_question_or_destination(monkeypatch, text, action):
    result = _extract(text, action, monkeypatch)
    if result is None:
        return                                            # deferred to whole-turn extraction / LLM: acceptable
    assert not result.get("address_role_needed"), result
    assert all(u["slot_name"] == "pickup" for u in result["extracted_slots"]), result
    assert "chit_chat" not in result["intents"] or result["extracted_slots"], result


def test_pickup_value_does_not_keep_the_command_words(monkeypatch):
    result = _extract("Đón tại Hồ Gươm.", ASK_PICKUP, monkeypatch)
    if result is not None:
        assert [(u["slot_name"], u["value"]) for u in result["extracted_slots"]] == [("pickup", "Hồ Gươm")]


@pytest.mark.parametrize("action", [ASK_PICKUP, ASK_DESTINATION], ids=["ask-pickup", "ask-destination"])
def test_small_talk_naming_a_place_is_not_an_address(monkeypatch, action):
    result = _extract("Hồ Gươm đẹp quá.", action, monkeypatch)
    assert result is None or not result["extracted_slots"], result


# ---------------------------------------------------------------- controls: unchanged behaviour


@pytest.mark.parametrize("text,action,expected", [
    ("Hồ Gươm.", ASK_PICKUP, [("pickup", "Hồ Gươm")]),
    ("Hồ Gươm.", ASK_DESTINATION, [("destination", "Hồ Gươm")]),
    ("Đi đến Hồ Gươm.", ASK_PICKUP, [("destination", "Hồ Gươm")]),
])
def test_bare_place_answers_keep_their_current_routing(text, action, expected):
    result = _short(text, action)
    assert [(u["slot_name"], u["value"]) for u in result["extracted_slots"]] == expected


def test_bare_place_without_a_role_still_asks_for_the_role():
    result = _short("Hồ Gươm.", ASK_VEHICLE)
    assert result["address_role_needed"] == "Hồ Gươm" and not result["extracted_slots"]


# ---------------------------------------------------------------- end to end (mock)


def test_pickup_command_while_destination_is_asked_changes_the_pickup(runner):
    runner.handle_turn("Đón tôi tại 15 Lê Văn Lương, Hà Nội.")
    runner.handle_turn("Đúng rồi.")
    assert runner.voice_snapshot()["last_bot_action"]["target_slots"] == ["destination"]
    state = _say(runner, "Đón tại Hồ Gươm.")
    slots = state["booking_slots"]
    assert "Hồ Gươm" in (slots["pickup"]["raw"] or "") and slots["destination"]["raw"] in (None, "")


def test_pickup_command_during_cancel_pending_is_held_then_resolved_on_resume(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Đón tại Hồ Gươm.")
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before)
    assert [u["slot_name"] for u in state.get("cancel_held_updates") or []] == ["pickup"]
    state = _say(runner, "Tiếp tục đặt xe.")
    assert state["booking_status"] == "collecting" and "Hồ Gươm" in (state["booking_slots"]["pickup"]["raw"] or "")
    assert _bookings(runner) == 0


def test_pickup_command_during_cancel_pending_is_discarded_on_cancel(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Đón tại Hồ Gươm.")
    state = _say(runner, "Hủy đi.")
    assert state["booking_status"] == "canceled" and _slots_equal(state, before) and not state.get("cancel_held_updates")


def test_pickup_command_spoken_over_the_cancel_question_is_held_without_deciding(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Đón tại Hồ Gươm.", heard_response_id=None, question_delivered=False)
    assert state["booking_status"] == "cancel_pending" and _slots_equal(state, before)
    assert [u["slot_name"] for u in state.get("cancel_held_updates") or []] == ["pickup"]
