"""BE-01: voice observability contract (test-first). Offline; no provider, network or audio.

Metrics are names + numbers + timestamps only, from a fixed vocabulary, written to their own SQLite file so per-call
worker processes do not lose them. They are off by default, never raise into the booking path and never decide it."""

import asyncio
import multiprocessing
import sqlite3

import pytest

from tests.test_voice_controller import controller, fast  # noqa: F401  (fixture re-export)

ADDRESS = "15 Lê Văn Lương"
LEAK_PROBE = "fake-secret-long-enough"   # scanner-allowed placeholder, never a real credential


def _sink(tmp_path, enabled=True):
    from src.services.voice_metrics import VoiceMetrics
    return VoiceMetrics(str(tmp_path / "voice_metrics.sqlite3"), enabled=enabled)


def _write(path, n):
    from src.services.voice_metrics import VoiceMetrics
    sink = VoiceMetrics(path, enabled=True)
    for i in range(n):
        sink.observe("voice_first_audio", float(i))


# ---------------------------------------------------------------- 1-4: aggregation, concurrency, restart, outage


def test_p50_p95_are_aggregated_per_metric(tmp_path):
    sink = _sink(tmp_path)
    for value in range(1, 101):
        assert sink.observe("voice_first_audio", float(value))
    stats = sink.summary()["voice_first_audio"]
    assert stats["count"] == 100 and stats["p50_ms"] == 50.0 and stats["p95_ms"] == 95.0


def test_concurrent_worker_processes_lose_no_samples(tmp_path):
    path = str(tmp_path / "voice_metrics.sqlite3")
    context = multiprocessing.get_context("spawn")
    workers = [context.Process(target=_write, args=(path, 100)) for _ in range(3)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(30)
        assert worker.exitcode == 0
    from src.services.voice_metrics import VoiceMetrics
    assert VoiceMetrics(path, enabled=True).summary()["voice_first_audio"]["count"] == 300


def test_samples_survive_a_worker_restart(tmp_path):
    first = _sink(tmp_path)
    first.observe("voice_tts_first_byte", 120.0)
    first.close(timeout=5)              # normal worker exit (what atexit runs); a hard kill may lose unflushed samples
    second = _sink(tmp_path)
    second.observe("voice_tts_first_byte", 80.0)
    assert second.summary()["voice_tts_first_byte"]["count"] == 2


def test_unavailable_store_never_raises(tmp_path):
    from src.services.voice_metrics import VoiceMetrics
    blocked = tmp_path / "file-not-dir"
    blocked.write_text("x")
    sink = VoiceMetrics(str(blocked / "voice_metrics.sqlite3"), enabled=True)
    assert sink.observe("voice_first_audio", 10.0) is False and sink.count("voice_stt_final_timeout") is False
    assert sink.summary() == {}


def test_disabled_by_default(tmp_path, monkeypatch):
    from src.config import settings
    from src.services import voice_metrics
    assert settings.VOICE_METRICS_ENABLED is False
    monkeypatch.setattr(settings, "VOICE_METRICS_PATH", str(tmp_path / "default.sqlite3"))
    sink = voice_metrics.default_metrics()
    assert sink.observe("voice_first_audio", 10.0) is False
    assert not (tmp_path / "default.sqlite3").exists()


# ---------------------------------------------------------------- 5: privacy and bounded cardinality


def test_only_known_names_and_numbers_are_stored(tmp_path):
    sink = _sink(tmp_path)
    assert sink.observe(f"transcript {ADDRESS}", 1.0) is False                  # unknown name
    assert sink.observe("voice_first_audio", ADDRESS) is False                    # not a number
    assert sink.observe("voice_first_audio", -1.0) is False                       # not a duration
    assert sink.count(LEAK_PROBE) is False
    assert sink.observe("voice_first_audio", 12.5) is True
    raw = (tmp_path / "voice_metrics.sqlite3").read_bytes()
    assert ADDRESS.encode() not in raw and LEAK_PROBE.encode() not in raw
    with sqlite3.connect(tmp_path / "voice_metrics.sqlite3") as conn:
        columns = {row[1]: row[2].upper() for row in conn.execute("PRAGMA table_info(voice_metrics)")}
    assert set(columns) == {"name", "value_ms", "recorded_at"}
    assert set(sink.summary()) == {"voice_first_audio"}


# ---------------------------------------------------------------- 6-9: voice controller events


def test_barge_in_records_audio_stop_latency(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _sink(tmp_path)
        c.playback = object()                        # bot audio is playing
        c.on_speech_start()
        c.on_transcript("khoan đã", True, "seg-stop")
        await asyncio.sleep(0.02)
        c.on_playback_finished(True, "", None)       # playout confirms the interrupted audio stopped
        await c.aclose()
        return c
    c = asyncio.run(exercise())
    stats = c.metrics.summary()
    assert stats["voice_barge_in_stop"]["count"] == 1 and stats["voice_barge_in_stop"]["p50_ms"] >= 0
    assert stats["voice_interrupt"]["count"] == 1


def test_completed_playback_is_not_a_stop_latency(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _sink(tmp_path)
        c.on_playback_finished(False, "", None)
        await c.aclose()
        return c
    assert "voice_barge_in_stop" not in asyncio.run(exercise()).metrics.summary()


def test_stt_final_latency_and_timeout_are_recorded(fast, tmp_path, monkeypatch):
    from src.config import settings
    monkeypatch.setattr(settings, "VOICE_STT_FINAL_TIMEOUT_SECONDS", 0.05)

    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _sink(tmp_path)
        c.on_speech_start()
        c.on_speech_end()
        c.on_transcript("đón tôi ở Hồ Gươm", True, "seg-1")     # final after the caller stopped speaking
        c.on_speech_start()
        c.on_transcript("đến", False, "seg-2")
        c.on_speech_end()
        await asyncio.sleep(0.2)                                 # no final: STT final timeout
        await c.aclose()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["voice_stt_final"]["count"] >= 1 and stats["voice_stt_final_timeout"]["count"] == 1


def test_missing_origin_timestamp_is_counted_not_guessed(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _sink(tmp_path)
        c.playback, c.current_turn = "response", 1      # audio is playing for a turn whose origin was never stamped
        c.response_origin = None
        c.on_playback_started()
        await c.aclose()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert "voice_first_audio" not in stats and stats["voice_metric_missing"]["count"] == 1


# ---------------------------------------------------------------- 8: NLU provider timeout, 10: booking untouched


def test_nlu_provider_timeout_is_counted(tmp_path, monkeypatch):
    from src.core.nodes import extractor
    from src.services import voice_metrics
    from src.services.nlu.errors import ExtractorServiceError
    sink = _sink(tmp_path)
    monkeypatch.setattr(voice_metrics, "default_metrics", lambda: sink)

    def timeout(context):
        raise ExtractorServiceError("gemini", "timeout")
    monkeypatch.setattr(extractor, "run_llm_extractor", timeout)
    from src.core.state import create_initial_state
    state = create_initial_state("s-metrics", "0900000909", "Khách thử", "2026-10-17T09:00:00+07:00")
    state.update(user_current_input="Cho tôi xe 7 chỗ.")
    out = extractor.extractor_node(state)
    assert out["nlu_error"]["code"] == "timeout"
    assert sink.summary()["nlu_provider_timeout"]["count"] == 1


@pytest.mark.parametrize("broken", [False, True])
def test_metrics_never_change_the_booking_flow(tmp_path, monkeypatch, broken):
    from src.cli.runner import SessionRunner
    from src.services import voice_metrics

    class Broken:
        def observe(self, *args, **kwargs):
            raise RuntimeError("sink down")
        count = observe

    def run(db, sink):
        monkeypatch.setattr(voice_metrics, "default_metrics", lambda: sink)
        r = SessionRunner(phone="0900000910", name="Khách thử", db_path=str(tmp_path / db))
        r.start_new_session()
        for line in ["Cho tôi xe 4 chỗ.", "Đón tại 15 Lê Văn Lương, Hà Nội.", "Hủy yêu cầu đặt xe.", "Không hủy nữa."]:
            r.handle_turn(line)
        state = r.voice_snapshot()
        return state["booking_status"], state["booking_slots"]
    baseline = run("off.db", _sink(tmp_path, enabled=False))
    observed = run("on.db", Broken() if broken else _sink(tmp_path))
    assert observed == baseline
