"""Node 7: response_synthesizer_node. Renders TTS speech text and updates dialog messages."""

from typing import Any, Dict, List, cast
from src.core.state import BotAction, ParrotGoGraphState
from src.core.time_utils import format_pickup_time_display
from src.core.validators import validate_spoken_text
from src.services.templates import render_template_by_action


def last_bot_text(messages: List[Dict[str, str]]) -> str:
    """Find the most recent bot message."""
    for m in reversed(messages):
        if m.get("role") == "bot":
            return m.get("content", "")
    return ""


REPEAT_HELP = " Nếu cần, mình nói “gặp tổng đài viên” để em chuyển máy hỗ trợ nhé."
_NO_REPEAT_GUARD = {"confirm_booking", "confirm_cancel", "inform_success", "inform_canceled", "human_handoff", "answer_question"}


def _bounded_repeat(state, action, action_text, prev_text):
    """CONV-01: the same question asked again with no new information changes strategy instead of looping.
    First repeat: keep the question and offer the operator. Next repeat: ask continue-or-operator (support_choice).
    Booking/cancellation confirmations and results are never altered here."""
    if (not action_text or action.get("action_type") in _NO_REPEAT_GUARD or state.get("turn_extracted_slots")
            or state.get("nlu_error") or (action.get("metadata") or {}).get("type") == "support_choice"):
        return action, action_text
    help_text = REPEAT_HELP
    if state.get("response_language") == "en":
        from src.services.language import REPEAT_HELP_EN
        help_text = REPEAT_HELP_EN
    if prev_text == action_text + help_text:
        support = {"action_type": "general_reply", "target_slots": action.get("target_slots") or [],
                   "metadata": {"type": "support_choice", "repeat_guard": True}}
        return support, render_template_by_action(action=support, slots=state["booking_slots"])
    if prev_text == action_text:
        return action, action_text + help_text
    return action, action_text


def response_synthesizer_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    """Render clean speech text, validate TTS suitability, and update message history."""
    qa = state.get("qa_response") or {}
    raw_action = state.get("last_bot_action") or {}
    action: BotAction = cast(BotAction, raw_action)
    prev_text = last_bot_text(state.get("messages", []))
    if state.get('conversation_control'):
        action = {**action, 'metadata':{k:v for k,v in (action.get('metadata') or {}).items() if k != 'repeat_previous'}}

    time_display = format_pickup_time_display(
        state["booking_slots"]["pickup_time"], state.get("timezone", "Asia/Ho_Chi_Minh")
    )
    action_text = render_template_by_action(
        action=action,
        slots=state["booking_slots"],
        customer_name=state.get("customer_name"),
        pickup_time_display=time_display,
        previous_bot_text=prev_text,
    )

    english = state.get("response_language") == "en"
    if english:
        from src.services.language import render_en
        action_text = render_en(action, state["booking_slots"]) or action_text
    action, action_text = _bounded_repeat(state, action, action_text, prev_text)
    if english and (action.get("metadata") or {}).get("repeat_guard"):
        from src.services.language import render_en
        action_text = render_en(action, state["booking_slots"])
    if state.get("language_switched"):
        from src.services.language import SWITCH_ACK, trip_context
        context = trip_context(action, state["booking_slots"], "en" if english else "vi")
        action_text = " ".join(x for x in (SWITCH_ACK["en" if english else "vi"], context, action_text) if x).strip()

    qa_text = qa.get("answer_text", "")
    if english and qa_text:
        from src.services.language import qa_en
        qa_text = qa_en(qa)
        answers = (qa.get("metadata") or {}).get("answers")
        if answers:      # the planner reads per-question answers; each is worded in English, facts unchanged
            qa = {**qa, "metadata": {**(qa.get("metadata") or {}),
                                     "answers": [{**a, "answer_text": qa_en(a)} for a in answers if isinstance(a, dict)]}}
    from src.services.booking_suggestions import make_suggestion, render_suggestion_choice, suggestion_valid
    suggestion = state.get("pending_suggestion")
    if suggestion and not suggestion_valid(suggestion, state["booking_slots"]):
        suggestion = None
    if (action.get("metadata") or {}).get("type") == "suggestion_choice":
        action_text = render_suggestion_choice(state)
    elif "ask_question" in state.get("intents", []):
        suggestion = make_suggestion(state, action)
    if action.get("action_type") in {"human_handoff", "confirm_cancel", "inform_success", "inform_canceled"} or state.get("nlu_error"):
        if not state.get("nlu_error"):
            suggestion = None
    if (
        action.get("action_type") == "confirm_booking"
        and (qa.get("metadata") or {}).get("type") == "trip_summary"
    ):
        # The confirmation action already reads the current trip and its question.
        qa_text = ""
    from src.services.response_planner import make_response_plan
    qa = {**qa, 'answer_text':qa_text}
    if not qa_text:
        qa = {}
    planned = make_response_plan(state, action, action_text, qa, suggestion)
    from src.config import settings
    if settings.NATURAL_SPEECH_ENABLED:
        # Keep text in delivery guards and playback exactly synchronized.
        for index, part in enumerate(planned['response_plan']):
            if index:
                import re
                part['text'] = re.sub(r'^Dạ[, ]+', '', part['text'])
        if planned.get('presented_question'):
            questions = [p for p in planned['response_plan'] if p['kind'] == 'question']
            if questions:
                planned['presented_question']['text'] = questions[-1]['text']
    suggestion = planned['pending_suggestion']
    if planned.get('presented_question'):
        question = planned['presented_question']
        question['action'] = {**question['action'], 'metadata':{**(question['action'].get('metadata') or {}), 'has_pending_suggestion':bool(suggestion)}}
    text = ' '.join(part['text'] for part in planned['response_plan']) or 'Dạ em xin nghe ạ.'
    validate_spoken_text(text)

    messages = list(state.get("messages", [])) + [
        {"role": "user", "content": state["user_current_input"]},
        {"role": "bot", "content": text},
    ]

    is_terminal = state.get("booking_status") in {
        "booked",
        "canceled",
        "operator_required",
    }

    return {
        **planned,
        "final_response_text": text,
        "pending_suggestion": suggestion,
        "last_bot_action": {**action, "metadata": {**(action.get("metadata") or {}),
                            "has_pending_suggestion": bool(suggestion) and not state.get("nlu_error")}},
        "messages": messages,
        "is_terminal": is_terminal,
    }
