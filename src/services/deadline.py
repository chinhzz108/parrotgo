"""A turn budget propagated into blocking provider work by asyncio.to_thread."""
from contextvars import ContextVar
from time import perf_counter

_deadline = ContextVar('core_deadline', default=None)


def remaining(limit):
    deadline = _deadline.get()
    if deadline is None:
        return limit
    value = min(limit, deadline - perf_counter())
    if value <= 0:
        raise TimeoutError('Turn budget exhausted')
    return value


def active():
    return _deadline.get() is not None


def run_before(deadline, function, *args, **kwargs):
    token = _deadline.set(deadline)
    try:
        remaining(1)
        return function(*args, **kwargs)
    finally:
        _deadline.reset(token)
