"""Per-session provider request budgets for staging and voice safety.

The guard is deliberately local and fail-closed: an exhausted reservation
raises before the provider SDK is entered.  It is not a billing guarantee;
provider-side retries, account-level quotas and other processes remain outside
this process.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from src.config import settings


class VoiceBudgetExhausted(RuntimeError):
    """The current session cannot make another request to a provider."""


@dataclass
class SessionBudget:
    expires_at: float
    limits: dict[str, int]

    def __post_init__(self):
        self.used = {name: 0 for name in self.limits}
        self._lock = Lock()

    def reserve(self, provider: str) -> None:
        with self._lock:
            if monotonic() >= self.expires_at:
                raise VoiceBudgetExhausted("voice session duration budget exhausted")
            limit = self.limits.get(provider)
            if limit is None:
                return
            if self.used[provider] >= limit:
                raise VoiceBudgetExhausted(f"{provider} request budget exhausted")
            self.used[provider] += 1


_current: ContextVar[SessionBudget | None] = ContextVar("voice_session_budget", default=None)


def start_session() -> tuple[SessionBudget, object]:
    budget = SessionBudget(
        expires_at=monotonic() + settings.VOICE_MAX_CALL_DURATION_SECONDS,
        limits={
            "llm": settings.VOICE_MAX_LLM_REQUESTS_PER_SESSION,
            "tts": settings.VOICE_MAX_TTS_REQUESTS_PER_SESSION,
            "map": settings.VOICE_MAX_MAP_REQUESTS_PER_SESSION,
        },
    )
    return budget, _current.set(budget)


def close_session(token) -> None:
    try:
        _current.reset(token)
    except ValueError:
        # Cleanup callbacks may run in a different asyncio context. The
        # original context is already unreachable there; clear this context
        # without allowing resource cleanup to fail.
        _current.set(None)


def reserve(provider: str) -> None:
    budget = _current.get()
    if budget is not None:
        budget.reserve(provider)


def current() -> SessionBudget | None:
    return _current.get()
