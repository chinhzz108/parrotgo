"""Node 6: action_policy_node. Read-only policy selecting the next bot action."""

from typing import Any, Dict, List
from src.core.state import BotAction, ParrotGoGraphState
from src.core.validators import (
    CORE_SLOTS,
    capacity_conflict,
    address_ready,
    address_targets,
    get_target,
    next_missing_requested_slot,
)


def action_result(kind: str, targets: List[str], status: str, **metadata: Any) -> Dict[str, Any]:
    """Helper formatting policy output."""
    action: BotAction = {
        "action_type": kind,  # type: ignore
        "target_slots": targets,
        "metadata": metadata,
    }
    return {
        "last_bot_action": action,
        "booking_status": status,
        "current_focus": targets[0] if targets else None,
    }


def _yes_can_confirm(slot: Dict[str, Any]) -> bool:
    """CONV-01: a yes/no read-back is asked only when "yes" can complete it (address_dialogue's confirm branch:
    a full, serviceable address). Otherwise the slot's own clarification (distinguish/narrow/...) is asked."""
    from src.services.driver_address import has_full_address
    if slot.get("status") == "needs_clarification" and slot.get("clarification_kind"):
        return False
    return has_full_address(slot) and bool(slot.get("service_area_allowed"))


def action_policy_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    """Select next bot action purely from read-only inspection of state."""
    status = state["booking_status"]
    slots = state["booking_slots"]
    intents = set(state.get("intents", []))
    if state.get('end_after_support_silence'):
        return action_result('inform_canceled', [], 'canceled', reason='no_response')

    # Terminal states preservation
    if status == "canceled":
        return action_result("inform_canceled", [], status)
    if status in {"booked", "booking_pending"}:
        return action_result("inform_success", [], status)
    if status == "operator_required":
        return action_result("human_handoff", [], status, reason=state.get("handoff_reason"))

    if state.get("nlu_error"):
        error = state["nlu_error"] or {}
        subtype = "nlu_rate_limited" if error.get("code") == "rate_limited" else "nlu_unavailable" if state.get("nlu_retry_count", 0) >= 2 else "nlu_retry"
        result = action_result("general_reply", [], status, type=subtype, retry_after=error.get('retry_after'))
        # The error response is not a new booking question. Preserve the action
        # so a subsequent confirmation/address reply retains its original role.
        previous = state.get("last_bot_action")
        if previous and (previous.get("metadata") or {}).get("type") not in {"nlu_retry", "nlu_unavailable", "nlu_rate_limited"}:
            result["nlu_resume_action"] = previous
        return result

    if "request_operator" in intents:
        return action_result("human_handoff", [], "operator_required", reason="operator_requested")

    previous = state.get("turn_previous_action") or {}
    previous_target = (previous.get("target_slots") or [None])[0]
    asked_slot = slots.get(previous_target) or {} if previous_target in {"pickup", "destination"} else {}
    from src.services.vague_location import generic_landmark
    vague = generic_landmark(asked_slot.get("raw")) if asked_slot.get("status") == "needs_clarification" else None
    if vague and (previous.get("metadata") or {}).get("type") != "generic_landmark":
        # PROD-03: "gần chợ" names only a kind of place; ask once which one instead of asking for a province.
        return action_result("clarify_address", [previous_target], status, type="generic_landmark", **vague)
    if (state.get("no_house_number") and previous.get("action_type") == "ask_slot" and previous_target == "pickup"
            and not asked_slot.get("raw") and not state.get("turn_extracted_slots")
            and (previous.get("metadata") or {}).get("type") != "nearby_landmark"):
        # PROD-03: nothing is known yet and the customer cannot give an address: ask once for a nearby landmark.
        return action_result("ask_slot", ["pickup"], status, type="nearby_landmark")
    if (state.get("no_house_number") and previous.get("action_type") == "clarify_address"
            and asked_slot.get("raw") and asked_slot.get("status") == "needs_clarification"
            and (previous.get("metadata") or {}).get("type") != "nearby_landmark"):
        # LOC-01: a street/place is known but not the number: ask once for something nearby. With nothing known,
        # or after the landmark question was already asked, the existing failure/support path applies.
        return action_result("clarify_address", [previous_target], status, type="nearby_landmark")
    if state.get("language_switched") and intents <= {"unclear"} and previous.get("action_type"):
        # LOC-01: "Can we speak Vietnamese?" changes the language, not the trip; ask the same question again.
        return action_result(previous["action_type"], previous.get("target_slots") or [], status,
                             **{k: v for k, v in (previous.get("metadata") or {}).items() if k != "has_pending_suggestion"})

    if "cancel" in intents or status == "cancel_pending":
        if state.get("cancel_resume_question"):
            from src.core.nodes.cancel_gate import SUPPORT_AFTER
            # PR-09E: a repeated ambiguous answer, or held data that cannot grow, also offers the operator.
            if state.get("cancel_hold_overflow") or (state.get("cancel_ambiguity_count") or 0) >= SUPPORT_AFTER:
                return action_result("confirm_cancel", [], "cancel_pending", type="cancel_support_choice",
                                     overflow=bool(state.get("cancel_hold_overflow")))
            return action_result("confirm_cancel", [], "cancel_pending", type="resume_or_cancel")
        return action_result("confirm_cancel", [], "cancel_pending")

    if state.get('awaiting_support_choice'):
        resume = state.get('support_resume_action') or {}
        return action_result('general_reply', resume.get('target_slots') or [], 'collecting', type='support_choice')
    if state.get('unsupported_vehicle') or slots['vehicle_type'].get('value') == 'xe_may':
        return action_result('ask_slot', ['vehicle_type'], 'collecting', type='unsupported_vehicle')
    if state.get('address_role_needed'):
        return action_result('general_reply', [], status, type='address_role', phrase=state['address_role_needed'])
    if state.get('pending_address_phrase') and not state.get('turn_extracted_slots'):
        return action_result('general_reply', [], 'collecting', type='address_role', phrase=state['pending_address_phrase'])
    if state.get('address_dispute'):
        return action_result('general_reply', [], 'collecting', type='address_dispute')
    if state.get('pending_location_query'):
        return action_result('general_reply', [], 'collecting', type='location_query')
    if state.get('outing_state') and not state.get('conversation_control'):
        from src.services.outing import render_outing
        return action_result('general_reply', [], 'collecting', type='outing', text=render_outing(state['outing_state']))

    if state.get("turn_suggestion_resolution") == "clarify" and state.get("pending_suggestion"):
        resume = state.get("suggestion_resume_action") or {}
        return action_result("general_reply", resume.get("target_slots") or [], status, type="suggestion_choice")

    if state.get("clarification_response") == "continue" and state.get("support_resume_action"):
        resume = state["support_resume_action"]
        return action_result(resume["action_type"], resume.get("target_slots") or [], "collecting", **(resume.get("metadata") or {}))

    if state.get("tool_status") == "API_ERROR" and state.get("map_retry_count", 0) < 2:
        return action_result("general_reply", [], status, type="map_retry")

    reason = state.get("handoff_reason")
    if (
        "request_operator" in intents
        or reason
        or state.get("tool_status") == "API_ERROR"
    ):
        reason = reason or "api_error"
        return action_result("human_handoff", [], "operator_required", reason=reason)

    if state.get('pending_address_edits'):
        for target in state['pending_address_edits']:
            slot = get_target(slots, target)
            if address_ready(slot, 'pickup' if target == 'pickup' else 'destination'):
                return action_result('ask_slot', [target], 'collecting', type='replace_address')
    if state.get("pending_modify_target") and not state.get('pending_address_edits'):
        return action_result("general_reply", [], "collecting", type="ask_modify_slot")

    if "repeat_request" in intents and not state.get("turn_extracted_slots"):
        previous = state.get("last_bot_action") or {}
        if previous:
            meta = {**(previous.get("metadata") or {}), "repeat_previous": not bool(state.get('conversation_control'))}
            return action_result(
                previous["action_type"],
                previous.get("target_slots") or [],
                status,
                **meta,
            )

    if capacity_conflict(slots):
        return action_result(
            "general_reply", ["vehicle_type"], "collecting", type="capacity_conflict",
            passengers=slots["passengers"]["value"],
            vehicle_type=slots["vehicle_type"]["value"],
        )

    previous = state.get("turn_previous_action") or {}
    previous_targets = previous.get("target_slots") or []
    if "ask_question" in intents and not state.get("turn_extracted_slots") and len(previous_targets) == 1:
        target = previous_targets[0]
        slot = get_target(slots, target)
        kind = previous.get("action_type")
        still_pending = (
            (kind == "confirm_slots" and slot.get("requires_confirmation"))
            or (kind == "clarify_address" and (slot.get("status") == "needs_clarification" or slot.get("requires_confirmation")))
            or (kind == "ask_slot" and slot.get("status") in {"empty", "needs_clarification"})
        )
        if still_pending:
            metadata = {k: v for k, v in (previous.get("metadata") or {}).items() if k not in {"repeat_previous", "suppress_action_text"}}
            return action_result(kind, previous_targets, status, **metadata)

    # Multi-step confirmation must precede any generic confirmation request.
    for target in address_targets(slots):
        slot = get_target(slots, target)
        if slot.get("clarification_kind") in {"confirm_area", "confirm_composed", "confirm_place", "support_choice"}:
            return action_result("clarify_address", [target], "collecting", type=slot["clarification_kind"])

    # Every selected full address is read back, including database results.
    for target in address_targets(slots):
        if get_target(slots, target).get('clarification_kind') == 'bridge_candidates':
            return action_result('clarify_address', [target], 'collecting', type='bridge_candidates')

    for target in address_targets(slots):
        slot = get_target(slots, target)
        if slot.get("requires_confirmation") and _yes_can_confirm(slot):
            return action_result(
                "confirm_slots", [target], "collecting", type="proposed_address"
            )

    # Clarification follows provider results and explicit customer details.
    for target in address_targets(slots):
        slot = get_target(slots, target)
        if slot.get("status") == "needs_clarification":
            return action_result(
                "clarify_address",
                [target],
                "collecting",
                type=slot.get("clarification_kind") or "narrow",
                no_progress=(state.get('address_progress') or {}).get(target, 0),
            )

    # Guest calls must provide a contact number before the final booking
    # confirmation; the guest storage key is not a customer phone number.
    if state.get("ready_to_book") and state.get("contact_required") and not state.get("customer_phone"):
        return action_result("general_reply", [], "confirming", type="ask_contact")

    # Ready to book -> Confirm booking
    if state.get("ready_to_book"):
        from src.services.contact_capture import contact_missing
        if contact_missing(state):
            # AUTH-01: a guest booking needs a callback number; ask explicitly, never invent one.
            if state.get("contact_attempts", 0) >= 3:
                return action_result("general_reply", [], "collecting", type="support_choice")
            return action_result("general_reply", [], "collecting", type="ask_contact")
        extra = {"contact_phone": state.get("customer_phone")} if state.get("contact_required") else {}
        return action_result(
            "confirm_booking",
            CORE_SLOTS,
            "confirming",
            booking_revision=state.get("booking_revision", 0),
            **extra,
        )

    if intents == {"unclear"}:
        previous = state.get('support_resume_action') or state.get('turn_previous_action') or {}
        if previous and max((state.get('dialogue_failures') or {}).values(), default=0) < 2:
            return action_result(previous['action_type'], previous.get('target_slots') or [], status, **(previous.get('metadata') or {}))
        return action_result("general_reply", [], status, type="support_choice")

    if "chit_chat" in intents and slots["pickup"]["status"] == "empty":
        return action_result("general_reply", ["pickup"], status, type="greeting")

    # Ask missing slot
    missing = next_missing_requested_slot(slots, state["turn_received_at"])
    if missing is None:
        raise ValueError("State không ready nhưng không xác định được slot cần xử lý")

    turn_updates = state.get("turn_extracted_slots", [])
    if missing == "pickup" and address_ready(slots["destination"], "destination"):
        if any(u.get("slot_name") == "destination" for u in turn_updates):
            # Customer reiterated destination while bot was waiting for pickup
            return action_result("ask_slot", ["pickup"], "collecting", type="explain_destination_ask_pickup")

    if missing == "destination" and address_ready(slots["pickup"], "pickup"):
        if any(u.get("slot_name") == "pickup" for u in turn_updates):
            # Customer reiterated pickup while bot was waiting for destination
            return action_result("ask_slot", ["destination"], "collecting", type="explain_pickup_ask_destination")

    return action_result("ask_slot", [missing], "collecting")
