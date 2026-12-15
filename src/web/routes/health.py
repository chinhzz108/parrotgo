"""Health HTTP routes."""

import asyncio
import os

from fastapi import APIRouter

from src.config import settings
from src.core.time_utils import now_iso
from src.services.latency import summaries
from src.testing import store as test_store

router = APIRouter()


@router.get("/api/health")
async def health_check():
    """Health check endpoint indicating LLM, map modes and LiveKit availability."""
    azure_key = os.getenv("AZURE_SPEECH_KEY")
    azure_region = os.getenv("AZURE_SPEECH_REGION", "southeastasia")

    livekit_url = os.getenv("LIVEKIT_URL", "ws://127.0.0.1:7880")
    livekit_online = False
    if "livekit.cloud" in livekit_url or (
        livekit_url.startswith("wss://") and "127.0.0.1" not in livekit_url
    ):
        livekit_online = bool(
            os.getenv("LIVEKIT_API_KEY") and os.getenv("LIVEKIT_API_SECRET")
        )
    else:
        try:
            import socket

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                livekit_online = s.connect_ex(("127.0.0.1", 7880)) == 0
        except Exception:
            pass

    return {
        "status": "online",
        "production": settings.APP_ENV == "production",
        "customer_auth_enabled": settings.CUSTOMER_AUTH_ENABLED,
        "customer_guest_calling": settings.CUSTOMER_GUEST_CALLING_ENABLED,
        "test_runtime": {} if settings.APP_ENV == 'production' else test_store.runtime(),
        "llm_mode": settings.LLM_MODE,
        "map_mode": settings.MAP_MODE,
        "rag_enabled": settings.RAG_ENABLED,
        "azure_tts_available": bool(azure_key and azure_region),
        "livekit_available": livekit_online,
        "timestamp": now_iso(settings.SESSION_TIMEZONE),
    }


@router.get("/api/latency")
async def latency_summary():
    from src.services import voice_metrics
    # BE-01: persisted voice aggregates (off unless VOICE_METRICS_ENABLED); read off the event loop, never raises.
    try:
        voice = await asyncio.to_thread(voice_metrics.summarize)
    except Exception:
        voice = {"enabled": False, "error": "unavailable"}
    return {"window": "last 200 samples per stage", "stages": summaries(), "voice": voice}
