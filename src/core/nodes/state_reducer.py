"""Node 4: state_reducer_node. Single authority for mutating booking_slots, revision, and readiness."""

import copy
from src.services.address_dialogue import TIMEOUT_MESSAGE
from typing import Any, Dict

from src.core.state import (
    BookingSlots,
    ParrotGoGraphState,
    empty_address_slot,
    empty_value_slot,
)
from src.core.time_utils import normalize_pickup_time, valid_time
from src.services.driver_address import has_full_address
from src.core.validators import (
    CORE_SLOTS,
    VEHICLES,
    address_ready,
    address_targets,
    check_is_ready_to_book,
    get_target,
    target_role,
)


def revalidate_restored_time(state, received_at):
    """Reducer-owned correction of an appointment that expired while offline."""
    if state.get('is_terminal'):
        return {}
    slot = state['booking_slots']['pickup_time']
    if slot.get('value') and not valid_time(slot, received_at):
        slots = copy.deepcopy(state['booking_slots'])
        slots['pickup_time']['status'] = 'needs_clarification'
        return {'booking_slots': slots, 'ready_to_book': False, 'booking_status':'collecting',
                'booking_revision': state.get('booking_revision', 0) + 1,
                'last_bot_action': {'action_type':'ask_slot', 'target_slots':['pickup_time'], 'metadata':{}},
                'final_response_text':'Giờ đón trước đã qua. Mình muốn xe đón lúc nào ạ?',
                'presented_question': None, 'pending_suggestion': None, 'response_plan': []}
    return {}


def merge_map_results(slots: BookingSlots, map_res: Dict[str, Any]) -> None:
    """Apply map service address resolutions and stopover operations."""
    if not map_res:
        return

    addresses = map_res.get("addresses") or {}
    for target, addr_slot in addresses.items():
        if target in {"pickup", "destination"}:
            slots[target] = copy.deepcopy(addr_slot)
        elif target.startswith("stopovers:"):
            idx = int(target.split(":")[1])
            if idx < len(slots.get("stopovers", [])):
                slots["stopovers"][idx]["address"] = copy.deepcopy(addr_slot)

    stopover_op = map_res.get("stopover_operation")
    if stopover_op:
        op = stopover_op.get("operation")
        if op == "clear":
            slots["stopovers"] = []
        elif op == "replace":
            slots["stopovers"] = copy.deepcopy(stopover_op.get("items", []))


def clear_booking_target(slots: BookingSlots, target: str) -> None:
    """Completely clear slot to empty schema."""
    if target in {"pickup", "destination"}:
        slots[target] = empty_address_slot()
    elif target == "stopovers":
        slots["stopovers"] = []
    elif target.startswith("stopovers:"):
        idx = int(target.split(":")[1])
        if idx < len(slots.get("stopovers", [])):
            slots["stopovers"].pop(idx)
            # Reorder
            for i, s in enumerate(slots["stopovers"]):
                s["order"] = i + 1
    elif target in {"vehicle_type", "passengers"}:
        slots[target] = empty_value_slot()
    elif target == "general_note":
        slots["general_note"] = None


def state_reducer_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    """Execute state reduction logic: merge updates, handle deny/confirm, compute ready_to_book."""
    slots = copy.deepcopy(state["booking_slots"])
    before = copy.deepcopy(slots)
    if slots['vehicle_type'].get('value') not in VEHICLES and slots['vehicle_type'].get('value') is not None:
        slots['vehicle_type']['status'] = 'needs_clarification'
    updates = state.get("turn_extracted_slots", [])
    intents = set(state.get("intents", []))
    last = state.get("last_bot_action") or {}
    if state.get('response_plan') and 'presented_question' in state:
        presented = state.get('presented_question')
        if presented and presented.get('booking_revision') == state.get('booking_revision', 0):
            last = presented['action']
        elif intents.intersection({'confirm', 'deny'}):
            intents -= {'confirm', 'deny'}
        state = {**state, 'last_bot_action':last, 'intents':list(intents)}
    resolution = state.get("turn_suggestion_resolution")
    suggestion = state.get("pending_suggestion")
    if state.get("suggestion_resume_action"):
        last = state["suggestion_resume_action"]
        state = {**state, "last_bot_action": last}
    last_type = last.get("action_type")
    targets = last.get("target_slots") or []
    addressed = state.get('turn_addressed_slots') or []
    bound = state.get('turn_address_confirmation') or {}
    presented = state.get('presented_question') or {}
    bound_confirmation = ('confirm' in intents and bound.get('target') in targets
                          and bound.get('booking_revision') == state.get('booking_revision', 0)
                          and bound.get('response_id') == presented.get('response_id'))
    model_engine = (state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2'
    if model_engine and 'confirm' in intents and presented:
        bound_confirmation = any(
            ref.get('kind') == 'question' and ref.get('response_id') == presented.get('response_id')
            and ref.get('revision') == presented.get('booking_revision') == state.get('booking_revision', 0)
            and (not ref.get('target') or ref['target'] in targets)
            for ref in state.get('turn_references') or [])
    if addressed and intents.intersection({'confirm','deny'}) and last_type in {'confirm_slots','clarify_address'} and not set(targets).intersection(addressed) and not bound_confirmation:
        intents -= {'confirm','deny'}
        state = {**state, 'intents':list(intents)}
    last_meta = last.get("metadata") or {}
    if ((state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2' and 'deny' in intents
            and not any(ref.get('kind') == 'question' for ref in state.get('turn_references') or [])):
        # A semantic denial can concern a vehicle, a hypothetical cancellation,
        # or another topic. Only a bound decision may reject the current slot.
        intents.discard('deny')
        state = {**state, 'intents': list(intents)}
    retry = dict(state.get("slot_retry_counts") or {})
    pending = state.get("pending_modify_target", False)
    reason = state.get("handoff_reason")
    status = state.get("booking_status", "collecting")
    if status == 'booking_pending' and slots['vehicle_type'].get('value') not in VEHICLES:
        status = 'collecting'
    city = None
    edits = bool(updates)
    from src.services.outing import reduce_outing
    outing = reduce_outing(state)

    map_res = state.get("map_service_result") or {}
    merge_map_results(slots, map_res)

    # Selecting the single AddressBridge proposal is itself the customer's
    # full-address confirmation.  The resolver supplies the proposed slot;
    # the reducer remains the sole owner of booking status/readiness.
    for item in updates:
        meta = item.get("metadata") or {}
        target = item.get("slot_name")
        choices = (get_target(before, target).get('candidates') or []) if target in address_targets(before) else []
        valid_choice = (last_type in {'confirm_slots', 'clarify_address'} and target in targets
                        and not intents.intersection({'deny', 'cancel'})
                        and last_meta.get('type') == 'bridge_candidates' and len(choices) == 1
                        and choices[0].get('revision') == state.get('booking_revision', 0)
                        and ('presented_question' not in state or not state.get('response_plan')
                             or (presented and presented.get('booking_revision') == state.get('booking_revision', 0))))
        model_selection = (model_engine and bound_confirmation and meta.get('bridge_selection') == 0
                           and any(ref.get('kind') == 'candidate' and ref.get('target') == target
                                   and ref.get('index') == 0 and ref.get('response_id') == presented.get('response_id')
                                   and ref.get('revision') == state.get('booking_revision', 0)
                                   for ref in state.get('turn_references') or []))
        if ((meta.get("customer_confirmed_candidate") or model_selection) and valid_choice and target in address_targets(slots)):
            slot = get_target(slots, target)
            if has_full_address(slot) and slot.get("service_area_allowed") and not slot.get('candidates'):
                slot["requires_confirmation"] = False
                slot["candidates"] = []
                if slot.get("needs_pickup_detail"):
                    slot.update(status="needs_clarification", clarification_kind="pickup_detail")
                else:
                    slot.update(status="confirmed", clarification_kind=None)

    for item in updates:
        name, val = item["slot_name"], item["value"]
        meta = item.get("metadata") or {}
        if meta.get("operation") == "clear":
            if name == "session_city":
                city = None
            elif name == "pickup_time":
                slots[name] = normalize_pickup_time(
                    None, item.get("source_text"), state["turn_received_at"], state["timezone"]
                )
            else:
                clear_booking_target(slots, name)
        elif name == "pickup_time":
            slots[name] = normalize_pickup_time(
                val, item.get("source_text"), state["turn_received_at"], state["timezone"]
            )
        elif name in {"vehicle_type", "passengers"}:
            valid = (isinstance(val, str) and val in VEHICLES) if name == "vehicle_type" else (
                isinstance(val, int) and not isinstance(val, bool) and val > 0
            )
            slots[name] = {
                "value": val,
                "status": "extracted" if valid else "needs_clarification",
            }
        elif name == "general_note":
            slots[name] = val
        elif name == "session_city":
            city = None

    if edits:
        pending = False
        if status not in {"cancel_pending", "canceled", "operator_required"}:
            status = "collecting"
        slots["distance_km"] = None
        slots["duration_minutes"] = None

    time_slot = slots["pickup_time"]
    if (
        time_slot["status"] == "empty"
        and time_slot["value"] is None
        and time_slot["raw"] is None
        and (slots["pickup"]["raw"] or slots["destination"]["raw"])
        and not state.get('nlu_error')
    ):
        slots["pickup_time"] = {
            "value": "now",
            "raw": None,
            "anchored_at": None,
            "status": "extracted",
        }
    elif time_slot["value"] is not None and not valid_time(time_slot, state["turn_received_at"]):
        time_slot["status"] = "needs_clarification"

    # Reset retry for voluntary replacements
    addressed = set(state.get("turn_addressed_slots", []))
    for item in updates:
        name = item["slot_name"]
        if (
            name in address_targets(slots)
            and name not in addressed
            and (item.get("metadata") or {}).get("operation", "replace") == "replace"
        ):
            retry[name] = 0

    if "change_info" in intents and not edits:
        pending = True

    # Address replies never silently accept a POI, broad destination or default gate.
    replaced = {u["slot_name"] for u in updates}
    if "stopovers" in replaced:
        replaced.update(t for t in targets if t.startswith("stopovers:"))
    from src.services.address_dialogue import reduce_confirmation
    reduce_confirmation(slots, state, replaced)
    import re
    address_edits = set(state.get('pending_address_edits') or [])
    text = state.get('user_current_input') or ''
    if (state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2':
        explicit_edits = state.get('turn_pending_edits') or []
        address_edits.update(explicit_edits)
    else:
        explicit_edits = re.findall(r'(?:đổi|sửa|thay)\s+(điểm đón|điểm đến)', text, re.I)
        address_edits.update('pickup' if name.lower() == 'điểm đón' else 'destination' for name in explicit_edits)
    # A change that already carries its new value (e.g. a vehicle) does not reopen the confirmed addresses.
    if ((state.get('turn_nlu_engine') or state.get('nlu_engine')) != 'model_v2' and 'change_info' in intents
            and not explicit_edits and not replaced):
        address_edits.update(t for t in targets if t in address_targets(slots))
    for target in list(address_edits):
        confirmed_edit = ('confirm' in intents and last_type in {'confirm_slots', 'clarify_address'}
                          and target in targets and get_target(before, target).get('requires_confirmation'))
        if address_ready(get_target(slots, target), target_role(target)) and (target in replaced or confirmed_edit):
            address_edits.discard(target)
    if state.get('pending_address_edits') and not address_edits:
        pending = False
    pending = pending or bool(address_edits)
    if any(name in replaced for name in address_targets(slots)):
        slots['distance_km'] = None
        slots['duration_minutes'] = None
    if "deny" in intents and "cancel" not in intents:
        if last_type == "confirm_cancel":
            status = "collecting"
        elif last_type == "confirm_booking":
            status = "collecting"
            pending = not edits

    response = state.get("clarification_response")
    failure_counts = dict(state.get('dialogue_failures') or {})
    failure_action = state.get('support_resume_action') or last
    failure_type = (failure_action.get('metadata') or {}).get('type', '')
    if failure_action.get('action_type') == 'ask_slot' and failure_type == 'nearby_landmark':
        failure_type = ''  # PROD-03: the landmark hint re-asks the same slot; failures keep counting toward support
    failure_key = ':'.join([failure_action.get('action_type', ''), *(failure_action.get('target_slots') or []),
                           str(failure_type), str(state.get('booking_revision', 0))])
    failed = response == 'unknown' or 'unclear' in intents or bool(state.get('nlu_error')) or state.get('tool_status') == 'API_ERROR'
    if failed:
        failure_counts[failure_key] = failure_counts.get(failure_key, 0) + 1
    elif edits or 'confirm' in intents or response == 'continue':
        failure_counts = {}
    support = state.get("awaiting_support_choice", False)
    resume = state.get("support_resume_action")
    for target in address_targets(slots):
        slot = get_target(slots, target)
        if slot.get("clarification_kind") == "support_choice":
            resume_kind = "ab" if slot.get("candidates") else "need_place"
            slot["clarification_kind"] = resume_kind
            support = True
            resume = {"action_type": "clarify_address", "target_slots": [target], "metadata": {"type": resume_kind}}
    if response == "unknown":
        support = failure_counts.get(failure_key, 0) >= 2
        if last_meta.get("type") != "support_choice":
            resume = copy.deepcopy(last)
    elif response == "continue":
        support = False
    elif edits:
        support = False
    elif "unclear" in intents and resolution != "clarify" and not state.get("nlu_error") and last_type in {"ask_slot", "clarify_address", "confirm_slots", "confirm_booking"}:
        support = failure_counts.get(failure_key, 0) >= 2
        if last_meta.get("type") != "support_choice":
            resume = copy.deepcopy(last)

    if failed and failure_counts.get(failure_key, 0) >= 2 and not state.get('nlu_error'):
        support = True
        if last_meta.get('type') != 'support_choice':
            resume = copy.deepcopy(last)

    from src.services.address_progress import advance
    progress = advance(state, before, slots)
    if max(progress.values(), default=0) >= 3:
        support = True
        if last_meta.get('type') != 'support_choice':
            resume = copy.deepcopy(last)

    for target in address_targets(slots):
        if address_ready(get_target(slots, target), target_role(target)):
            retry[target] = 0

    # PR-06: an address that still cannot be verified after N resolution rounds is offered the
    # existing support choice (type / operator) instead of looping on the same question.
    from src.config import settings
    if settings.ADDRESS_VERIFICATION_ENABLED:
        for target in (map_res.get("addresses") or {}):
            slot = get_target(slots, target)
            if slot.get("status") == "needs_clarification" and slot.get("clarification_kind") not in {
                    "confirm_place", "confirm_area", "confirm_composed", "pickup_detail", "mega_poi_gate"}:
                retry[target] = retry.get(target, 0) + 1
                if retry[target] >= settings.ADDRESS_MAX_CLARIFY_ROUNDS and not support:
                    support = True
                    resume = {"action_type": "clarify_address", "target_slots": [target],
                              "metadata": {"type": slot.get("clarification_kind") or "narrow"}}

    # Confirm handling
    if "confirm" in intents and "deny" not in intents and "cancel" not in intents and resolution != "clarify":
        if last_type == "confirm_cancel":
            status = "canceled"
        elif last_type == "confirm_slots":
            pass  # reduce_confirmation handled full-address confirmation above.
        elif last_type == "confirm_booking":
            revision_matches = (
                last_meta.get("booking_revision") == state.get("booking_revision", 0)
            )
            allowed = (
                not edits
                and "change_info" not in intents
                and revision_matches
                and not pending
                and not reason
                and not state.get('unsupported_vehicle')
                and not state.get('outing_event')
                and not state.get('pending_address_phrase')
                and not state.get('pending_location_query')
                and not state.get('address_dispute')
                and "request_operator" not in intents
                and state.get("fallback_count", 0) < 2
                and state.get("tool_status") != "API_ERROR"
                and check_is_ready_to_book(slots, state["turn_received_at"])
            )
            if allowed:
                for name in CORE_SLOTS:
                    slots[name]["status"] = "confirmed"
                for stop in slots.get("stopovers", []):
                    stop["address"]["status"] = "confirmed"
                if slots["passengers"]["status"] != "empty":
                    slots["passengers"]["status"] = "confirmed"
                status = "booking_pending"
            elif status != "cancel_pending":
                status = "collecting"

    # Compute ready_to_book after all mutations
    booking_address_update = any(
        item.get('slot_name') in address_targets(slots) for item in updates
    )
    pending_location_query = (None if booking_address_update or intents.intersection({'provide_info', 'change_info'})
                              else state.get('pending_location_query'))
    ready = (
        check_is_ready_to_book(slots, state["turn_received_at"])
        and not pending
        and not reason
        and not support
        and not state.get('unsupported_vehicle')
        and not state.get('outing_event')
        and not (state.get('pending_address_phrase') and not any((u.get('metadata') or {}).get('role_answer') for u in updates))
        and not state.get('address_dispute')
        and not pending_location_query
        and resolution != "clarify"
        and state.get("tool_status") != "API_ERROR"
    )
    if status in {"collecting", "ready_to_book", "confirming"}:
        status = "ready_to_book" if ready else "collecting"

    from src.services.booking_suggestions import suggestion_valid
    changed_topic = resolution is None and not state.get("nlu_error") and not intents.intersection({"ask_question", "repeat_request"})
    if suggestion and (resolution in {"accept", "reject", "primary"} or changed_topic or not suggestion_valid(suggestion, slots)):
        suggestion = None
    revision = state.get('booking_revision', 0) + int(slots != before or city != state.get('session_city'))
    for target in address_targets(slots):
        for candidate in get_target(slots, target).get('candidates') or []:
            if candidate.get('source') in {'speech_catalog', 'street_ranking'}:
                candidate['revision'] = revision
    return {
        'address_progress': progress,
        'pending_address_edits': sorted(address_edits),
        'dialogue_failures': failure_counts,
        'end_after_support_silence': bool((state.get('input_event') == 'timeout' if (state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2' else state.get('user_current_input') == TIMEOUT_MESSAGE) and last_meta.get('type') == 'support_choice'),
        'outing_state': outing,
        'pending_address_phrase': state.get('address_role_needed') or (None if edits else state.get('pending_address_phrase')),
        "pending_suggestion": suggestion,
        "suggestion_resume_action": last if resolution == "clarify" else None,
        "map_retry_count": (state.get("map_retry_count", 0) + 1) if state.get("tool_status") == "API_ERROR" else (0 if state.get("tool_status") is not None else state.get("map_retry_count", 0)),
        "booking_slots": slots,
        "awaiting_support_choice": support,
        "support_resume_action": resume,
        "slot_retry_counts": retry,
        "pending_modify_target": pending,
        "pending_location_query": pending_location_query,
        "handoff_reason": reason,
        "booking_revision": revision,
        "session_city": city,
        "ready_to_book": ready,
        "booking_status": status,
    }
