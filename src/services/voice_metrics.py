"""BE-01: bounded voice observability store (names + numbers + timestamps only).

LiveKit runs each call in its own process and in-memory samples (`latency.py`) die with it. This store appends
samples to a dedicated SQLite file shared by the web and worker containers (`/app/data`), separate from the booking
database. Recording never blocks the caller: samples go to a bounded queue drained by one background writer thread
that owns its own connection; a full queue or a storage failure drops samples (counted) and never raises. Metrics
are observability only and are never read by booking, cancellation or voice decisions.

Disabled unless VOICE_METRICS_ENABLED=true. Unknown names, text values and negative or non-finite durations are
rejected, so no transcript, address, identifier or key can be stored.

Dropped samples: `voice_metric_dropped` is a marker event, not the number of dropped samples. The writer adds at
most one marker row per batch when samples were dropped since the previous batch; the exact count exists only in
the process' `dropped` attribute. Marker persistence is best-effort: a marker can itself be lost with a failed batch
write, and a hard process termination (SIGKILL, OOM) loses queued samples and markers that were not flushed.

Barge-in: `voice_barge_in_stop` runs from the server interruption request to the server-side interrupted playout
callback. It does not prove audio stopped at the customer's speaker and is not a client-confirmed stop latency;
`client_delivery_ack` is a separate interval and never closes it.

Initialization: the first enabled `default_metrics()` call in a process runs SQLite setup synchronously (WAL switch +
schema, bounded retry). In the LiveKit worker this happens when the VoiceController is built, after the admission
claim, so lock contention on the metrics file can delay voice startup (worst case about 10.5 s), never an audio
callback. Recording itself only enqueues.
"""

from __future__ import annotations

import atexit
import logging
import math
import queue
import sqlite3
import threading
import time
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger(__name__)

# Durations in milliseconds. "client_" names are server receipt of a browser acknowledgement, never browser clocks.
SERVER_LATENCY_NAMES = frozenset({
    "voice_vad_speech", "voice_endpoint", "voice_stt_final", "voice_first_audio", "voice_useful_audio",
    "voice_tts_first_byte", "voice_barge_in_stop", "voice_ttfb", "sdk_stt_duration", "sdk_eou_delay",
    "sdk_stt_transcription_delay", "sdk_llm_ttft", "nlu", "map", "turn_total", "persistence",
})
CLIENT_LATENCY_NAMES = frozenset({"client_delivery_ack"})
LATENCY_NAMES = SERVER_LATENCY_NAMES | CLIENT_LATENCY_NAMES
COUNTER_NAMES = frozenset({
    "voice_interrupt", "voice_duck", "voice_pause", "voice_restore", "voice_cancel_work", "voice_recovery",
    "voice_stt_final_timeout", "voice_stt_no_progress", "voice_metric_missing", "voice_metric_dropped",
    "voice_delivery_ack_missing", "nlu_provider_timeout", "nlu_provider_rate_limited", "nlu_provider_error",
    "voice_false_barge_in",
})
SCHEMA = "CREATE TABLE IF NOT EXISTS voice_metrics (name TEXT NOT NULL, value_ms REAL, recorded_at REAL NOT NULL)"
INDEX = "CREATE INDEX IF NOT EXISTS voice_metrics_name_time ON voice_metrics(name, recorded_at)"
SUMMARY_ROWS = 5000            # newest samples read per name: bounded query and response
_STOP = object()


def _percentiles(values: list) -> dict:
    values = sorted(values)
    return {"count": len(values), "p50_ms": values[(len(values) - 1) // 2],
            "p95_ms": values[max(0, (95 * len(values) + 99) // 100 - 1)]}


class VoiceMetrics:
    def __init__(self, path: Optional[str], enabled: bool, *, queue_size: int = 1000, retention_seconds: float = 86400,
                 max_rows: int = 100_000, busy_timeout_ms: int = 100, batch_size: int = 200,
                 clock: Callable[[], float] = time.time, autostart: bool = True):
        self.path, self.clock = path, clock
        self.retention_seconds, self.max_rows = retention_seconds, max_rows
        self.busy_timeout_ms, self.batch_size = busy_timeout_ms, batch_size
        self.dropped = 0
        self._dropped_reported = 0
        self._queue: queue.Queue = queue.Queue(maxsize=queue_size)
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._closed = False
        self.enabled = bool(enabled and path) and self._prepare()
        if self.enabled and autostart:
            self.start()

    # ------------------------------------------------------------------ setup

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=self.busy_timeout_ms / 1000, isolation_level=None)
        conn.execute(f"PRAGMA busy_timeout={int(self.busy_timeout_ms)}")
        return conn

    def _prepare(self) -> bool:
        # One-time setup per process (never on the audio path): processes starting together contend for the WAL
        # switch and schema, so setup gets a longer timeout and a bounded retry before giving up. Runs synchronously
        # when the store is created; in the voice worker that is after the admission claim (see module docstring).
        for attempt in range(5):
            try:
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(self.path, timeout=2.0, isolation_level=None)
                try:
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute(SCHEMA)
                    conn.execute(INDEX)
                finally:
                    conn.close()
                return True
            except sqlite3.OperationalError as error:
                if ("locked" not in str(error) and "busy" not in str(error)) or attempt == 4:
                    break
                time.sleep(0.05 * (attempt + 1))
            except (OSError, sqlite3.Error):
                break
        logger.warning("voice metrics store unavailable; metrics disabled for this process")
        return False

    def start(self) -> None:
        with self._lock:
            if self.enabled and not self._closed and (self._thread is None or not self._thread.is_alive()):
                self._thread = threading.Thread(target=self._run, name="voice-metrics-writer", daemon=True)
                self._thread.start()
                if not getattr(self, "_atexit", False):
                    atexit.register(self.close)      # bounded flush when a per-call worker process exits
                    self._atexit = True

    # ------------------------------------------------------------------ recording (never blocks, never raises)

    def _offer(self, row) -> bool:
        if not self.enabled or self._closed:
            return False
        try:
            self._queue.put_nowait(row)
            return True
        except queue.Full:
            self.dropped += 1
            return False

    def observe(self, name, value_ms) -> bool:
        try:
            if name not in LATENCY_NAMES or isinstance(value_ms, bool) or not isinstance(value_ms, (int, float)):
                return False
            value = float(value_ms)
            if not math.isfinite(value) or value < 0:
                return False
            return self._offer((name, value, self.clock()))
        except Exception:
            return False

    def count(self, name) -> bool:
        try:
            return name in COUNTER_NAMES and self._offer((name, None, self.clock()))
        except Exception:
            return False

    # ------------------------------------------------------------------ background writer (own connection)

    def _run(self) -> None:
        conn = None
        writes = 0
        while True:
            batch, stop, taken = [], False, 0
            try:
                item = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            taken += 1
            if item is _STOP:
                stop = True
            else:
                batch.append(item)
            while len(batch) < self.batch_size and not stop:
                try:
                    item = self._queue.get_nowait()
                except queue.Empty:
                    break
                taken += 1
                if item is _STOP:
                    stop = True
                else:
                    batch.append(item)
            pending = self.dropped - self._dropped_reported
            if pending > 0:                          # marker event (best-effort), not the dropped-sample count
                batch.append(("voice_metric_dropped", None, self.clock()))
                self._dropped_reported += pending
            try:
                if batch:
                    conn = conn or self._connect()
                    self._write(conn, batch)
                    writes += 1
                    if writes % 50 == 1:
                        self._prune(conn)
            except (OSError, sqlite3.Error):
                self.dropped += len(batch)
                if conn is not None:
                    try:
                        conn.close()
                    except sqlite3.Error:
                        pass
                    conn = None
            finally:
                for _ in range(taken):
                    self._queue.task_done()
            if stop:
                break
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass

    def _write(self, conn: sqlite3.Connection, batch: list) -> None:
        for attempt in range(3):                     # short, bounded retry on lock contention between processes
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.executemany("INSERT INTO voice_metrics(name, value_ms, recorded_at) VALUES (?, ?, ?)", batch)
                conn.execute("COMMIT")
                return
            except sqlite3.OperationalError as error:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                if "locked" not in str(error) and "busy" not in str(error) or attempt == 2:
                    raise
                time.sleep(0.02 * (attempt + 1))

    def _prune(self, conn: sqlite3.Connection) -> None:
        conn.execute("DELETE FROM voice_metrics WHERE recorded_at < ?", (self.clock() - self.retention_seconds,))
        conn.execute("DELETE FROM voice_metrics WHERE rowid <= (SELECT MAX(rowid) FROM voice_metrics) - ?", (self.max_rows,))

    def prune(self) -> bool:
        """Apply retention now (the writer also prunes periodically)."""
        if not self.enabled:
            return False
        try:
            self.flush()
            conn = self._connect()
            try:
                self._prune(conn)
            finally:
                conn.close()
            return True
        except (OSError, sqlite3.Error):
            return False

    # ------------------------------------------------------------------ flush, shutdown, read

    def flush(self, timeout: float = 2.0) -> bool:
        deadline = time.monotonic() + timeout
        while self._queue.unfinished_tasks and time.monotonic() < deadline:
            if self._thread is None or not self._thread.is_alive():
                return False
            time.sleep(0.005)
        return not self._queue.unfinished_tasks

    def close(self, timeout: float = 1.0) -> None:
        """Bounded: flush what can be written within `timeout`, then stop the writer."""
        if self._closed:
            return
        self._closed = True
        thread = self._thread
        if thread is None or not thread.is_alive():
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                self._queue.put(_STOP, timeout=max(0.001, deadline - time.monotonic()))
                break
            except queue.Full:
                continue
        thread.join(max(0.0, deadline - time.monotonic()))

    def summary(self, window_seconds: Optional[float] = None) -> dict:
        if not self.enabled:
            return {}
        self.flush(timeout=1.0)
        since = self.clock() - window_seconds if window_seconds else float("-inf")
        try:
            conn = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=self.busy_timeout_ms / 1000)
            try:
                result = {}
                for name in sorted(LATENCY_NAMES | COUNTER_NAMES):
                    if name in LATENCY_NAMES:
                        rows = conn.execute("SELECT value_ms FROM voice_metrics WHERE name=? AND recorded_at>=? "
                                            "ORDER BY recorded_at DESC LIMIT ?", (name, since, SUMMARY_ROWS)).fetchall()
                        if rows:
                            result[name] = _percentiles([r[0] for r in rows])
                    else:
                        total = conn.execute("SELECT COUNT(*) FROM voice_metrics WHERE name=? AND recorded_at>=?",
                                             (name, since)).fetchone()[0]
                        if total:
                            result[name] = {"count": total}
                return result
            finally:
                conn.close()
        except (OSError, sqlite3.Error):
            return {}


class _Disabled(VoiceMetrics):
    def __init__(self):
        super().__init__(None, False)


_default: Optional[VoiceMetrics] = None
_default_lock = threading.Lock()


def default_metrics() -> VoiceMetrics:
    """Process-wide store from settings; a disabled no-op unless VOICE_METRICS_ENABLED=true."""
    global _default
    from src.config import settings
    if not settings.VOICE_METRICS_ENABLED:
        return _Disabled()
    with _default_lock:
        if _default is None or _default.path != settings.VOICE_METRICS_PATH:
            _default = VoiceMetrics(settings.VOICE_METRICS_PATH, True)
        return _default


def summarize(window_seconds: float = 3600) -> dict:
    """Read path for the private latency API: server-side and client-observed groups, aggregates only.

    `counters.voice_metric_dropped.count` counts marker events (at most one per writer batch), not the number of
    dropped samples, and is best-effort."""
    from src.config import settings
    if not settings.VOICE_METRICS_ENABLED:
        return {"enabled": False}
    data = default_metrics().summary(window_seconds)
    return {"enabled": True, "window_seconds": window_seconds,
            "server": {k: v for k, v in data.items() if k in SERVER_LATENCY_NAMES},
            "client_observed": {k: v for k, v in data.items() if k in CLIENT_LATENCY_NAMES},
            "counters": {k: v for k, v in data.items() if k in COUNTER_NAMES}}
