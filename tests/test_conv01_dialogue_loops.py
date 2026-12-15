"""CONV-01 (test-first): affirmative answers, address clarification and dialogue loops. Offline: mock NLU/map,
fake LiveKit session; synthetic customer data only.

Contract: a valid "yes" to a fully delivered question is consumed exactly once; a question the system cannot
accept a "yes" for is never asked as yes/no; the same question is never repeated without new information more
than a bounded number of times; booking confirmation stays separate from address confirmation."""

import asyncio
import os

import pytest

from src.config import settings
from tests.test_voice_controller import controller, eventually, fast  # noqa: F401  (fixture re-export)

CONFIRM_Q = "Dạ có phải mình muốn đón tại Vincom Mega Mall Ocean Park, Hà Nội không ạ?"
CONFIRM_ACT = {"action_type": "confirm_slots", "target_slots": ["pickup"], "metadata": {"type": "proposed_address"}}


@pytest.fixture
def mock_runtime(monkeypatch, tmp_path):
    for key, value in {"LLM_MODE": "mock", "MAP_MODE": "mock", "RAG_ENABLED": False,
                       "GEO_DATA_PATH": str(tmp_path / "places.json")}.items():
        monkeypatch.setattr(settings, key, value)


@pytest.fixture
def verified(mock_runtime, monkeypatch):
    """Production-like address handling (deploy/production.env.example: ADDRESS_VERIFICATION_ENABLED=true)."""
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)


def _runner(tmp_path):
    from src.cli.runner import SessionRunner
    r = SessionRunner(phone="0900000777", name="Khách thử", db_path=str(tmp_path / "db.sqlite3"))
    r.start_new_session()
    return r


def _say(r, text, delivered=True):
    state = r.voice_snapshot()
    question = state.get("presented_question") or {}
    reply = r.handle_turn(text, question.get("response_id") if delivered else None, delivered if question else None)
    return reply, r.voice_snapshot()


def _pickup(state):
    return state["booking_slots"]["pickup"]


# ---------------------------------------------------------------- A, B: a delivered "yes" is consumed once


@pytest.mark.parametrize("yes", ["Ừ", "Vâng", "Đúng rồi", "Dạ đúng", "Chính xác", "Ừ đúng"])
def test_A_B_affirmative_to_a_delivered_address_question_is_consumed_once(mock_runtime, tmp_path, yes):
    r = _runner(tmp_path)
    first, _ = _say(r, "Đón tôi ở 15 Lê Văn Lương, Hà Nội")
    reply, state = _say(r, yes)
    assert _pickup(state)["status"] == "confirmed" and reply != first
    assert state["last_bot_action"]["target_slots"] == ["destination"]


@pytest.mark.parametrize("yes", ["Ừm", "Uh"])
def test_B2_hesitant_affirmative_never_destroys_the_proposed_address(mock_runtime, tmp_path, yes):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở 15 Lê Văn Lương, Hà Nội")
    _reply, state = _say(r, yes)
    pickup = _pickup(state)
    assert pickup.get("formatted"), pickup                           # never re-searched as an address named "Uh"
    assert pickup["status"] in {"confirmed", "extracted"}


# ---------------------------------------------------------------- A, C (voice): delivery timing decides


async def _voice(start_before_end, word):
    c, runner, session, _ = controller()
    c.pending_text, c.pending_action = CONFIRM_Q, dict(CONFIRM_ACT)
    task = c.spawn(c.speak(CONFIRM_Q, "response"))
    await asyncio.sleep(0)
    if start_before_end:
        c.on_speech_start()
        await asyncio.sleep(.003)
    session.speeches[0][2].finish()
    await task
    if not start_before_end:
        c.on_speech_start()
        await asyncio.sleep(.003)
    c.on_transcript(word, True, "seg-yes")
    c.on_speech_end()
    await asyncio.sleep(.25)
    inputs = [call.args[0] for call in runner.prepare_voice_turn.call_args_list]
    await c.aclose()
    return inputs


def test_A_voice_yes_after_the_question_finished_reaches_the_core_once(fast):
    assert asyncio.run(_voice(False, "Ừ")) == ["Ừ"]


def test_C_voice_yes_begun_on_the_last_syllable_counts_once_the_question_is_delivered(fast):
    """Customers answer as the question ends; the final arrives after full delivery and must not be dropped."""
    assert asyncio.run(_voice(True, "Ừ")) == ["Ừ"]


def test_C2_voice_yes_while_the_question_is_still_playing_is_not_consumed(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.pending_text, c.pending_action = CONFIRM_Q, dict(CONFIRM_ACT)
        task = c.spawn(c.speak(CONFIRM_Q, "response"))
        await asyncio.sleep(0)
        c.on_speech_start()
        c.on_transcript("Ừ", True, "seg-early")
        c.on_speech_end()
        await asyncio.sleep(.05)
        assert not c.question_delivered
        runner.prepare_voice_turn.assert_not_called()
        runner.commit_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


# ---------------------------------------------------------------- D, H, J: details, corrections, many slots


def test_D_house_number_supplied_is_stored_without_repeat(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    asked, _ = _say(r, "Đón tôi ở Lê Văn Lương, Hà Nội")
    proposal, state = _say(r, "Số 15")
    assert "15" in proposal and proposal != asked
    _reply, state = _say(r, "Ừ")
    assert _pickup(state)["status"] == "confirmed"


def test_H_correction_replaces_the_stale_candidate(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở 15 Lê Văn Lương, Hà Nội")
    reply, state = _say(r, "Không, đón ở 12 Cầu Giấy")
    assert "Cầu Giấy" in reply and "Lê Văn Lương" not in (_pickup(state).get("formatted") or "")


def test_J_multiple_slots_in_one_utterance_are_all_kept(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _reply, state = _say(r, "Cho tôi xe 7 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.")
    slots = state["booking_slots"]
    assert slots["vehicle_type"]["value"] == "oto_7_cho" and slots["pickup_time"]["value"] == "now"
    assert slots["pickup"].get("raw") and slots["destination"].get("raw")


# ---------------------------------------------------------------- E: verified POI without house number


def test_E_mega_poi_readback_names_the_place_the_customer_said(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, _ = _say(r, "Đón tôi ở Times City")
    assert "Times City" in reply, reply


def test_E2_confirming_a_located_poi_does_not_ask_for_an_administrative_ward(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Times City")
    reply, state = _say(r, "Ừ")
    assert state["last_bot_action"]["metadata"].get("type") != "need_ward", reply
    assert "xã hoặc phường" not in reply


def test_E3_gate_detail_for_a_mega_poi_is_kept_as_detail_not_a_new_search(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Times City")
    _say(r, "Ừ")
    reply, state = _say(r, "Tòa T5")
    pickup = _pickup(state)
    assert state["last_bot_action"]["metadata"].get("type") != "confirm_place", reply
    assert "T5" in (pickup.get("note") or "") + (pickup.get("formatted") or "") + (pickup.get("raw") or "")


# ---------------------------------------------------------------- F, G: candidates and low confidence


def test_F_several_candidates_get_a_discriminating_question_not_a_yes_no_loop(verified, tmp_path):
    r = _runner(tmp_path)
    first, state = _say(r, "Đón tôi ở Đại học Thương mại")
    if state["last_bot_action"]["action_type"] == "confirm_slots":
        # A yes/no question is only acceptable if "yes" can actually be accepted.
        second, state = _say(r, "Ừ")
        assert second != first, "affirmative ignored: identical question repeated"
    else:
        assert state["last_bot_action"]["metadata"].get("type") in {"ab", "distinguish", "narrow"}


def test_F2_selected_candidate_becomes_bookable_after_confirmation(unverified_mode, tmp_path):
    # Root cause #7 (verification off: candidate selected without location precision). With verification on,
    # several candidates get a discriminating question instead (test F).
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Đại học Thương mại")
    reply, state = _say(r, "Ừ")
    assert _pickup(state)["status"] == "confirmed"
    assert state["last_bot_action"]["target_slots"] != ["pickup"], f"confirmed pickup asked again: {reply}"


def test_G_unverified_house_number_is_never_silently_accepted(verified, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở 99 Lê Văn Lương, Hà Nội")
    _reply, state = _say(r, "Ừ")
    assert _pickup(state)["status"] != "confirmed"


# ---------------------------------------------------------------- I: bounded loop detection


@pytest.mark.parametrize("script", [
    ["Đón tôi ở Đại học Thương mại", "Ừ", "Ừ", "Ừ", "Ừ"],
    ["Đón tôi ở Times City", "Ừ", "Tòa T5", "Ừ", "Tòa T5", "Ừ"],
])
def test_I_identical_question_without_new_information_is_bounded(verified, tmp_path, script):
    r = _runner(tmp_path)
    replies = [_say(r, text)[0] for text in script]
    repeats = max(replies.count(x) for x in set(replies))
    assert repeats <= 2, replies                                       # change strategy by the third time
    assert any("tổng đài viên" in x for x in replies[2:]) or repeats <= 1


# ---------------------------------------------------------------- K, L: voice fencing and booking separation


def test_K_duplicate_final_is_processed_once(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.on_speech_start()                                            # a bare "Ừ" with no question is a backchannel
        c.on_transcript("đón tôi ở Hồ Gươm", True, "seg-dup")
        c.on_transcript("đón tôi ở Hồ Gươm", True, "seg-dup")
        c.on_speech_end()
        await eventually(lambda: runner.prepare_voice_turn.call_count >= 1)
        await asyncio.sleep(.05)
        assert runner.prepare_voice_turn.call_count == 1
        await c.aclose()
    asyncio.run(exercise())


def test_L_address_yes_never_authorizes_the_booking(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    for text in ["Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.", "Ừ", "Ừ"]:
        _reply, state = _say(r, text)
    assert state["last_bot_action"]["action_type"] == "confirm_booking" and state["booking_status"] != "booked"
    _reply, state = _say(r, "Ừ", delivered=False)                    # booking question not heard
    assert state["booking_status"] != "booked"
    _reply, state = _say(r, "Ừ")
    assert state["booking_status"] == "booked"


# ---------------------------------------------------------------- E, M: POI naming and brand-prefixed provider names


@pytest.fixture
def unverified_mode(mock_runtime, monkeypatch):
    """Local default (ADDRESS_VERIFICATION_ENABLED=false); production uses true. Both must avoid loops."""
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", False)


def test_E_off_mega_poi_readback_names_the_place(unverified_mode, tmp_path):
    reply, _ = _say(_runner(tmp_path), "Đón tôi ở Times City")
    assert "Times City" in reply, reply


def test_E2_off_confirming_a_located_poi_does_not_ask_for_a_ward(unverified_mode, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở Times City")
    reply, state = _say(r, "Ừ")
    assert "xã hoặc phường" not in reply, reply


@pytest.mark.parametrize("said", ["Times City", "Ocean Park"])
def test_M_brand_prefix_names_the_same_place_not_a_child_entity(said):
    from src.services import address_verification as av
    provider = {"Times City": "Vinhomes Times City", "Ocean Park": "Vinhomes Ocean Park"}[said]
    view = {"formatted": f"{provider}, Hà Nội", "components": {"province_city": "Hà Nội"}}
    assert av.verify_result(said, view)["verification"] == "verified"


def test_M2_a_shop_inside_the_place_is_still_a_child_entity():
    """PR-06M safety stays: a different business in front of the requested name is not the requested place."""
    from src.services import address_verification as av
    view = {"formatted": "Nhà thuốc Bệnh viện Bạch Mai, Giải Phóng, Hà Nội", "components": {"province_city": "Hà Nội"}}
    assert av.verify_result("Bệnh viện Bạch Mai", view)["verification"] == "unverified"
