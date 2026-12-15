"""Live requests and shared provider cooldowns."""

import json
import re
from math import ceil
from threading import Lock
from time import monotonic
from time import monotonic as cooldown_time
from typing import Any, Dict

from src.config import settings
from src.core.validators import validate_extractor_output
from src.services.nlu.errors import ExtractorServiceError, _retry_after_seconds
from src.services.nlu.prompt import _build_live_prompt
from src.services.nlu.rules import (
    _candidate_order_is_spoken,
    _explicit_address_request,
    _has_question,
    _result,
    is_booking_guidance_question,
)

_cooldown_lock = Lock()


_provider_cooldowns: Dict[tuple, float] = {}


def extract_live(context: Dict[str, Any]) -> Dict[str, Any]:
    context = {**context, 'require_spoken_source': True}
    mode, key, model = validate_provider_configuration()
    # Keep deterministic local replies available, but do not hammer a provider
    # that has explicitly asked us to wait. Scope cooldown to its configuration.
    provider_profile = (mode, model, key)
    with _cooldown_lock:
        remaining = _provider_cooldowns.get(provider_profile, 0) - cooldown_time()
        if remaining > 0:
            raise ExtractorServiceError(mode, "rate_limited", ceil(remaining))
        _provider_cooldowns.pop(provider_profile, None)
    timeout = max(1.0, float(getattr(settings, "LLM_TIMEOUT_SECONDS", 20)))
    retries = max(0, int(getattr(settings, "LLM_MAX_RETRIES", 0)))
    if context.get('nlu_engine') == 'model_v2':
        from src.services.nlu.model import build_prompt
        prompt = build_prompt(context)
    else:
        prompt = _build_live_prompt(context)
    from src.services.provider_clients import provider_client

    try:
        from src.services.voice_cost_guard import reserve
        reserve("llm")
        if mode == "gemini":
            from google import genai
            from google.genai import errors, types

            deadline = monotonic() + timeout
            with provider_client(
                "gemini",
                (key, timeout, retries),
                lambda: genai.Client(
                    api_key=key,
                    http_options=types.HttpOptions(
                        timeout=int(timeout * 1000),
                        retry_options=types.HttpRetryOptions(attempts=retries + 1),
                    ),
                ),
            ) as client:
                gen_cfg = types.GenerateContentConfig(
                    system_instruction=prompt,
                    response_mime_type="application/json",
                    temperature=0,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        disable=True
                    ),
                    thinking_config=types.ThinkingConfig(
                        thinking_budget=settings.GEMINI_THINKING_BUDGET
                    )
                    if settings.GEMINI_THINKING_BUDGET is not None
                    else None,
                )
                try:
                    response = client.models.generate_content(
                        model=settings.GEMINI_MODEL,
                        contents=str(context.get("user_text") or ""),
                        config=gen_cfg,
                    )
                except errors.ClientError as exc:
                    # Retry only a rejected optional thinking setting, within
                    # the original request's time budget. Never retry timeouts.
                    if (
                        exc.code != 400
                        or gen_cfg.thinking_config is None
                        or "thinking" not in str(exc).lower()
                    ):
                        raise
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise ExtractorServiceError(mode, "timeout") from None
                    gen_cfg.thinking_config = None
                    gen_cfg.http_options = types.HttpOptions(
                        timeout=max(1, int(remaining * 1000)),
                        retry_options=types.HttpRetryOptions(attempts=1),
                    )
                    response = client.models.generate_content(
                        model=settings.GEMINI_MODEL,
                        contents=str(context.get("user_text") or ""),
                        config=gen_cfg,
                    )
                raw_text = response.text
        else:
            from openai import OpenAI

            base_url = (
                "https://api.cerebras.ai/v1"
                if mode == "cerebras"
                else "https://api.groq.com/openai/v1"
            )
            # Share transport reuse and NLU settings; Qwen on Cerebras does
            # not support Groq's reasoning_format="hidden" setting.
            reasoning = {"reasoning_effort": "none"}
            if mode == "groq":
                reasoning["reasoning_format"] = "hidden"
            with provider_client(
                mode,
                (key, timeout, retries, base_url),
                lambda: OpenAI(
                    base_url=base_url,
                    api_key=key,
                    timeout=timeout,
                    max_retries=retries,
                ),
            ) as client:
                completion = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": prompt},
                        {
                            "role": "user",
                            "content": str(context.get("user_text") or ""),
                        },
                    ],
                    response_format={"type": "json_object"},
                    temperature=0,
                    max_completion_tokens=1200 if context.get('nlu_engine') == 'model_v2' else 500,
                    extra_body=reasoning,
                )
                raw_text = completion.choices[0].message.content
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise ExtractorServiceError(mode, "empty_response")
        cleaned = re.sub(
            r"^\s*\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60\s*$",
            "",
            raw_text.strip(),
            flags=re.IGNORECASE,
        )
        raw = json.loads(cleaned)
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("intents"), list)
            or not isinstance(raw.get("extracted_slots"), list)
        ):
            raise ExtractorServiceError(mode, "invalid_response")
        if context.get('nlu_engine') == 'model_v2':
            # No linguistic rewriting after inference. Validation lives at the
            # shared model boundary, including SDK fixtures and replay.
            return raw
        # A bare preposition answers the active address question, even with other slots.
        previous = context.get("last_bot_action") or {}
        focus_targets = previous.get("target_slots") or []
        utterance = str(context.get("user_text") or "")
        if (
            previous.get("action_type") == "clarify_address"
            and len(focus_targets) == 1
            and re.match(r"^(?:dạ\s+)?(?:ở|tại)\s+", utterance, re.IGNORECASE)
            and not _explicit_address_request(utterance)
        ):
            focus = focus_targets[0]
            for update in raw["extracted_slots"]:
                if isinstance(update, dict) and update.get("slot_name") == "pickup":
                    update["slot_name"] = focus
                    metadata = update.get("metadata")
                    metadata = dict(metadata) if isinstance(metadata, dict) else {}
                    metadata.update(
                        operation="augment", action="disambiguation_resolve"
                    )
                    update["metadata"] = metadata
            addressed_slots = raw.get("addressed_slots")
            if isinstance(addressed_slots, list):
                raw["addressed_slots"] = [
                    focus if target == "pickup" else target
                    for target in addressed_slots
                ]
        if not _candidate_order_is_spoken(context):
            rejected_targets = {
                update.get("slot_name")
                for update in raw["extracted_slots"]
                if isinstance(update, dict)
                and isinstance(update.get("metadata"), dict)
                and "candidate_selection" in update["metadata"]
            }
            if rejected_targets:
                raw["extracted_slots"] = [
                    update
                    for update in raw["extracted_slots"]
                    if not (
                        isinstance(update, dict)
                        and isinstance(update.get("metadata"), dict)
                        and "candidate_selection" in update["metadata"]
                    )
                ]
                raw["intents"] = [
                    intent for intent in raw["intents"] if intent != "confirm"
                ]
                raw["addressed_slots"] = [
                    target
                    for target in raw.get("addressed_slots", [])
                    if target not in rejected_targets
                ]
                if not raw["extracted_slots"]:
                    raw["intents"] = ["unclear"]
                    raw["clarification_response"] = None
        if is_booking_guidance_question(str(context.get("user_text") or "")):
            return validate_extractor_output(_result(["ask_question"], [], []), context)
        from src.services.vehicle_advice import stated_passengers
        actual_passengers = stated_passengers(utterance)
        if _has_question(utterance.lower()) and actual_passengers is None:
            raw["extracted_slots"] = [
                u
                for u in raw["extracted_slots"]
                if not isinstance(u, dict) or u.get("slot_name") != "passengers"
            ]
            raw["addressed_slots"] = [
                s for s in raw.get("addressed_slots", []) if s != "passengers"
            ]
        elif _has_question(utterance.lower()):
            raw['extracted_slots'] = [u for u in raw.get('extracted_slots', [])
                if not isinstance(u, dict) or u.get('slot_name') != 'passengers' or u.get('value') == actual_passengers]
        return validate_extractor_output(raw, context)
    except ExtractorServiceError:
        raise
    except Exception as exc:
        # Store only stable categories; exception bodies can contain provider/private data.
        if (
            getattr(exc, "status_code", None) == 429
            or getattr(exc, "code", None) == 429
        ):
            retry_after = _retry_after_seconds(exc)
            with _cooldown_lock:
                _provider_cooldowns[provider_profile] = cooldown_time() + retry_after
            raise ExtractorServiceError(mode, "rate_limited", retry_after) from None
        kind = type(exc).__name__.lower()
        code = (
            "timeout"
            if "timeout" in kind
            else "invalid_response"
            if isinstance(exc, (json.JSONDecodeError, ValueError, TypeError))
            else "provider_error"
        )
        raise ExtractorServiceError(mode, code) from None


def validate_provider_configuration() -> tuple[str, str, str]:
    mode = settings.LLM_MODE
    if mode == "mock":
        raise ValueError("Mock mode must be handled by the extractor")
    if mode not in {"gemini", "groq", "cerebras"}:
        raise ExtractorServiceError(str(mode), "unsupported_provider")
    key = getattr(settings, f"{mode.upper()}_API_KEY")
    model = getattr(settings, f"{mode.upper()}_MODEL")
    if not key:
        raise ExtractorServiceError(mode, "missing_api_key")
    return mode, key, model
