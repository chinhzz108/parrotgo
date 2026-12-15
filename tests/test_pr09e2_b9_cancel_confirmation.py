"""PR-09E.2 (B9): an explicit "hủy" answer to a delivered cancellation question confirms it, exactly once.
Offline, mock providers; the gate is also checked directly with an NLU "cancel" intent (as a live model may return)."""

import asyncio

import pytest

from src.db.sqlite_manager import PersistenceError
from tests.test_pr09d_cancellation_safety import _asks_resume_or_cancel, _bookings, _pending, _say, _slots_equal, runner  # noqa: F401
from tests.test_voice_controller import fast  # noqa: F401


@pytest.mark.parametrize("answer", ["Hủy đi.", "Hủy luôn.", "Ừ hủy đi.", "Đúng rồi."])
def test_explicit_answer_confirms_a_normal_cancel_question(runner, answer):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, answer)
    assert state["booking_status"] == "canceled" and state["is_terminal"]
    assert _slots_equal(state, before) and _bookings(runner) == 0


def test_resume_answer_still_resumes(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    assert _say(runner, "Không hủy nữa.")["booking_status"] == "collecting"


def test_cancel_with_conflicting_booking_information_is_clarified(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Hủy đi, nhưng đổi sang xe 7 chỗ.")
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before) and not state["is_terminal"]


def test_cancel_spoken_over_an_unfinished_cancel_question_decides_nothing(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Hủy đi.", heard_response_id=None, question_delivered=False)
    assert state["booking_status"] == "cancel_pending" and not state["is_terminal"]


def test_failed_cancel_commit_is_retried_and_cancels_once(runner, monkeypatch):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    original, calls = runner.db.persist_turn, {"n": 0}

    def flaky(state, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise PersistenceError("simulated commit failure")
        return original(state, *args, **kwargs)
    monkeypatch.setattr(runner.db, "persist_turn", flaky)
    assert _say(runner, "Hủy đi.")["booking_status"] == "cancel_pending"
    state = _say(runner, "Hủy đi.")
    assert state["booking_status"] == "canceled" and calls["n"] == 2 and _bookings(runner) == 0
    # A repeated answer after the cancellation is not a second transition.
    assert runner.prepare_voice_turn("Hủy đi.", runner.begin_voice_turn()) is None


async def _wait_for_turn(mock_runner, seconds):
    for _ in range(int(seconds / 0.01)):
        if mock_runner.prepare_voice_turn.call_count:
            return
        await asyncio.sleep(0.01)


def test_duplicate_final_starts_one_turn(fast):
    from tests.test_voice_controller import controller

    async def exercise():
        c, mock_runner, _session, _events = controller()
        c.on_transcript("Hủy đi.", True, "seg-9")
        await _wait_for_turn(mock_runner, 4)          # long enough for the 2.5 s "trailing đi" endpoint (B10)
        c.on_transcript("Hủy đi.", True, "seg-9")
        await asyncio.sleep(0.05)
        assert mock_runner.prepare_voice_turn.call_count == 1
        await c.aclose()
    asyncio.run(exercise())


def test_cancel_answer_uses_the_short_endpoint_of_a_cancel_question(fast):
    # B10: "Hủy đi." ends with "đi" and is held 2.5 s as an unfinished address even though a yes/no
    # cancellation question is pending, whose endpoint is VOICE_SHORT_ENDPOINT_SECONDS.
    from tests.test_voice_controller import controller

    async def exercise():
        c, mock_runner, _session, _events = controller()
        c.pending_action = {"action_type": "confirm_cancel", "target_slots": [], "metadata": {}}
        c.on_transcript("Hủy đi.", True, "seg-10")
        await _wait_for_turn(mock_runner, 1)
        assert mock_runner.prepare_voice_turn.call_count == 1
        await c.aclose()
    asyncio.run(exercise())


@pytest.mark.parametrize("question_type", [None, "resume_or_cancel", "cancel_support_choice"])
def test_gate_treats_an_nlu_cancel_intent_as_confirmation_of_a_delivered_question(question_type):
    from src.core.nodes.cancel_gate import cancel_gate
    state = {"booking_status": "cancel_pending", "user_current_input": "thôi bỏ chuyến này giúp tôi",
             "last_bot_action": {"action_type": "confirm_cancel", "target_slots": [], "metadata": {"type": question_type}},
             "presented_question": {"text": "x"}}
    result, _ = cancel_gate(state, {"intents": ["cancel"], "extracted_slots": []})
    assert result["intents"] == ["confirm"]


def test_unfinished_address_still_waits_for_the_long_endpoint(fast):
    # B10 guard: only a cancellation question skips the unfinished-address wait.
    from tests.test_voice_controller import controller

    async def exercise():
        c, mock_runner, _session, _events = controller()
        c.pending_action = {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {}}
        c.on_transcript("Đón tôi ở", True, "seg-11")
        await _wait_for_turn(mock_runner, 1)
        assert mock_runner.prepare_voice_turn.call_count == 0          # still within the 2.5 s allowance
        await _wait_for_turn(mock_runner, 3)
        assert mock_runner.prepare_voice_turn.call_count == 1
        await c.aclose()
    asyncio.run(exercise())


def test_partial_speech_still_holds_the_cancel_answer(fast):
    # A newer interim transcript means the caller is still speaking: no premature turn.
    from tests.test_voice_controller import controller

    async def exercise():
        c, mock_runner, _session, _events = controller()
        c.pending_action = {"action_type": "confirm_cancel", "target_slots": [], "metadata": {}}
        c.on_transcript("Hủy đi", True, "seg-12")
        c.on_transcript("nhưng mà", False, "seg-13")
        await asyncio.sleep(0.3)
        assert mock_runner.prepare_voice_turn.call_count == 0
        await c.aclose()
    asyncio.run(exercise())
