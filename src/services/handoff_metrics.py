"""Process-local handoff counters; logs carry opaque IDs only, never transcript or phone."""

import logging
import threading

logger = logging.getLogger("parrotgo.handoff")

NAMES = ("handoff_intent_persisted", "handoff_queued", "handoff_recovered", "handoff_recovery_failed")
_lock = threading.Lock()
_counters = dict.fromkeys(NAMES, 0)


def record(name, ref=None):
    with _lock:
        _counters[name] += 1
    logger.info("metric=%s ref=%s", name, ref or "-")


def snapshot():
    with _lock:
        return dict(_counters)
