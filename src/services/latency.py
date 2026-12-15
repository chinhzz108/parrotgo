"""Bounded latency measurements without storing utterances or credentials."""

from collections import defaultdict, deque
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import logging
from threading import Lock
from time import perf_counter

logger = logging.getLogger(__name__)
_turn = ContextVar("latency_turn", default=None)
_samples = defaultdict(lambda: deque(maxlen=200))
_lock = Lock()


def observe(name: str, milliseconds: float) -> None:
    value = round(milliseconds, 2)
    current = _turn.get()
    if current is not None:
        current[name] = round(current.get(name, 0) + value, 2)
    with _lock:
        _samples[name].append(value)


def summaries() -> dict:
    with _lock:
        snapshot = {key: sorted(values) for key, values in _samples.items() if values}
    return {key: {"count": len(values), "p50_ms": values[(len(values) - 1) // 2],
                  "p95_ms": values[max(0, (95 * len(values) + 99) // 100 - 1)]}
            for key, values in snapshot.items()}


@contextmanager
def measure(name: str):
    start = perf_counter()
    try:
        yield
    finally:
        observe(name, (perf_counter() - start) * 1000)


@contextmanager
def track_turn():
    values = {}
    token = _turn.set(values)
    try:
        with measure("turn_total"):
            yield values
    finally:
        _turn.reset(token)
        logger.info("turn_latency_ms=%s", values)


def timed_node(name, function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with measure(name):
            return function(*args, **kwargs)
    return wrapped
