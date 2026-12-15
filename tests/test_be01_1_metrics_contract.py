"""BE-01.1: metric meaning contract. Offline; no provider, network or audio.

`voice_metric_dropped` counts marker events, not dropped samples; `voice_barge_in_stop` ends at the server-side
interrupted playout callback, not at the customer's speaker and not at a client ACK."""

import asyncio
from pathlib import Path

from tests.test_voice_controller import controller, fast  # noqa: F401  (fixture re-export)

ROOT = Path(__file__).resolve().parents[1]


def _store(tmp_path, **kwargs):
    from src.services.voice_metrics import VoiceMetrics
    return VoiceMetrics(str(tmp_path / "voice_metrics.sqlite3"), enabled=True, **kwargs)


# ---------------------------------------------------------------- A: dropped marker semantics


def test_one_overflow_episode_writes_one_marker_not_one_row_per_dropped_sample(tmp_path):
    sink = _store(tmp_path, queue_size=2, autostart=False)
    accepted = [sink.observe("voice_endpoint", float(i)) for i in range(5)]
    assert accepted == [True, True, False, False, False] and sink.dropped == 3
    sink.start()
    assert sink.flush(5)
    stats = sink.summary()
    assert stats["voice_endpoint"]["count"] == 2
    assert stats["voice_metric_dropped"]["count"] == 1          # marker event, not 3 dropped samples
    assert sink.dropped == 3                                      # exact drops only in this process' memory


def test_separate_overflow_episodes_each_write_a_marker(tmp_path):
    sink = _store(tmp_path, queue_size=1, autostart=False)
    sink.observe("voice_endpoint", 1.0)
    sink.observe("voice_endpoint", 2.0)                           # dropped
    sink.start()
    assert sink.flush(5)
    sink.close(timeout=5)
    second = _store(tmp_path, queue_size=1, autostart=False)
    for value in (3.0, 4.0, 5.0):                                 # two dropped
        second.observe("voice_endpoint", value)
    second.start()
    assert second.flush(5)
    stats = second.summary()
    assert stats["voice_metric_dropped"]["count"] == 2 and sink.dropped + second.dropped == 3


def test_writer_batches_are_bounded_and_the_marker_rides_the_first_batch(tmp_path, monkeypatch):
    sink = _store(tmp_path, queue_size=5, batch_size=2, autostart=False)
    batches = []
    real = sink._write

    def recording(conn, batch):
        batches.append([name for name, _value, _at in batch])
        return real(conn, batch)
    monkeypatch.setattr(sink, "_write", recording)
    for i in range(6):                                            # 5 queued, 1 dropped
        sink.observe("voice_endpoint", float(i))
    sink.start()
    assert sink.flush(5)
    assert [len(batch) for batch in batches] == [3, 2, 1]         # batch_size samples + one marker row
    assert batches[0][-1] == "voice_metric_dropped" and "voice_metric_dropped" not in batches[1] + batches[2]


def test_marker_is_best_effort_when_the_batch_write_fails(tmp_path, monkeypatch):
    import sqlite3
    sink = _store(tmp_path, queue_size=1, autostart=False)
    sink.observe("voice_endpoint", 1.0)
    sink.observe("voice_endpoint", 2.0)                           # dropped -> marker joins the next batch
    monkeypatch.setattr(sink, "_write", lambda conn, batch: (_ for _ in ()).throw(sqlite3.OperationalError("disk I/O error")))
    sink.start()
    assert sink.flush(5)
    assert sink.dropped == 3                                      # 1 overflow + 2 rows (sample, marker) lost
    monkeypatch.undo()
    assert "voice_metric_dropped" not in sink.summary()           # the marker itself was not persisted


# ---------------------------------------------------------------- B: barge-in stop is a server playout interval


def test_barge_in_stop_closes_on_server_playout_callback_without_any_client_ack(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _store(tmp_path)
        c.delivery.start("r-1", "s-1")
        c.playback = "response"
        c.on_speech_start()
        c.on_transcript("khoan đã", True, "seg-stop")
        c.on_playback_finished(True, "", c.delivery.current["playback_id"])
        await c.aclose()
        return c
    stats = asyncio.run(exercise()).metrics.summary()
    assert stats["voice_barge_in_stop"]["count"] == 1 and "client_delivery_ack" not in stats


def test_client_ack_never_closes_or_records_a_barge_in_stop(fast, tmp_path):
    from src.services.output_delivery import OutputDelivery

    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _store(tmp_path)
        c.delivery = OutputDelivery(required=True)
        c.delivery.output_state(True)
        c.delivery.start("r-1", "s-1")
        c.delivery_started_at = 0.0
        c.playback = "response"
        c.on_speech_start()
        c.on_transcript("khoan đã", True, "seg-stop")
        requested = c.interrupt_requested_at
        c.on_delivery_ack({**c.delivery.current, "available": True})
        still_open = c.interrupt_requested_at == requested is not None
        await c.aclose()
        return c, still_open
    c, still_open = asyncio.run(exercise())
    stats = c.metrics.summary()
    assert still_open                                             # ACK leaves the stop interval open
    assert "voice_barge_in_stop" not in stats and stats["client_delivery_ack"]["count"] == 1


def test_completed_playout_after_interrupt_is_not_a_stop_latency(fast, tmp_path):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.metrics = _store(tmp_path)
        c.delivery.start("r-1", "s-1")
        c.playback = "response"
        c.on_speech_start()
        c.on_transcript("khoan đã", True, "seg-stop")
        c.on_playback_finished(False, "", c.delivery.current["playback_id"])
        await c.aclose()
        return c
    c = asyncio.run(exercise())
    assert "voice_barge_in_stop" not in c.metrics.summary() and c.interrupt_requested_at is None


# ---------------------------------------------------------------- A/B/C: written contract


def test_documentation_states_the_metric_contract():
    module = (ROOT / "src/services/voice_metrics.py").read_text(encoding="utf-8")
    doc = (ROOT / "docs/VOICE_LATENCY.md").read_text(encoding="utf-8")
    for text in (module, doc):
        assert "marker" in text and "best-effort" in text
    assert "not the number of dropped samples" in module and "không phải số mẫu bị bỏ" in doc
    assert "customer's speaker" in module and "loa khách" in doc
    assert "dropped_samples" not in module + doc
    assert "admission" in doc and "voice_barge_in_stop" in doc
    assert "không chứng minh" in doc and "ACK" in doc


def test_flag_stays_off_by_default():
    from src.config import Settings
    assert Settings.model_fields["VOICE_METRICS_ENABLED"].default is False
