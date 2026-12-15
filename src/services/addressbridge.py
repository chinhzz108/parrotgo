"""Stable backend facade for Hanoi historical-address resolution.

The optional booking adapter uses local analysis and the existing map client;
this standalone facade keeps its original caller contract.
Callers must preserve candidate ambiguity and must not treat provider
coordinates as house-level verification.
"""

from typing import Any

from src.addressbridge.resolver import resolve
from src.addressbridge.vietmap import VietMapClient


def resolve_hanoi_address(
    raw_text: str,
    *,
    reference_date: str = "2025-06-30",
    trusted_geographic_context: dict[str, Any] | None = None,
    use_vietmap: bool = False,
) -> dict[str, Any]:
    """Return source-backed successor candidates without selecting a booking address."""
    provider = VietMapClient() if use_vietmap else None
    return resolve(raw_text, reference_date, trusted_geographic_context, provider)
