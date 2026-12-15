"""Semantic progress proposals; the reducer owns persisted counters."""
from src.core.validators import address_targets, get_target, address_ready, target_role


def signature(slot):
    return (slot.get('status'), slot.get('clarification_kind'), slot.get('requires_confirmation'),
            slot.get('place_id'), slot.get('service_area_allowed'),
            tuple((c.get('id'), c.get('name'), c.get('formatted')) for c in slot.get('candidates') or []))


def advance(state, before, after):
    counts = dict(state.get('address_progress') or {})
    intents = set(state.get('intents') or [])
    if state.get('nlu_error') or state.get('tool_status') == 'API_ERROR' or intents.intersection({'ask_question', 'repeat_request'}):
        return counts
    action = state.get('last_bot_action') or {}
    attempted = set(action.get('target_slots') or []) if intents.intersection({'unclear', 'provide_info', 'change_info', 'confirm', 'deny'}) else set()
    attempted.update(u['slot_name'] for u in state.get('turn_extracted_slots') or [])
    for target in address_targets(after):
        current = get_target(after, target)
        old = get_target(before, target)
        if address_ready(current, target_role(target)) or signature(current) != signature(old):
            counts.pop(target, None)
        elif target in attempted and current.get('status') == 'needs_clarification':
            counts[target] = counts.get(target, 0) + 1
    return counts
