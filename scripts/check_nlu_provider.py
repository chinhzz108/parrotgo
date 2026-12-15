"""Probe configured NLU with synthetic data and safe provider diagnostics."""

import json
import re
import sys
from time import perf_counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import settings
from src.services.llm_extractor import ExtractorServiceError, run_llm_extractor
from src.services.provider_clients import provider_client


@contextmanager
def inspected_client(*args, **kwargs):
    with provider_client(*args, **kwargs) as client:
        if settings.LLM_MODE in {"groq", "cerebras"}:
            original = client.chat.completions.create

            def create(**request):
                try:
                    response = original(**request)
                except Exception as exc:
                    body = getattr(exc, "body", None)
                    detail = body.get("error", body) if isinstance(body, dict) else {}
                    message = str(detail.get("message", "")) if isinstance(detail, dict) else ""
                    message = re.sub(r"(?:org_|gsk_|csk-)[A-Za-z0-9_-]+", "[redacted]", message)
                    response = getattr(exc, "response", None)
                    retry_after = response.headers.get("retry-after") if response is not None else None
                    print(json.dumps({"exception": type(exc).__name__, "status": getattr(exc, "status_code", None), "code": getattr(exc, "code", None), "detail": message, "retry_after": retry_after}))
                    raise
                choice = response.choices[0]
                print(json.dumps({"finish_reason": choice.finish_reason, "content": choice.message.content, "usage": response.usage.model_dump() if response.usage else None}, ensure_ascii=False))
                return response

            with patch.object(client.chat.completions, "create", create):
                yield client
        else:
            yield client


if __name__ == "__main__":
    print(json.dumps({"provider": settings.LLM_MODE, "model": getattr(settings, f"{settings.LLM_MODE.upper()}_MODEL", None)}))
    with patch("src.services.provider_clients.provider_client", inspected_client):
        started = perf_counter()
        try:
            result = run_llm_extractor({
                "user_text": "Cho tôi xe 7 chỗ đón ngay bây giờ.",
                "booking_slots": {},
                "timezone": "Asia/Ho_Chi_Minh",
                "turn_received_at": "2026-10-12T03:00:00+07:00",
            })
            print(json.dumps({"seconds": round(perf_counter() - started, 3), "result": result}, ensure_ascii=False))
        except ExtractorServiceError as exc:
            print(json.dumps({"nlu_error": {"provider": exc.provider, "code": exc.code}}))
