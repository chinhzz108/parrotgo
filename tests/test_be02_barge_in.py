"""BE-02 (test-first): two-stage barge-in. Offline; fake LiveKit session, mocked runner, no provider or audio.

Stage 1 (provisional): speech activity alone may duck, then pause, bot audio. It never reaches the booking core.
Stage 2 (confirmed): only transcript evidence interrupts: a stop keyword, or a final that is neither TTS echo nor a
backchannel. The same evidence rules apply to the legacy and model_v2 understanding engines."""

import asyncio
from types import SimpleNamespace

import pytest

from src.config import settings
from tests.test_voice_controller import controller, eventually, fast  # noqa: F401  (fixture re-export)

CONFIRM = "Dạ em xác nhận đặt xe bốn chỗ đón ở số 15 Lê Văn Lương đi Hồ Gươm, mình đồng ý không ạ?"


def _model_v2(runner):
    runner.understanding_engine.return_value = "model_v2"
    runner.understand_resume.return_value = None


async def _playing(c, text=CONFIRM, action=None):
    c.pending_text = text
    c.pending_action = action or {}
    task = c.spawn(c.speak(text, "response"))
    await asyncio.sleep(0)
    return task


async def _overlap(c, text, final=True, segment="seg"):
    c.on_speech_start()
    await asyncio.sleep(.03)
    c.on_transcript(text, final, segment)
    c.on_speech_end()
    await asyncio.sleep(.06)


# ---------------------------------------------------------------- valid interruptions (stage 2 confirms)


def test_stop_keyword_on_a_partial_interrupts_at_once(fast):
    async def exercise():
        c, runner, session, _ = controller()
        task = await _playing(c)
        c.on_speech_start()
        c.on_transcript("khoan", False, "s1")
        assert c.interrupted and session.speeches[0][2].interrupted
        runner.commit_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_content_final_interrupts_and_reaches_the_core_once(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, "Mình đi đâu ạ?")
        await _overlap(c, "đổi sang xe bảy chỗ")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert session.speeches[0][2].interrupted and c.control_counts.get("interrupt") == 1
        await c.aclose()
    asyncio.run(exercise())


# ---------------------------------------------------------------- noise and background speech (stage 1 only)


def test_speech_activity_without_transcript_pauses_then_restores_without_core(fast):
    async def exercise():
        c, runner, session, _ = controller()
        task = await _playing(c)
        c.on_speech_start()
        await asyncio.sleep(.03)
        assert c.ducked and c.paused                                  # provisional stage
        c.on_speech_end()
        await asyncio.sleep(.08)
        assert not c.paused and not c.ducked and not c.interrupted
        assert session.speeches[0][2].interrupted is False
        runner.begin_voice_turn.assert_not_called()
        runner.prepare_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


@pytest.mark.parametrize("engine", ["legacy", "model_v2"])
def test_backchannel_overlap_never_interrupts(fast, engine):
    async def exercise():
        c, runner, session, _ = controller()
        if engine == "model_v2":
            _model_v2(runner)
        task = await _playing(c)
        await _overlap(c, "ừm")
        assert not c.interrupted and session.speeches[0][2].interrupted is False
        runner.prepare_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


# ---------------------------------------------------------------- TTS echo


@pytest.mark.parametrize("engine", ["legacy", "model_v2"])
@pytest.mark.parametrize("echo", [
    "đặt xe bốn chỗ đón ở số 15 lê văn lương",                    # fragment, does not start with "dạ/em"
    "dạ em xác nhận đặt xe bốn chỗ đón ở số 15 lê văn lương",      # verbatim prefix
])
def test_tts_echo_of_the_active_prompt_is_discarded(fast, engine, echo):
    async def exercise():
        c, runner, session, _ = controller()
        if engine == "model_v2":
            _model_v2(runner)
        task = await _playing(c)
        await _overlap(c, echo)
        await asyncio.sleep(.05)
        assert not c.interrupted and session.speeches[0][2].interrupted is False
        runner.prepare_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_a_correction_that_reuses_prompt_words_is_not_echo(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c)
        await _overlap(c, "không, đón ở số 17 lê văn lương")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert session.speeches[0][2].interrupted
        await c.aclose()
    asyncio.run(exercise())


# ---------------------------------------------------------------- delayed STT


def test_final_after_provisional_restore_still_confirms_the_interruption(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, "Mình đi đâu ạ?")
        c.on_speech_start()
        c.on_transcript("đổi", False, "s1")
        c.on_speech_end()
        await asyncio.sleep(.06)                                      # recovery restored audio, STT pending
        assert not c.paused and not c.interrupted
        c.on_transcript("đổi sang xe bảy chỗ", True, "s1")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert c.control_counts.get("interrupt") == 1
        await c.aclose()
    asyncio.run(exercise())


def test_final_after_the_stt_timeout_is_discarded(fast, monkeypatch):
    monkeypatch.setattr(settings, "VOICE_STT_FINAL_TIMEOUT_SECONDS", .02)

    async def exercise():
        c, runner, session, _ = controller()
        c.on_speech_start()
        c.on_transcript("đón tôi", False, "s1")
        c.on_speech_end()
        await asyncio.sleep(.06)
        prepared = runner.prepare_voice_turn.call_count
        c.on_transcript("đón tôi ở hồ gươm", True, "s1")             # arrives after the timeout prompt
        await asyncio.sleep(.05)
        assert runner.prepare_voice_turn.call_count == prepared
        texts = [call.args[0] for call in runner.prepare_voice_turn.call_args_list]
        assert "đón tôi ở hồ gươm" not in texts
        await c.aclose()
    asyncio.run(exercise())


# ---------------------------------------------------------------- stale playback and repeated interruptions


def test_stale_playback_events_do_not_touch_current_playback(fast):
    async def exercise():
        c, runner, session, _ = controller()
        task = await _playing(c)
        current = c.delivery.current["playback_id"]
        c.on_playback_finished(True, "Dạ em", "stale-id")
        c.on_playback_progress(1.0, 2.0, "stale-id")
        assert c.playback == "response" and c.delivery.current["playback_id"] == current
        assert c.played_text == ""
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_repeated_stop_words_interrupt_once_and_invalidate_once(fast):
    async def exercise():
        c, runner, session, _ = controller()
        task = await _playing(c)
        c.on_speech_start()
        for i, word in enumerate(["khoan", "khoan đã", "dừng"]):
            c.on_transcript(word, False, f"s{i}")
        await asyncio.sleep(.02)
        assert c.control_counts.get("interrupt") == 1
        assert runner.invalidate_voice_turn.call_count == 1
        runner.commit_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


# ---------------------------------------------------------------- booking and cancellation confirmation


@pytest.mark.parametrize("engine", ["legacy", "model_v2"])
def test_approval_over_an_unfinished_booking_confirmation_neither_interrupts_nor_commits(fast, engine):
    async def exercise():
        c, runner, session, _ = controller()
        if engine == "model_v2":
            _model_v2(runner)
        task = await _playing(c, action={"action_type": "confirm_booking"})
        await _overlap(c, "đúng rồi")
        await asyncio.sleep(.05)
        assert not c.question_delivered
        assert session.speeches[0][2].interrupted is False            # the customer still hears the full question
        runner.prepare_voice_turn.assert_not_called()
        runner.commit_voice_turn.assert_not_called()
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_cancellation_said_over_its_own_confirmation_is_marked_unheard(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, "Mình muốn hủy yêu cầu đặt xe đúng không ạ?", action={"action_type": "confirm_cancel"})
        await _overlap(c, "hủy đi")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert runner.prepare_voice_turn.call_args.args[3] is False   # question_delivered: the core must not cancel
        await c.aclose()
    asyncio.run(exercise())


# ---------------------------------------------------------------- reconnect and timeout


def test_output_loss_during_a_question_keeps_it_undelivered_and_repeats_it(fast):
    async def exercise():
        c, runner, session, _ = controller()
        c.delivery.required = True
        c.delivery.output_state(True)
        task = await _playing(c, "Mình đi đâu ạ?")
        c.on_output_state({"protocol": 1, "available": False})
        session.speeches[0][2].finish()
        await task
        assert not c.question_delivered
        c.on_output_state({"protocol": 1, "available": True})
        await eventually(lambda: len(session.speeches) == 2)
        assert session.speeches[1][0].endswith("Mình đi đâu ạ?")
        runner.prepare_voice_turn.assert_not_called()
        await c.aclose()
    asyncio.run(exercise())


def test_close_after_an_interruption_never_commits(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, "Mình đi đâu ạ?")
        c.on_speech_start()
        c.on_transcript("khoan", False, "s1")
        await c.aclose()
        await asyncio.sleep(.05)
        runner.commit_voice_turn.assert_not_called()
    asyncio.run(exercise())


# ---------------------------------------------------------------- observability of false barge-in


def test_provisional_pause_without_confirmation_is_counted_as_false_barge_in(fast, tmp_path):
    from src.services.voice_metrics import VoiceMetrics

    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = VoiceMetrics(str(tmp_path / "m.sqlite3"), enabled=True)
        task = await _playing(c)
        c.on_speech_start()
        await asyncio.sleep(.03)
        c.on_speech_end()
        await asyncio.sleep(.08)
        await c.aclose()
        task.cancel()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["voice_false_barge_in"]["count"] == 1 and "voice_interrupt" not in stats
