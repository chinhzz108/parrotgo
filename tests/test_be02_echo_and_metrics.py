"""BE-02: echo false-positive boundaries, false barge-in counter, and the B10-dependent cancellation contract.

Offline; fake LiveKit session, mocked runner. Echo detection is text-only and conservative: ambiguous speech is
treated as customer speech."""

import asyncio

import pytest

from src.services import voice_controller as vc
from tests.test_be02_barge_in import CONFIRM, _model_v2, _overlap, _playing
from tests.test_voice_controller import controller, eventually, fast  # noqa: F401  (fixture re-export)

ADDRESS_PROMPT = "Dạ điểm đón là số 15 Lê Văn Lương, quận Thanh Xuân, mình xác nhận giúp em ạ?"


def _sink(tmp_path):
    from src.services.voice_metrics import VoiceMetrics
    return VoiceMetrics(str(tmp_path / "m.sqlite3"), enabled=True)


# ---------------------------------------------------------------- echo_match unit boundaries


@pytest.mark.parametrize("text,bot,expected", [
    ("xe bốn chỗ", CONFIRM, False),                                        # short: ambiguous, passes through
    ("đặt xe bốn chỗ đón ở số 15", CONFIRM, True),                         # middle clause
    (CONFIRM, CONFIRM, True),                                              # full sentence
    ("đặt xe bốn chỗ", CONFIRM, True),                                     # echo containing a booking phrase
    ("không đặt xe bốn chỗ đón", CONFIRM, False),                          # negation kept
    ("mình đồng ý không ạ", CONFIRM, False),                               # short run with an intent word: kept
    ("mình muốn hủy yêu cầu đặt xe", "Mình muốn hủy yêu cầu đặt xe đúng không ạ?", False),   # cancellation intent kept
    ("đổi đón ở số 15 lê văn lương", CONFIRM, False),                      # correction kept
    ("hủy đặt xe bốn chỗ", CONFIRM, False),                                # cancellation kept
    ("đón ở số 17 lê văn lương", CONFIRM, False),                          # different number: not contained
    ("cho tôi xe bảy chỗ nhé", CONFIRM, False),                            # genuine speech
    ("bốn chỗ đón ở", "", False),                                          # no bot speech to compare with
])
def test_echo_match_boundaries(text, bot, expected):
    assert vc.echo_match(text, [bot]) is expected


def test_echo_comparison_is_bounded():
    long_bot = " ".join(["xe"] * 50 + ["đón ở số 15 lê văn lương"])     # beyond the 80-word window
    assert vc.echo_match("đón ở số 15 lê văn lương", [long_bot]) is True
    longer = " ".join(["xe"] * 90 + ["đón ở số 15 lê văn lương"])
    assert vc.echo_match("đón ở số 15 lê văn lương", [longer]) is False

    async def recent():
        c, _runner, session, _ = controller()
        for text in ("một hai ba bốn", "năm sáu bảy tám", "chín mười mười một mười hai"):
            task = await _playing(c, text)
            session.speeches[-1][2].finish()
            await task
        await c.aclose()
        return list(c.recent_bot_texts)
    assert asyncio.run(recent()) == ["năm sáu bảy tám", "chín mười mười một mười hai"]   # bounded to 2


# ---------------------------------------------------------------- controller-level echo behavior


def test_address_repeated_after_the_prompt_finished_reaches_the_core(fast):
    async def exercise():
        c, runner, session, _ = controller()
        task = await _playing(c, ADDRESS_PROMPT)
        session.speeches[0][2].finish()
        await task                                                         # bot finished: no overlap
        await _overlap(c, "số 15 lê văn lương quận thanh xuân")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        await c.aclose()
    asyncio.run(exercise())


def test_address_correction_over_the_prompt_interrupts_and_reaches_the_core(fast):
    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, ADDRESS_PROMPT)
        await _overlap(c, "không phải, số 17 lê văn lương")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert session.speeches[0][2].interrupted
        assert "17" in runner.prepare_voice_turn.call_args.args[0]
        await c.aclose()
    asyncio.run(exercise())


@pytest.mark.parametrize("engine", ["legacy", "model_v2"])
def test_genuine_overlapping_request_still_interrupts(fast, engine):
    async def exercise():
        c, runner, session, _ = controller()
        if engine == "model_v2":
            _model_v2(runner)
        await _playing(c, ADDRESS_PROMPT)
        await _overlap(c, "cho tôi đổi sang xe bảy chỗ")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert session.speeches[0][2].interrupted
        await c.aclose()
    asyncio.run(exercise())


def test_echo_of_the_previous_prompt_is_discarded_and_audio_restores(fast):
    async def exercise():
        c, runner, session, _ = controller()
        first = await _playing(c, ADDRESS_PROMPT)
        session.speeches[0][2].finish()
        await first
        second = await _playing(c, "Mình đi đâu ạ?")
        await _overlap(c, "điểm đón là số 15 lê văn lương")               # late echo of the previous utterance
        await asyncio.sleep(.06)
        assert not c.interrupted and not c.paused and not c.awaiting_stt_final
        runner.prepare_voice_turn.assert_not_called()
        await c.aclose()
        second.cancel()
    asyncio.run(exercise())


# ---------------------------------------------------------------- voice_false_barge_in correctness


def test_false_barge_in_counts_once_across_repeated_vad_events(fast, tmp_path):
    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = _sink(tmp_path)
        task = await _playing(c)
        for _ in range(3):                                                 # flickering VAD in one overlap cycle
            c.on_speech_start()
            await asyncio.sleep(.02)
            c.on_speech_end()
            await asyncio.sleep(.005)
        await asyncio.sleep(.08)
        await c.aclose()
        task.cancel()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["voice_false_barge_in"]["count"] == 1


def test_two_separate_cycles_count_twice(fast, tmp_path):
    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = _sink(tmp_path)
        task = await _playing(c)
        for _ in range(2):
            c.on_speech_start()
            await asyncio.sleep(.03)
            c.on_speech_end()
            await asyncio.sleep(.08)                                       # restored before the next cycle
        await c.aclose()
        task.cancel()
        return c
    assert asyncio.run(exercise()).metrics.summary()["voice_false_barge_in"]["count"] == 2


@pytest.mark.parametrize("text", ["khoan", "đổi sang xe bảy chỗ"])
def test_confirmed_interruption_is_not_a_false_barge_in(fast, tmp_path, text):
    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = _sink(tmp_path)
        await _playing(c, "Mình đi đâu ạ?")
        await _overlap(c, text)
        await asyncio.sleep(.1)
        await c.aclose()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert "voice_false_barge_in" not in stats and stats["voice_interrupt"]["count"] == 1


def test_backchannel_overlap_counts_as_false_barge_in(fast, tmp_path):
    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = _sink(tmp_path)
        task = await _playing(c)
        await _overlap(c, "ừm")
        await asyncio.sleep(.05)
        await c.aclose()
        task.cancel()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["voice_false_barge_in"]["count"] == 1 and "voice_interrupt" not in stats


def test_broken_metrics_sink_never_changes_barge_in_behavior(fast):
    class Broken:
        def observe(self, *args):
            raise RuntimeError("sink down")
        count = observe

    async def exercise():
        c, runner, session, _ = controller()
        c.metrics = Broken()
        task = await _playing(c)
        await _overlap(c, "ừm")
        await asyncio.sleep(.05)
        assert not c.paused and not c.interrupted
        await _overlap(c, "đổi sang xe bảy chỗ", segment="seg-2")          # distinct STT segment
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        await c.aclose()
        task.cancel()
    asyncio.run(exercise())


def test_flag_stays_off_by_default():
    from src.config import Settings
    assert Settings.model_fields["VOICE_METRICS_ENABLED"].default is False


# ---------------------------------------------------------------- B10-dependent cancellation contract


def test_cancellation_contract_with_b10_emulated_by_controlled_fixture(fast, monkeypatch):
    """Integration fixture, not a fix: emulates PR-09E.2/B10 (a confirm_cancel answer is not an unfinished
    address) to show the BE-02 contract holds once B10 is merged. The real dependency stays visible in
    test_be02_barge_in.py::test_cancellation_said_over_its_own_confirmation_is_marked_unheard."""
    real = vc.incomplete_address
    monkeypatch.setattr(vc, "incomplete_address", lambda text: False if vc.normalize(text) == "huy di" else real(text))

    async def exercise():
        c, runner, session, _ = controller()
        await _playing(c, "Mình muốn hủy yêu cầu đặt xe đúng không ạ?", action={"action_type": "confirm_cancel"})
        await _overlap(c, "hủy đi")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert runner.prepare_voice_turn.call_args.args[3] is False        # question_delivered: core must not cancel
        runner.commit_voice_turn.assert_called_once()                      # mocked core; real core gates on delivery
        await c.aclose()
    asyncio.run(exercise())
