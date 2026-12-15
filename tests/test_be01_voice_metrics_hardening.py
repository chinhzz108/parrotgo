"""BE-01 hardening: contention, overload, storage faults, retention, shutdown and stale/missing voice timestamps.

Offline; no provider, network or audio. Each store uses its own file under pytest's tmp_path."""

import asyncio
import ast
import multiprocessing
import re
import sqlite3
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.test_voice_controller import controller, fast  # noqa: F401  (fixture re-export)

ROOT = Path(__file__).resolve().parents[1]


def _store(tmp_path, **kwargs):
    from src.services.voice_metrics import VoiceMetrics
    return VoiceMetrics(str(tmp_path / "voice_metrics.sqlite3"), enabled=True, **kwargs)


def _rows(tmp_path, name):
    with sqlite3.connect(tmp_path / "voice_metrics.sqlite3") as conn:
        return conn.execute("SELECT COUNT(*) FROM voice_metrics WHERE name=?", (name,)).fetchone()[0]


def _burst(path, n, start):
    from src.services.voice_metrics import VoiceMetrics
    start.wait(10)
    sink = VoiceMetrics(path, enabled=True)
    for i in range(n):
        sink.observe("voice_endpoint", float(i))
    sink.close(timeout=5)


# ---------------------------------------------------------------- concurrency and contention


def test_processes_started_together_all_record(tmp_path):
    path = str(tmp_path / "voice_metrics.sqlite3")
    context = multiprocessing.get_context("spawn")
    start = context.Event()
    workers = [context.Process(target=_burst, args=(path, 200, start)) for _ in range(4)]
    for worker in workers:
        worker.start()
    start.set()                                          # same instant: contended WAL switch and schema creation
    for worker in workers:
        worker.join(60)
        assert worker.exitcode == 0
    assert _rows(tmp_path, "voice_endpoint") == 800


def test_short_lock_contention_is_retried_and_long_contention_drops_without_blocking(tmp_path):
    sink = _store(tmp_path)
    blocker = sqlite3.connect(tmp_path / "voice_metrics.sqlite3", isolation_level=None, check_same_thread=False)
    blocker.execute("BEGIN EXCLUSIVE")
    timer = threading.Timer(0.05, lambda: blocker.execute("COMMIT"))
    timer.start()
    assert sink.observe("voice_endpoint", 1.0)
    timer.join()
    assert sink.flush(5) and _rows(tmp_path, "voice_endpoint") == 1     # retried after a short lock

    blocker.execute("BEGIN EXCLUSIVE")
    began = time.perf_counter()
    assert sink.observe("voice_endpoint", 2.0)
    assert time.perf_counter() - began < 0.05                         # recording never waits for the lock
    assert sink.flush(5)
    assert sink.dropped == 1                                          # bounded retry gave up, counted
    blocker.execute("COMMIT")
    blocker.close()
    sink.observe("voice_endpoint", 3.0)
    assert sink.flush(5)
    assert _rows(tmp_path, "voice_endpoint") == 2 and _rows(tmp_path, "voice_metric_dropped") == 1


# ---------------------------------------------------------------- overload and storage faults


def test_full_queue_drops_and_counts_without_blocking(tmp_path):
    sink = _store(tmp_path, queue_size=2, autostart=False)
    assert sink.observe("voice_endpoint", 1.0) and sink.count("voice_interrupt")
    began = time.perf_counter()
    assert sink.observe("voice_endpoint", 2.0) is False
    assert time.perf_counter() - began < 0.05 and sink.dropped == 1
    sink.start()
    assert sink.flush(5)
    assert sink.summary()["voice_metric_dropped"]["count"] == 1


def test_disk_write_failure_never_raises_and_the_writer_recovers(tmp_path, monkeypatch):
    sink = _store(tmp_path)
    original = sink._write
    calls = []

    def failing(conn, batch):
        calls.append(len(batch))
        if len(calls) == 1:
            raise sqlite3.OperationalError("disk I/O error")
        return original(conn, batch)
    monkeypatch.setattr(sink, "_write", failing)
    assert sink.observe("voice_first_audio", 10.0)
    assert sink.flush(5) and sink.dropped == 1
    assert sink.observe("voice_first_audio", 20.0)
    stats = sink.summary()
    assert stats["voice_first_audio"]["count"] == 1 and stats["voice_metric_dropped"]["count"] == 1


def test_storage_read_failure_returns_empty_summary(tmp_path):
    sink = _store(tmp_path)
    sink.observe("voice_first_audio", 10.0)
    sink.close(timeout=5)
    for suffix in ("", "-wal", "-shm"):
        Path(str(tmp_path / "voice_metrics.sqlite3") + suffix).unlink(missing_ok=True)
    (tmp_path / "voice_metrics.sqlite3").write_bytes(b"not a database" * 100)
    reader = _store(tmp_path)                            # store corrupted: disabled, never raises
    assert reader.summary() == {} and reader.observe("voice_first_audio", 1.0) is False


def test_writer_restart_keeps_queued_samples(tmp_path):
    sink = _store(tmp_path, autostart=False)
    sink.observe("voice_endpoint", 5.0)
    assert sink.flush(0.05) is False                     # no writer yet: flush is bounded, not a hang
    sink.start()
    assert sink.flush(5) and sink.summary()["voice_endpoint"]["count"] == 1


# ---------------------------------------------------------------- retention and shutdown


def test_retention_by_age_and_by_row_cap(tmp_path):
    now = [1_000_000.0]
    sink = _store(tmp_path, retention_seconds=60, max_rows=5, clock=lambda: now[0])
    sink.observe("voice_endpoint", 1.0)
    now[0] += 120
    for i in range(8):
        sink.observe("voice_first_audio", float(i))
    assert sink.prune()
    assert _rows(tmp_path, "voice_endpoint") == 0                     # older than retention
    assert _rows(tmp_path, "voice_first_audio") == 5                  # newest rows kept under the cap
    assert sorted(v for v in [r[0] for r in sqlite3.connect(tmp_path / "voice_metrics.sqlite3").execute(
        "SELECT value_ms FROM voice_metrics")]) == [3.0, 4.0, 5.0, 6.0, 7.0]


def test_shutdown_is_bounded_when_storage_hangs(tmp_path, monkeypatch):
    sink = _store(tmp_path)
    monkeypatch.setattr(sink, "_write", lambda conn, batch: time.sleep(3))
    sink.observe("voice_endpoint", 1.0)
    began = time.perf_counter()
    sink.close(timeout=0.2)
    assert time.perf_counter() - began < 1.0
    assert sink.observe("voice_endpoint", 2.0) is False               # closed store accepts nothing


# ---------------------------------------------------------------- flag off and private read path


def test_flag_off_creates_no_file_and_latency_reports_disabled(tmp_path, monkeypatch):
    from src.config import settings
    from src.services import voice_metrics
    from src.web.application import create_app
    monkeypatch.setattr(settings, "VOICE_METRICS_ENABLED", False)
    monkeypatch.setattr(settings, "VOICE_METRICS_PATH", str(tmp_path / "off.sqlite3"))
    async def exercise():
        c, _runner, _session, _events = controller()
        c.on_speech_start()
        c.on_speech_end()
        await c.aclose()
    asyncio.run(exercise())
    assert voice_metrics.summarize() == {"enabled": False}
    with TestClient(create_app()) as client:
        body = client.get("/api/latency").json()
        health = client.get("/api/health").json()
    assert body["voice"] == {"enabled": False} and "stages" in body and "window" in body
    assert "voice" not in health                                      # /api/health semantics unchanged
    assert not (tmp_path / "off.sqlite3").exists()


def test_flag_on_latency_groups_server_and_client_observed(tmp_path, monkeypatch):
    from src.config import settings
    from src.services import voice_metrics
    from src.web.application import create_app
    monkeypatch.setattr(settings, "VOICE_METRICS_ENABLED", True)
    monkeypatch.setattr(settings, "VOICE_METRICS_PATH", str(tmp_path / "on.sqlite3"))
    monkeypatch.setattr(voice_metrics, "_default", None)
    sink = voice_metrics.default_metrics()
    sink.observe("voice_first_audio", 300.0)
    sink.observe("client_delivery_ack", 900.0)
    sink.count("nlu_provider_timeout")
    with TestClient(create_app()) as client:
        voice = client.get("/api/latency").json()["voice"]
    sink.close(timeout=5)
    monkeypatch.setattr(voice_metrics, "_default", None)
    assert voice["enabled"] is True
    assert voice["server"]["voice_first_audio"]["count"] == 1 and "client_delivery_ack" not in voice["server"]
    assert voice["client_observed"]["client_delivery_ack"]["p50_ms"] == 900.0
    assert voice["counters"] == {"nlu_provider_timeout": {"count": 1}}


# ---------------------------------------------------------------- allowlist covers every producer


def test_every_name_the_code_records_is_in_the_allowlist():
    from src.services.voice_metrics import COUNTER_NAMES, LATENCY_NAMES
    controller_src = (ROOT / "src/services/voice_controller.py").read_text(encoding="utf-8")
    agent_src = (ROOT / "src/livekit_agent.py").read_text(encoding="utf-8")
    observed = set(re.findall(r"observe_metric\(self, ['\"]([a-z_]+)['\"],", controller_src))
    counted = set(re.findall(r"count_metric\(self, ['\"]([a-z_]+)['\"]\)", controller_src))
    mirrored = {"voice_" + n for n in re.findall(r"self\.count\(['\"]([a-z_]+)['\"]", controller_src)}
    tree = ast.parse(agent_src)
    sdk = next(ast.literal_eval(node.value) for node in ast.walk(tree)
               if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "SDK_METRICS")
    assert observed and counted and mirrored
    assert observed | {name for pairs in sdk.values() for _, name in pairs} <= LATENCY_NAMES
    assert counted | mirrored <= COUNTER_NAMES


# ---------------------------------------------------------------- missing, stale and lost voice timestamps


def test_missing_start_timestamps_are_not_invented(fast, tmp_path):
    async def exercise():
        c, _runner, _session, events = controller()
        c.metrics = _store(tmp_path)
        c.speech_started = None
        c.on_speech_end()                                 # no speech start: no VAD duration
        c.on_speech_start()
        c.on_transcript("đón tôi", True, "seg-a")         # final while still speaking: STT latency unknown
        c.on_delivery_ack({"available": True})            # ACK without a delivery: not accepted
        await c.aclose()
        return c, events
    c, events = asyncio.run(exercise())
    stats = c.metrics.summary()
    assert "voice_vad_speech" not in stats and "voice_stt_final" not in stats
    stt = [e for e in events if e.get("type") == "voice_stage" and e.get("stage") == "stt_final"]
    assert stt and stt[-1]["server_elapsed_ms"] is None              # unknown, never 0
    assert "client_delivery_ack" not in stats


def test_client_ack_is_measured_and_a_lost_ack_is_counted(tmp_path):
    from src.services.output_delivery import OutputDelivery

    async def exercise():
        c, _runner, session, _events = controller()
        c.metrics = _store(tmp_path)
        c.delivery = OutputDelivery(required=True)
        c.delivery.output_state(True)
        async def play(text, ack):
            task = c.spawn(c.speak(text, "response"))
            await asyncio.sleep(0.01)
            if ack:
                c.on_delivery_ack({**c.delivery.current, "available": True})
            session.speeches[-1][2].finish()
            await task
        await play("Mình đi đâu ạ?", True)
        await play("Xe mấy chỗ ạ?", False)                # never acknowledged by the client
        await play("Dạ em nghe ạ.", False)
        await c.aclose()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["client_delivery_ack"]["count"] == 1
    assert stats["voice_delivery_ack_missing"]["count"] == 1


def test_stale_playout_does_not_close_the_stop_interval(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _store(tmp_path)
        c.delivery.start("r-1", "s-1")
        c.playback = "response"
        c.on_speech_start()
        c.on_transcript("khoan đã", True, "seg-stop")
        c.on_playback_finished(True, "", "stale-playback-id")      # an older playout reporting late
        stale = c.metrics.summary().get("voice_barge_in_stop")
        c.on_playback_finished(True, "", c.delivery.current["playback_id"])
        await c.aclose()
        return c, stale
    c, stale = asyncio.run(exercise())
    assert stale is None and c.metrics.summary()["voice_barge_in_stop"]["count"] == 1


def test_recording_from_the_audio_path_never_touches_sqlite(fast, tmp_path, monkeypatch):
    """Controller callbacks only enqueue; the writer thread is the only SQLite user."""
    from src.services import voice_metrics
    callers = []
    real = voice_metrics.VoiceMetrics._write

    def tracked(self, conn, batch):
        callers.append(threading.current_thread().name)
        return real(self, conn, batch)
    monkeypatch.setattr(voice_metrics.VoiceMetrics, "_write", tracked)

    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _store(tmp_path)
        c.on_speech_start()
        c.on_speech_end()
        c.on_transcript("đón tôi ở Hồ Gươm", True, "seg-1")
        await asyncio.sleep(0.05)
        await c.aclose()
        return c
    c = asyncio.run(exercise())
    assert c.metrics.flush(5) and callers and set(callers) == {"voice-metrics-writer"}
