"""A shared per-target HTTP request budget, propagated into executor workers."""
from contextvars import ContextVar
from contextlib import contextmanager
from threading import Lock

_budget = ContextVar('map_request_budget', default=None)


class BudgetExhausted(TimeoutError):
    """Per-target provider request ceiling reached (PR-08C Q4). Still a TimeoutError for old callers."""


class RequestBudget:
    def __init__(self, limit=6):
        self.left = limit
        self.lock = Lock()
        from src.services.voice_cost_guard import current
        self.session_budget = current()

    def consume(self):
        with self.lock:
            if self.left <= 0:
                raise BudgetExhausted('Map request budget exhausted')
            self.left -= 1
        if self.session_budget is not None:
            self.session_budget.reserve('map')


@contextmanager
def use_budget(budget):
    token = _budget.set(budget)
    try:
        yield
    finally:
        _budget.reset(token)


def consume():
    budget = _budget.get()
    if budget is not None:
        budget.consume()
