"""Read key-accessible provider model catalogs and safe quota response headers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import io
from pathlib import Path
import re
import sys
import wave

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import settings


def safe_headers(response):
    return {key: value for key, value in response.headers.items()
            if "ratelimit" in key.lower() or key.lower() == "retry-after"}


def inspect(provider, base_url, key, probe):
    if not key:
        return {"provider": provider, "error": "missing_key"}
    with httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {key}"}, timeout=25) as client:
        response = client.get("/models")
        result = {"provider": provider, "catalog_status": response.status_code,
                  "catalog_headers": safe_headers(response), "models": response.json().get("data", [])}
        if probe and response.is_success:
            previous = {}
            if probe == "extras":
                old = json.loads(Path("reports/provider-models-20261012.json").read_text(encoding="utf-8"))
                previous = {model["id"]: model.get("probe", {}) for entry in old["providers"]
                            if entry["provider"] == provider for model in entry["models"]}
            for model in result["models"]:
                model_id = model["id"]
                if probe == "extras" and previous.get(model_id, {}).get("http_status"):
                    model["probe"] = previous[model_id]
                    continue
                if probe != "extras" and any(word in model_id.lower() for word in ("whisper", "tts", "orpheus", "guard", "compound")):
                    model["probe"] = {"status": "not_tested_non_nlu"}
                    continue
                body = {"model": model_id, "messages": [{"role": "user", "content": "Reply with only OK."}],
                        "max_completion_tokens": 64, "temperature": 0}
                if "qwen" in model_id.lower():
                    body["reasoning_effort"] = "none"
                elif "gpt-oss" in model_id.lower():
                    body["reasoning_effort"] = "low"
                if "whisper" in model_id:
                    audio = io.BytesIO()
                    with wave.open(audio, "wb") as wav:
                        wav.setnchannels(1)
                        wav.setsampwidth(2)
                        wav.setframerate(16000)
                        wav.writeframes(b"\0" * 32000)
                    reply = client.post("/audio/transcriptions", data={"model": model_id}, files={"file": ("silence.wav", audio.getvalue(), "audio/wav")})
                elif "orpheus" in model_id:
                    arabic = "arabic" in model_id
                    reply = client.post("/audio/speech", json={"model": model_id, "input": "مرحبا" if arabic else "Hello", "voice": "fahad" if arabic else "troy", "response_format": "wav"})
                else:
                    reply = client.post("/chat/completions", json=body)
                data = reply.json() if "json" in reply.headers.get("content-type", "") else {}
                detail = data.get("error", {})
                message = str(detail.get("message", "")) if isinstance(detail, dict) else str(detail)
                message = message.replace(key, "[redacted]")
                message = re.sub(r"org_[A-Za-z0-9_-]+", "[redacted]", message)
                model["probe"] = {"http_status": reply.status_code, "headers": safe_headers(reply),
                                  "error": message, "usage": data.get("usage"),
                                  "finish_reason": (data.get("choices") or [{}])[0].get("finish_reason")}
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--extras", action="store_true", help="Test unverified audio/safety models while retaining existing chat probes")
    args = parser.parse_args()
    probe = "extras" if args.extras else args.probe
    targets = [("cerebras", "https://api.cerebras.ai/v1", settings.CEREBRAS_API_KEY, probe),
               ("groq", "https://api.groq.com/openai/v1", settings.GROQ_API_KEY, probe)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda target: inspect(*target), targets))
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "providers": results}
    output = Path("reports/provider-models-20261012.json")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({entry["provider"]: [{"id": model["id"], "probe": model.get("probe")} for model in entry["models"]] for entry in results}, ensure_ascii=False, indent=2))
