"""Node 2: extract NLU with complete context and recoverable provider diagnostics."""

from typing import Any, Dict
import logging
from src.core.state import ParrotGoGraphState
from src.services.nlu.errors import ExtractorServiceError
from src.services.nlu.extractor import run_llm_extractor


def _count_provider_error(code):
    """BE-01 observability only: the counter never alters the fallback result above."""
    try:
        from src.services import voice_metrics
        name = {"timeout": "nlu_provider_timeout", "rate_limited": "nlu_provider_rate_limited"}.get(code, "nlu_provider_error")
        voice_metrics.default_metrics().count(name)
    except Exception:
        pass

logger = logging.getLogger(__name__)


def extract_slots_summary(slots: Any) -> Dict[str, Any]:
    return {
        "pickup": slots.get("pickup", {}).get("formatted") or slots.get("pickup", {}).get("raw"),
        "destination": slots.get("destination", {}).get("formatted") or slots.get("destination", {}).get("raw"),
        "vehicle_type": slots.get("vehicle_type", {}).get("value"),
        "pickup_time": slots.get("pickup_time", {}).get("value"),
    }


def extractor_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    context = {
        'nlu_engine': state.get('nlu_engine', 'legacy'),
        'input_event': state.get('input_event', 'user'),
        'preunderstood': state.get('preunderstood'),
        'resume_offer': state.get('resume_offer_context'),
        'pending_address_edits': state.get('pending_address_edits', []),
        "user_text": state["user_current_input"],
        "timezone": state["timezone"],
        "turn_received_at": state["turn_received_at"],
        "last_bot_action": state.get("suggestion_resume_action") or state.get("last_bot_action"),
        "pending_suggestion": state.get("pending_suggestion"),
        "deferred_suggestion": state.get('deferred_suggestion'),
        "suggestion_resume_action": state.get("suggestion_resume_action"),
        "suggestion_reply_polarity": state.get("suggestion_reply_polarity"),
        "booking_status": state.get("booking_status"),
        'booking_revision': state.get('booking_revision', 0),
        "booking_slots": state.get("booking_slots") or {},
        "input_source": state.get('input_source', 'text'),
        "outing_state": state.get('outing_state'),
        "pending_address_phrase": state.get('pending_address_phrase'),
        "pending_location_query": state.get('pending_location_query'),
        "existing_slots_summary": extract_slots_summary(state.get("booking_slots") or {}),
        "recent_dialog_turns": state.get("messages", [])[-6:],
    }
    # Absent means a legacy checkpoint. An explicit None means no decision was
    # offered, even though a business action is still waiting.
    if 'presented_question' in state and state.get('response_plan'):
        context['presented_question'] = state['presented_question']
    from src.services.language import detect_language, is_switch_only, normalize_english
    from src.config import settings as _settings
    language, switched = detect_language(state["user_current_input"], state.get("response_language") or "vi")
    switch_only = switched and is_switch_only(state["user_current_input"])
    if language == "en" and _settings.LLM_MODE == "mock" and not switch_only:
        # The rule parser reads Vietnamese phrasing; live NLU receives the customer's own words.
        context["user_text"] = normalize_english(state["user_current_input"])
    import re as _re
    no_number = bool(_re.search(r"\b(?:không|chẳng|chả)\s+(?:nhớ|biết)\s+(?:số\s+nhà|địa\s+chỉ(?:\s+cụ\s+thể)?)|quên(?:\s+mất)?\s+số\s+nhà",
                                   str(context.get("user_text") or ""), _re.I))
    error = None
    contact_update = {"response_language": language, "language_switched": switched, "no_house_number": no_number}
    from src.services.contact_capture import contact_missing, parse_contact_phone
    asked = ((state.get('last_bot_action') or {}).get('metadata') or {}).get('type') == 'ask_contact'
    captured = parse_contact_phone(state["user_current_input"]) if asked and contact_missing(state) else None
    if asked and contact_missing(state):
        contact_update.update({'customer_phone': captured, 'contact_attempts': 0} if captured else
                              {'contact_attempts': state.get('contact_attempts', 0) + 1})
    try:
        if switch_only:
            result = {"intents": ["unclear"], "primary_intent": "unclear", "extracted_slots": [], "addressed_slots": [],
                      "clarification_response": None, "confidence": 1.0}
        elif captured:
            result = {"intents": ["provide_info"], "primary_intent": "provide_info", "extracted_slots": [], "addressed_slots": [],
                      "clarification_response": None, "confidence": 1.0}
        else:
            if context.get('preunderstood') is not None:
                context['nlu_engine'] = 'model_v2'
            result = run_llm_extractor(context)
    except ExtractorServiceError as exc:
        error = {"provider": exc.provider, "code": exc.code}
        if exc.retry_after is not None:
            error["retry_after"] = str(exc.retry_after)
        logger.warning("NLU unavailable: provider=%s code=%s retry_after=%s session=%s turn=%s",
                       exc.provider, exc.code, exc.retry_after, state.get("session_id"), state.get("turn_index"))
        _count_provider_error(exc.code)
        result = {"intents": ["unclear"], "primary_intent": "unclear", "extracted_slots": [], "addressed_slots": [], "clarification_response": None, "confidence": 0.0}
    except Exception:
        logger.error("NLU internal error: session=%s turn=%s", state.get("session_id"), state.get("turn_index"))
        error = {"provider": "extractor", "code": "internal_error"}
        result = {"intents": ["unclear"], "primary_intent": "unclear", "extracted_slots": [], "addressed_slots": [], "clarification_response": None, "confidence": 0.0}
    from src.core.nodes.cancel_gate import cancel_gate
    result, gate = cancel_gate(state, result)
    resolution = result.get("suggestion_resolution")
    misunderstood = result["intents"] == ["unclear"] and not result["extracted_slots"] and result.get("clarification_response") != "unknown" and resolution != "clarify"
    return {
        **contact_update,
        'preunderstood': None,
        **gate,
        'session_choice': result.get('session_choice'),
        'turn_pending_edits': result.get('pending_changes', []),
        'turn_question_tasks': result.get('question_tasks', []),
        'turn_references': result.get('references', []),
        'nlu_diagnostics': result.get('diagnostics', {}),
        'address_dispute': result.get('address_dispute', False),
        "intents": result["intents"],
        "unsupported_vehicle": result.get('unsupported_vehicle'),
        "address_role_needed": result.get('address_role_needed'),
        "outing_event": result.get('outing_event'),
        "turn_questions": result.get('questions', []),
        "conversation_control": result.get('conversation_control'),
        "primary_intent": result["primary_intent"],
        "turn_extracted_slots": result["extracted_slots"],
        "turn_addressed_slots": result["addressed_slots"],
        "turn_address_confirmation": result.get('address_confirmation'),
        "clarification_response": result["clarification_response"],
        "turn_suggestion_resolution": resolution,
        "suggestion_reply_polarity": result.get("suggestion_polarity") if resolution else (
            state.get("suggestion_reply_polarity") if state.get("suggestion_resume_action") else None
        ),
        "nlu_error": error,
        "nlu_retry_count": state.get("nlu_retry_count", 0) + 1 if error else 0,
        "fallback_count": state.get("fallback_count", 0) if error else state.get("fallback_count", 0) + 1 if misunderstood else 0,
    }
