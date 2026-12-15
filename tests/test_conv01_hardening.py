"""CONV-01 hardening: POI equivalence boundaries, entrance details, bounded repeats, consent separation and voice
timing. Offline: mock NLU/map, fake LiveKit session, synthetic data only."""

import asyncio

import pytest

from src.config import settings
from tests.test_conv01_dialogue_loops import CONFIRM_ACT, CONFIRM_Q, _pickup, _runner, _say, mock_runtime  # noqa: F401
from tests.test_voice_controller import controller, eventually, fast  # noqa: F401


def _verify(said, provider):
    from src.services import address_verification as av
    return av.verify_result(said, {"formatted": f"{provider}, Hà Nội", "components": {"province_city": "Hà Nội"}})["verification"]


# ---------------------------------------------------------------- mall vs residential development


@pytest.mark.parametrize("said,provider,expected", [
    ("Times City", "Vinhomes Times City", "verified"),                         # developer prefix: same development
    ("Ocean Park", "Vinhomes Ocean Park", "verified"),
    ("Ocean Park", "Vincom Mega Mall Ocean Park", "unverified"),               # mall is not the area
    ("Vincom Mega Mall Ocean Park", "Vinhomes Ocean Park", "unverified"),      # area is not the mall
    ("Vinhomes Ocean Park", "Vincom Mega Mall Ocean Park", "unverified"),
    ("Vincom Mega Mall Ocean Park", "Vincom Mega Mall Ocean Park", "verified"),
    ("Royal City", "Vincom Mega Mall Royal City", "unverified"),
    ("Bệnh viện Bạch Mai", "Nhà thuốc Bệnh viện Bạch Mai", "unverified"),      # PR-06M nested entity kept
    ("Lotte Center", "Lotte Mart Lotte Center", "unverified"),
])
def test_venue_equivalence_is_narrow(said, provider, expected):
    assert _verify(said, provider) == expected


def test_only_the_developer_prefix_is_allowlisted():
    from src.services.address_verification import SAME_PLACE_PREFIXES
    assert SAME_PLACE_PREFIXES == frozenset({"vinhomes"})


# ---------------------------------------------------------------- similarly named POIs


def test_campuses_in_different_provinces_get_a_discriminating_question_and_keep_candidates(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Đón tôi ở Đại học Thương mại")
    pickup = _pickup(state)
    assert state["last_bot_action"]["action_type"] == "clarify_address" and "tỉnh hoặc thành phố" in reply
    assert len(pickup.get("candidates") or []) == 2 and pickup["status"] != "confirmed"
    reply, state = _say(r, "Ừ")                                               # "yes" cannot pick a campus
    assert _pickup(state)["status"] != "confirmed"


# ---------------------------------------------------------------- large-location entrance details


def test_mega_poi_asks_for_building_or_gate_not_a_house_number(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Times City")
    reply, state = _say(r, "Ừ")
    assert "tòa, cổng hoặc sảnh" in reply and "số nhà" not in reply


@pytest.mark.parametrize("detail", ["Tòa T5", "Cổng số 2", "Sảnh A", "Tầng 1 tòa T1"])
def test_entrance_detail_is_kept_and_confirmed_once(mock_runtime, tmp_path, detail):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Times City")
    _say(r, "Ừ")
    reply, state = _say(r, detail)
    assert detail.split()[-1] in reply and state["last_bot_action"]["metadata"].get("type") != "confirm_place"
    reply, state = _say(r, "Vâng")
    assert _pickup(state)["status"] == "confirmed" and state["last_bot_action"]["target_slots"] == ["destination"]


def test_located_poi_is_bookable_without_an_administrative_ward(mock_runtime, tmp_path):
    from src.core.validators import address_ready
    r = _runner(tmp_path)
    for text in ("Đón tôi ở Times City", "Ừ", "Tòa T5", "Vâng"):
        _reply, state = _say(r, text)
    pickup = _pickup(state)
    assert not (pickup.get("components") or {}).get("ward") and address_ready(pickup, "pickup")


def test_street_address_without_a_ward_is_still_not_full():
    """The POI rule is limited to POI precision; a street-level result still needs its ward."""
    from src.services.driver_address import has_full_address
    street = {"address_name": "Minh Khai", "components": {"province_city": "Hà Nội"}, "location_precision": "road",
              "coords": {"lat": 20.99, "lng": 105.86}}
    assert has_full_address(street) is False
    assert has_full_address({**street, "location_precision": "poi"}) is True
    assert has_full_address({**street, "location_precision": "poi", "coords": None}) is False


# ---------------------------------------------------------------- bounded repeats and real corrections


def test_repeated_question_changes_strategy_then_offers_support(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Đại học Thương mại")
    second, _ = _say(r, "Ừ")
    third, state = _say(r, "Ừ")
    assert "gặp tổng đài viên" in second or "gặp tổng đài viên" in third or "tổng đài viên" in third
    for _ in range(3):
        reply, state = _say(r, "Ừ")
    assert state["last_bot_action"]["metadata"].get("type") == "support_choice"


def test_real_correction_after_a_repeat_is_processed_not_cut_off(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Đại học Thương mại")
    _say(r, "Ừ")
    reply, state = _say(r, "Không, đón tôi ở 15 Lê Văn Lương, Hà Nội")
    assert "Lê Văn Lương" in reply and "tổng đài viên" not in reply


def test_operator_handoff_is_reachable_after_nonprogress(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Đại học Thương mại")
    for _ in range(3):
        _say(r, "Ừ")
    reply, state = _say(r, "Cho tôi gặp tổng đài viên")
    assert state["booking_status"] == "operator_required"


def test_repeat_guard_never_alters_booking_or_cancel_questions():
    from src.core.nodes.response_synthesizer import REPEAT_HELP, _bounded_repeat
    for kind in ("confirm_booking", "confirm_cancel", "inform_success", "human_handoff"):
        action = {"action_type": kind, "target_slots": [], "metadata": {}}
        assert _bounded_repeat({"booking_slots": {}}, action, "Câu hỏi", "Câu hỏi") == (action, "Câu hỏi")
        assert _bounded_repeat({"booking_slots": {}}, action, "Câu hỏi", "Câu hỏi" + REPEAT_HELP) == (action, "Câu hỏi")


# ---------------------------------------------------------------- consent separation for hesitant "yes"


@pytest.mark.parametrize("word", ["Ừm", "Uh"])
def test_hesitant_yes_never_confirms_a_booking(mock_runtime, tmp_path, word):
    r = _runner(tmp_path)
    for text in ["Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.", "Ừ", "Ừ"]:
        _say(r, text)
    assert r.voice_snapshot()["last_bot_action"]["action_type"] == "confirm_booking"
    _reply, state = _say(r, word)
    assert state["booking_status"] != "booked"


@pytest.mark.parametrize("word", ["Ừm", "Uh"])
def test_hesitant_yes_never_confirms_a_cancellation(mock_runtime, tmp_path, word):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở 15 Lê Văn Lương, Hà Nội")
    _reply, state = _say(r, "Hủy yêu cầu đặt xe")
    assert state["booking_status"] == "cancel_pending"
    _reply, state = _say(r, word)
    assert state["booking_status"] != "canceled"


def test_cancel_then_resume_keeps_the_confirmed_pickup(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở 15 Lê Văn Lương, Hà Nội")
    _say(r, "Ừ")
    _say(r, "Hủy yêu cầu đặt xe")
    _reply, state = _say(r, "Không hủy nữa, tiếp tục")
    assert state["booking_status"] != "canceled" and _pickup(state)["status"] == "confirmed"


@pytest.mark.parametrize("kind,expected", [
    ({"action_type": "confirm_slots", "target_slots": ["pickup"], "metadata": {"type": "proposed_address"}}, "content"),
    ({"action_type": "clarify_address", "target_slots": ["pickup"], "metadata": {"type": "confirm_place"}}, "content"),
    ({"action_type": "confirm_booking", "target_slots": [], "metadata": {}}, "backchannel"),
    ({"action_type": "confirm_cancel", "target_slots": [], "metadata": {}}, "backchannel"),
])
def test_voice_hesitant_yes_counts_only_for_delivered_address_questions(kind, expected):
    from src.services.voice_controller import classify
    assert classify("Ừm", overlapping=False, question_delivered=True, action=kind) == expected
    assert classify("Ừm", overlapping=False, question_delivered=False, action=kind) == "backchannel"
    assert classify("Ừm", overlapping=True, question_delivered=True, action=kind) == "backchannel"


# ---------------------------------------------------------------- voice timing: delayed final, stale callbacks


def test_delayed_final_after_full_delivery_is_consumed_once(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.pending_text, c.pending_action = CONFIRM_Q, dict(CONFIRM_ACT)
        task = c.spawn(c.speak(CONFIRM_Q, "response"))
        await asyncio.sleep(0)
        c.on_speech_start()                                                    # caller starts on the last syllable
        session.speeches[0][2].finish()
        await task
        c.on_speech_end()
        await asyncio.sleep(.05)                                               # STT final arrives late
        c.on_transcript("Ừ", True, "seg-late")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        await asyncio.sleep(.05)
        assert [call.args[0] for call in runner.prepare_voice_turn.call_args_list] == ["Ừ"]
        await c.aclose()
    asyncio.run(exercise())


def test_stale_playback_callback_never_marks_a_question_delivered(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.pending_text, c.pending_action = CONFIRM_Q, dict(CONFIRM_ACT)
        task = c.spawn(c.speak(CONFIRM_Q, "response"))
        await asyncio.sleep(0)
        c.on_playback_finished(False, CONFIRM_Q, "stale-playback")             # old playout reports late
        assert not c.question_delivered
        c.on_speech_start()
        c.on_transcript("Ừ", True, "seg-early")
        c.on_speech_end()
        await asyncio.sleep(.05)
        runner.prepare_voice_turn.assert_not_called()                          # early yes is not consumed
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_interrupted_question_is_not_delivered_so_yes_is_not_consumed(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.pending_text, c.pending_action = CONFIRM_Q, dict(CONFIRM_ACT)
        task = c.spawn(c.speak(CONFIRM_Q, "response"))
        await asyncio.sleep(0)
        c.on_speech_start()
        session.speeches[0][2].finish(interrupted=True)                       # playout cut off: not delivered
        await task
        c.on_transcript("Ừ", True, "seg-cut")
        c.on_speech_end()
        await asyncio.sleep(.08)
        assert not c.question_delivered
        assert "Ừ" not in [call.args[0] for call in runner.prepare_voice_turn.call_args_list]
        await c.aclose()
    asyncio.run(exercise())
