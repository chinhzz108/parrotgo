"""Node 3: map_service_node. Resolves pickup, destination, stopovers, and city updates."""

from typing import Any, Dict
from src.core.state import ParrotGoGraphState
from src.core.validators import STATUS_SEVERITY
from src.services.map_resolver import prepare_address_updates, resolve_address_update


def map_service_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    """Resolve all address and location slots in the current turn."""
    city = None  # Each address has its own province; no session-wide city filter.
    prepared, stopover_operation = prepare_address_updates(state, city)
    prepared = [(target, {**update, 'metadata': {**(update.get('metadata') or {}),
        '_bridge_mode': state.get('addressbridge_mode', 'off'),
        '_bridge_version': state.get('addressbridge_version'),
        '_bridge_revision': state.get('booking_revision', 0)}}) for target, update in prepared]

    results: Dict[str, Any] = {}
    overall = "SUCCESS"

    from src.config import settings
    from src.services.map_execution import ordered_map
    from src.services.stt_aliases import variants, combine
    jobs, groups = [], []
    from src.services.map_budget import RequestBudget, use_budget
    budgets = {target: RequestBudget() for target, _ in prepared}
    for target, update in prepared:
        query = str((update.get('metadata') or {}).get('raw_full') or update.get('value') or '')
        if (update.get('metadata') or {}).get('operation') == 'augment':
            from src.core.validators import get_target
            from src.services.address_refinement import merge_address_detail
            existing = get_target(state['booking_slots'], target)
            query = merge_address_detail(existing.get('raw') or '', query, existing.get('components'))
        aliases = variants(query) if settings.STT_ALIAS_ENABLED and state.get('input_source') == 'voice' and state.get('addressbridge_mode', 'off') != 'on' else []
        queries = [query] + aliases if len(aliases) <= 2 else [query]
        start = len(jobs)
        for i, q in enumerate(queries):
            job_update = update if i == 0 else {**update, 'value': q, 'metadata': {**(update.get('metadata') or {}), 'operation':'replace', 'raw_full': q}}
            jobs.append((target, job_update))
        groups.append((target, query, queries, start, len(aliases) > 2))

    def run(job):
        target, update = job
        try:
            with use_budget(budgets[target]):
                return resolve_address_update(update=update, target=target, session_city=city,
                                              existing_slots=state['booking_slots'], crm_profile=state.get('crm_profile'))
        except Exception:
            from src.core.state import empty_address_slot
            slot = empty_address_slot()
            slot.update(raw=str(update.get('value') or ''), status='needs_clarification')
            return {'slot': slot, 'tool_status': 'API_ERROR'}

    resolved = ordered_map(run, jobs)

    for target, query, queries, start, too_many in groups:
        result = combine(query, list(zip(queries, resolved[start:start + len(queries)]))) if len(queries) > 1 else resolved[start]
        if too_many:
            from src.core.state import empty_address_slot
            slot = empty_address_slot()
            slot.update(raw=query, status='needs_clarification', clarification_kind='alias_ambiguous')
            result = {'slot': slot, 'tool_status': 'AMBIGUOUS'}
        if stopover_operation and target.startswith("stopovers:"):
            index = int(target.split(":")[1])
            if index < len(stopover_operation["items"]):
                stopover_operation["items"][index]["address"] = result["slot"]
        else:
            results[target] = result["slot"]

        tool_stat = result["tool_status"]
        if STATUS_SEVERITY.get(tool_stat, 1) > STATUS_SEVERITY.get(overall, 1):
            overall = tool_stat

    return {
        "map_service_result": {
            "addresses": results,
            "stopover_operation": stopover_operation,
        },
        "tool_status": overall,
        "session_city": city,
    }
