"""PR-08K: the staging example declares the Hà Nội pilot and cannot start nationwide when a scope variable is missing."""

import re
from pathlib import Path

import pytest

from src.config import Settings

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "deploy/staging.env.example"
FAKE = dict(GOOGLE_CLIENT_ID="fake", GOOGLE_CLIENT_SECRET="fake",
            DASHBOARD_ALLOWED_EMAILS="a@example.test,b@example.test,c@example.test,d@example.test")
SCOPE = ("SERVICE_AREA_MODE", "SERVICE_AREA_PROVINCES", "ADDRESS_VERIFICATION_ENABLED")


def _values():
    pairs = [line.split("=", 1) for line in EXAMPLE.read_text(encoding="utf-8").splitlines()
             if line and not line.startswith("#")]
    return {key: value for key, value in pairs}


def _settings(values):
    fields = {k: v for k, v in values.items() if k in Settings.model_fields and v != ""}
    return Settings(_env_file=None, LLM_MODE="mock", MAP_MODE="mock", RAG_ENABLED=False, DEBUG=False, **{**fields, **FAKE})


def test_staging_example_declares_the_hanoi_pilot_under_production_checks():
    values = _values()
    assert values["APP_ENV"] == "production"
    assert (values["SERVICE_AREA_MODE"], values["SERVICE_AREA_PROVINCES"], values["ADDRESS_VERIFICATION_ENABLED"]) == \
        ("pilot", "Hà Nội", "true")
    s = _settings(values)
    from src.services.admin_normalizer import parse_service_area
    assert s.SERVICE_AREA_MODE == "pilot" and parse_service_area(s.SERVICE_AREA_PROVINCES) == ({"ha noi"}, [])


def test_staging_example_contains_no_secret_values():
    for key, value in _values().items():
        if re.search(r"KEY|SECRET|PASSWORD|TOKEN|EMAILS", key):
            assert value == "", key


@pytest.mark.parametrize("missing", SCOPE)
def test_staging_without_a_scope_variable_refuses_to_start(monkeypatch, missing):
    # tests/conftest.py exports ADDRESS_VERIFICATION_ENABLED=true; a staging host has no such fallback.
    for name in SCOPE:
        monkeypatch.delenv(name, raising=False)
    values = {k: v for k, v in _values().items() if k != missing}
    with pytest.raises(ValueError):
        _settings(values)
