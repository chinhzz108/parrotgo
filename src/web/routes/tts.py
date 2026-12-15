"""Tts HTTP routes."""

import os
from secrets import token_urlsafe
from time import perf_counter

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from src.config import settings
from src.services.latency import observe
from src.web.runtime import get_runtime
from src.web.schemas import TTSRequest

router = APIRouter()


@router.post("/api/tts")
async def generate_speech(payload: TTSRequest, request: Request):
    """Generate Vietnamese voice audio using Azure Cognitive Services Neural TTS."""
    runtime = get_runtime(request)
    from src.services.customer_auth import customer_required
    if customer_required(runtime):
        runtime.customer_auth.session(request, write=True, completed=True)
    azure_key = os.getenv("AZURE_SPEECH_KEY")
    azure_region = os.getenv("AZURE_SPEECH_REGION", "southeastasia")

    if not azure_key or not azure_region:
        raise HTTPException(
            status_code=503, detail="Azure Speech Key chưa được cấu hình trong .env"
        )

    url = f"https://{azure_region}.tts.speech.microsoft.com/cognitiveservices/v1"
    voice = payload.voice or "vi-VN-HoaiMyNeural"
    clean_text = (
        payload.text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )

    ssml = f"""<speak version='1.0' xml:lang='vi-VN'>
        <voice name='{voice}'>
            <prosody rate='{payload.speech_rate}'>{clean_text}</prosody>
        </voice>
    </speak>"""

    headers = {
        "Ocp-Apim-Subscription-Key": azure_key,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-16khz-128kbitrate-mono-mp3",
        "User-Agent": "ParrotGo-Web",
    }
    cache_key = (azure_region, voice, headers["X-Microsoft-OutputFormat"], payload.text, payload.speech_rate)
    cacheable = payload.text in runtime.static_speech
    cached = (
        runtime.tts_cache.get(cache_key)
        if cacheable and settings.TTS_CACHE_TTL_SECONDS > 0
        else None
    )
    if cached is not None:
        observe("tts_cache_hit", 0)
        return Response(
            content=cached,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )
    client = runtime.tts_client
    started = perf_counter()
    try:
        upstream = await client.send(
            client.build_request(
                "POST", url, headers=headers, content=ssml.encode("utf-8")
            ),
            stream=True,
        )
    except httpx.HTTPError:
        raise HTTPException(
            status_code=503, detail="Dịch vụ giọng nói tạm thời không phản hồi."
        ) from None
    if upstream.status_code != 200:
        await upstream.aclose()
        raise HTTPException(
            status_code=502, detail="Dịch vụ giọng nói tạm thời không khả dụng."
        )

    async def audio_chunks():
        collected = bytearray()
        first = True
        complete = False
        try:
            async for chunk in upstream.aiter_bytes():
                if not chunk:
                    continue
                if first:
                    observe("tts_first_byte", (perf_counter() - started) * 1000)
                    first = False
                if cacheable:
                    collected.extend(chunk)
                yield chunk
            complete = True
        finally:
            await upstream.aclose()
            observe("tts_transfer", (perf_counter() - started) * 1000)
            if complete and collected:
                runtime.tts_cache.put(
                    cache_key, bytes(collected), settings.TTS_CACHE_TTL_SECONDS
                )

    return StreamingResponse(
        audio_chunks(), media_type="audio/mpeg", headers={"Cache-Control": "no-store"}
    )


@router.post("/api/tts/tickets")
async def create_tts_ticket(payload: TTSRequest, request: Request):
    runtime = get_runtime(request)
    # Native <audio> streams MP3 across browsers. Keep address text out of URLs;
    # the URL contains only a short-lived, one-use unpredictable ticket.
    token = token_urlsafe(24)
    runtime.tts_tickets.put(token, payload.model_dump(), 60)
    return {"audio_url": f"/api/tts/stream/{token}"}


@router.get("/api/tts/stream/{token}")
async def stream_tts_ticket(token: str, request: Request):
    runtime = get_runtime(request)
    payload = runtime.tts_tickets.pop(token)
    if payload is None:
        raise HTTPException(status_code=404, detail="Yêu cầu giọng nói đã hết hạn.")
    return await generate_speech(TTSRequest(**payload), request)
