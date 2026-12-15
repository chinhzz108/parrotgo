"""Stable ASGI entrypoint; state belongs to app.state.runtime."""

import sys
from pathlib import Path

# Also support `python src/web/server.py` from the repository root.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.web.application import create_app
from src.web.presentation import extract_booking_state
from src.web.schemas import CreateSessionRequest, TTSRequest, TurnRequest

app = create_app()

__all__ = [
    "app",
    "create_app",
    "CreateSessionRequest",
    "TurnRequest",
    "TTSRequest",
    "extract_booking_state",
]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.web.server:app", host="127.0.0.1", port=8000, reload=True, proxy_headers=False)
