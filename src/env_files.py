"""Single switch for every .env loader; default runtime behaviour is unchanged."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DISABLE_DOTENV_VAR = "PARROTGO_DISABLE_DOTENV"


def dotenv_enabled() -> bool:
    # Test harnesses set this before importing src so a developer's .env
    # cannot leak keys or values into hermetic runs.
    return os.environ.get(DISABLE_DOTENV_VAR, "").strip().lower() not in {"1", "true", "yes"}


def load_project_dotenv() -> None:
    if dotenv_enabled():
        from dotenv import load_dotenv
        load_dotenv(PROJECT_ROOT / ".env")
