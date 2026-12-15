"""PR-01: offline tests ignore the developer .env; runtime still loads it."""

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from src.config import Settings, settings

ROOT = Path(__file__).resolve().parents[1]


def test_settings_are_hermetic_under_pytest():
    assert os.environ["PARROTGO_DISABLE_DOTENV"] == "1"
    assert Settings.model_config["env_file"] is None
    assert settings.LLM_MODE == "mock" and settings.MAP_MODE == "mock" and settings.RAG_ENABLED is False
    assert settings.CUSTOMER_ACCOUNT_LIMIT == 0
    tmp = (ROOT / ".tmp").resolve()
    for path in (settings.PERSISTENT_DB_PATH, settings.ADMISSION_DB_PATH, settings.CHROMA_DATA_DIR, settings.GEO_DATA_PATH):
        assert Path(path).resolve().is_relative_to(tmp)


def test_no_provider_credentials_reach_tests():
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "CEREBRAS_API_KEY", "VIETMAP_API_KEY", "GOOGLE_CLIENT_SECRET"):
        assert not getattr(settings, key, None)
    from src.addressbridge.vietmap import _configured_key
    assert _configured_key() is None


def test_web_entrypoint_import_does_not_load_dotenv():
    import src.web.application  # noqa: F401  (formerly ran load_dotenv at import)
    assert "CUSTOMER_ACCOUNT_LIMIT" not in os.environ
    assert Settings().CUSTOMER_ACCOUNT_LIMIT == 0


def test_external_network_is_blocked():
    with pytest.raises(RuntimeError, match="network connection"):
        socket.create_connection(("192.0.2.1", 443), timeout=0.1)


def _runtime_settings(tmp_path, extra_env):
    (tmp_path / ".env").write_text("CUSTOMER_ACCOUNT_LIMIT=7\nLLM_MODE=mock\nMAP_MODE=mock\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in {"PARROTGO_DISABLE_DOTENV", "CUSTOMER_ACCOUNT_LIMIT"}}
    env.update(PYTHONPATH=str(ROOT), **extra_env)
    code = "from src.config import Settings; print(Settings().CUSTOMER_ACCOUNT_LIMIT)"
    return subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                          capture_output=True, text=True, check=True).stdout.strip()


def test_runtime_outside_pytest_still_reads_dotenv(tmp_path):
    assert _runtime_settings(tmp_path, {}) == "7"


def test_disable_switch_ignores_dotenv(tmp_path):
    assert _runtime_settings(tmp_path, {"PARROTGO_DISABLE_DOTENV": "1"}) == "0"
