"""PR-08K.1: customer pages never advertise nationwide booking in the Hà Nội pilot; nationwide serves files unchanged."""

import asyncio
from pathlib import Path

import pytest

from src.config import settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def hanoi(monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)


def test_customer_index_names_the_pilot_scope(hanoi):
    from src.web.routes.pages import serve_index
    body = asyncio.run(serve_index()).body.decode("utf-8")
    assert "Đặt xe trong khu vực Hà Nội" in body and "toàn quốc" not in body


def test_landing_badge_names_the_pilot_scope(hanoi):
    from src.web.routes.pages import serve_landing
    body = asyncio.run(serve_landing()).body.decode("utf-8")
    assert "Đặt xe trong khu vực Hà Nội" in body


def test_customer_index_unchanged_outside_pilot(monkeypatch):
    from src.web.routes.pages import NATIONWIDE_BADGE, serve_index
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", None)
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    assert NATIONWIDE_BADGE in (ROOT / "src/web/static/index.html").read_text(encoding="utf-8")
    assert str(asyncio.run(serve_index()).path).endswith("index.html")
