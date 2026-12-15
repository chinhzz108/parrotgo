"""PR-09D: decide a turn answering a pending cancellation question before any slot is touched.

Runs on the extractor result, before map resolution and the reducer. Only an explicit answer decides: a delivered
"yes" cancels, a "no"/resume continues the booking. Booking information alone, or a "yes" that also carries booking
information, neither cancels nor reaches committed slots; it is held in ``cancel_held_updates`` and replayed through
the normal map/reducer validation when the customer resumes, or discarded when they cancel.

PR-09E: the held store is bounded (last write wins per slot; stopover edits keep their order and meaning), an
overflow keeps what is already held and is announced, and the third ambiguous answer offers the operator as well.
"""

import json
import re
from typing import Any, Dict, List, Tuple

RESUME = re.compile(r"(?:dạ\s+)?(?:tôi\s+|mình\s+)?(?:vẫn\s+)?(?:tiếp tục(?:\s+đặt(?:\s+xe)?)?|đặt\s+tiếp|vẫn\s+đặt(?:\s+xe)?|"
                    r"không\s+hủy(?:\s+nữa)?)(?:\s+(?:ạ|nhé|nha))?[.!]*", re.I)
CANCEL = re.compile(r"(?:(?:dạ|ừ|vâng|ok|thôi|có|phải|đúng(?:\s+rồi)?)[,\s]+)?(?:hủy|hủy\s+đi|hủy\s+luôn|hủy\s+yêu cầu(?:\s+đặt xe)?)(?:\s+(?:đi|ạ|nhé|nha))*[.!]*", re.I)
RESUME_OR_CANCEL = "resume_or_cancel"
SUPPORT_CHOICE = "cancel_support_choice"
CHOICE_QUESTIONS = {RESUME_OR_CANCEL, SUPPORT_CHOICE}
# One entry per slot plus a few ordered stopover edits; a few KB at most inside the checkpoint JSON.
MAX_STOPOVER_OPS = 5
MAX_HELD_ITEMS = 12
MAX_HELD_BYTES = 4096
SUPPORT_AFTER = 3


def merge_held(held: List[Dict[str, Any]], updates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Last write wins for single slots; stopover edits stay ordered and a replace/clear supersedes earlier ones."""
    merged = list(held)
    for update in updates:
        name = update.get("slot_name")
        if name == "stopovers":
            if (update.get("metadata") or {}).get("operation", "replace") in {"replace", "clear"}:
                merged = [u for u in merged if u.get("slot_name") != "stopovers"]
        else:
            merged = [u for u in merged if u.get("slot_name") != name]
        merged.append(update)
    return merged


def _within_limits(held: List[Dict[str, Any]]) -> bool:
    stopovers = sum(1 for u in held if u.get("slot_name") == "stopovers")
    size = len(json.dumps(held, ensure_ascii=False, default=str).encode("utf-8"))
    return stopovers <= MAX_STOPOVER_OPS and len(held) <= MAX_HELD_ITEMS and size <= MAX_HELD_BYTES


def cancel_gate(state: Dict[str, Any], result: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Return (extractor result, gate state: held updates, question to ask, ambiguity count, overflow)."""
    held = list(state.get("cancel_held_updates") or [])
    count = int(state.get("cancel_ambiguity_count") or 0)
    last = state.get("last_bot_action") or {}
    decided = {"cancel_held_updates": [], "cancel_resume_question": False, "cancel_ambiguity_count": 0,
               "cancel_hold_overflow": False}
    if state.get("booking_status") != "cancel_pending" or last.get("action_type") != "confirm_cancel":
        # Held data never outlives the pending question (fail closed: discard).
        return result, decided
    question_type = (last.get("metadata") or {}).get("type")
    text = str(state.get("user_current_input") or "").strip()
    intents = set(result.get("intents") or [])
    updates = list(result.get("extracted_slots") or [])
    # Barge-in: an answer to a question that was never heard in full decides nothing.
    delivered = "presented_question" not in state or state.get("presented_question") is not None

    def ask(new_held, overflow=False):
        return {"cancel_held_updates": new_held, "cancel_resume_question": True,
                "cancel_ambiguity_count": count + 1, "cancel_hold_overflow": overflow}

    if RESUME.fullmatch(text):
        intents = {"deny"}
    elif CANCEL.fullmatch(text):
        # PR-09E.2 (B9): "Hủy đi." answers any pending cancellation question with yes.
        intents = {"confirm"}
        updates = []  # the whole utterance is a cancel phrase: nothing in it is booking data
    if "request_operator" in intents:
        return result, decided
    if delivered and "deny" in intents:
        replay = merge_held(held, updates)
        intents = (intents | {"provide_info"}) if replay else intents
        return {**result, "intents": sorted(intents), "extracted_slots": replay}, decided
    if updates or not delivered:
        # Booking information (with or without a conflicting "yes"/"cancel") is ambiguous: hold, do not apply.
        kept = [i for i in intents if i == "ask_question"]
        held_result = {**result, "intents": kept, "primary_intent": kept[0] if kept else None,
                       "extracted_slots": [], "addressed_slots": []}
        merged = merge_held(held, updates)
        if not _within_limits(merged):
            # Keep everything already held; the new information is refused out loud, never dropped silently.
            return held_result, ask(held, overflow=True)
        return held_result, ask(merged)
    if question_type in CHOICE_QUESTIONS and "confirm" in intents and not CANCEL.fullmatch(text):
        # A bare "yes" to "continue or cancel?" chooses neither.
        return {**result, "intents": [], "primary_intent": None}, ask(held)
    if "confirm" in intents or "cancel" in intents:
        # Cancellation is confirmed (by the reducer, once); provisional data is discarded.
        intents = (intents - {"cancel"}) | {"confirm"}
        return {**result, "intents": sorted(intents)}, decided
    if question_type in CHOICE_QUESTIONS:
        return result, ask(held)
    return result, {**decided, "cancel_held_updates": held}
