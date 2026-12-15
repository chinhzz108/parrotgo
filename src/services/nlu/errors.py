"""Stable provider failure categories."""

from math import ceil
from typing import Optional


class ExtractorServiceError(RuntimeError):
    """A provider/configuration failure; never reinterpret it with the offline parser."""

    def __init__(self, provider: str, code: str, retry_after: Optional[int] = None):
        super().__init__(code)
        self.provider = provider
        self.code = code
        self.retry_after = retry_after


def _retry_after_seconds(exc: Exception) -> int:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", {})
    try:
        return max(1, min(86400, ceil(float(headers.get("retry-after", "60")))))
    except (ValueError, TypeError, OverflowError):
        return 60
