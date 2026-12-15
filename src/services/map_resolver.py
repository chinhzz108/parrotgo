"""Resolve addresses without silently selecting an ambiguous place."""

import copy
from typing import Any

from src.core.state import AddressSlot, BookingSlots, empty_address_slot
from src.db.in_memory_cache import (
    geo_cache,
    strip_city_suffix,
)
from src.services.maps.normalization import _explicit_city
from src.services.maps.client import vietmap_client
from src.services import address_verification
from src.config import settings


def join_notes(*notes: str | None) -> str | None:
    cleaned: list[str] = []
    for note in notes:
        if isinstance(note, str) and note.strip() and note.strip() not in cleaned:
            cleaned.append(note.strip())
    return "; ".join(cleaned) if cleaned else None


def prepare_address_updates(
    state: Any, city: str | None
) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, Any] | None]:
    prepared: list[tuple[str, dict[str, Any]]] = []
    stopover_operation = None
    existing_stops = (state.get("booking_slots") or {}).get("stopovers", [])
    for update in state.get("turn_extracted_slots", []):
        name = update.get("slot_name", "")
        if name in {"pickup", "destination"}:
            prepared.append((name, update))
        elif name == "stopovers":
            value, meta = update.get("value"), update.get("metadata") or {}
            operation = meta.get("operation", "replace")
            if operation == "clear":
                stopover_operation = {"operation": "clear", "items": []}
            elif isinstance(value, list):
                items = copy.deepcopy(existing_stops) if operation == "append" else []
                offset = len(items)
                for index, raw in enumerate(value, start=offset):
                    if isinstance(raw, dict):
                        sub_update = {
                            "slot_name": f"stopovers:{index}",
                            "value": raw.get("value"),
                            "source_text": raw.get("source_text", ""),
                            "metadata": raw.get("metadata") or {},
                        }
                    else:
                        sub_update = {
                            "slot_name": f"stopovers:{index}",
                            "value": str(raw),
                            "source_text": str(raw),
                            "metadata": {},
                        }
                    address = empty_address_slot()
                    address["raw"] = sub_update["source_text"] or str(
                        sub_update["value"] or ""
                    )
                    items.append({"order": index + 1, "address": address})
                    prepared.append((f"stopovers:{index}", sub_update))
                stopover_operation = {"operation": "replace", "items": items}
        elif name.startswith("stopovers:"):
            prepared.append((name, update))
    return prepared, stopover_operation


def _local_candidate(place: dict[str, Any]) -> dict[str, Any]:
    from src.services.service_area import in_service_area, province_key, VIETNAM_PROVINCES
    coords = {"lat": place["lat"], "lng": place["lng"]} if place.get("lat") is not None and place.get("lng") is not None else None
    return {
        "place_id": place["place_id"], "name": place["canonical_name"],
        "formatted": place["formatted_address"], "city": place["city"],
        "coords": coords,
        "components": copy.deepcopy(place["components"]),
        "is_mega_poi": place["is_mega_poi"], "location_precision": "anchor",
        "source": place["source"],
        "verified": bool(place.get('verified')),
        "service_area_allowed": in_service_area(coords, place["city"]) if coords else None,
        "catalog_entry": coords is None and province_key(place["city"]) in VIETNAM_PROVINCES,
    }


def _apply_result(slot: AddressSlot, result: dict[str, Any]) -> dict[str, Any]:
    for field in slot:
        if field in result:
            slot[field] = copy.deepcopy(result[field])
    status = result.get("tool_status", "SUCCESS")
    slot["status"] = "extracted" if status == "SUCCESS" else "needs_clarification"
    if status == "SUCCESS":
        slot["clarification_kind"] = None
    return {"slot": slot, "tool_status": status}


def _resolve_address_update(update: dict[str, Any], target: str, session_city: str | None,
                           existing_slots: BookingSlots, crm_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    from src.services.driver_address import (
        compose_driver_address, requested_place_name, result_to_driver_address, simplify_search_address,
    )
    from src.services.service_area import explicit_province, in_service_area, VIETNAM_PROVINCES, province_key
    from src.services.vietmap_v4 import result as map_result
    from src.services.map_budget import BudgetExhausted
    from src.services.address_refinement import clean_address_detail, merge_address_detail

    role = "stopover" if target.startswith("stopovers:") else target
    meta = dict(update.get("metadata") or {})
    value = clean_address_detail(str(meta.get("raw_full") or update.get("value") or "").strip())
    if target.startswith("stopovers:"):
        index = int(target.split(":")[1])
        stops = existing_slots.get("stopovers", [])
        existing = stops[index]["address"] if index < len(stops) else empty_address_slot()
    else:
        existing = existing_slots.get(target) or empty_address_slot()
    slot = empty_address_slot()
    if meta.get("operation") == "clear":
        return {"slot": slot, "tool_status": "SUCCESS"}
    kind = existing.get("clarification_kind")
    selection = meta.get("candidate_selection")

    # The detail belongs to the driver, not another map request.
    if meta.get("operation") == "augment" and kind == "pickup_detail":
        slot = copy.deepcopy(existing)
        slot["note"] = join_notes(slot.get("note"), f"Vị trí khách cung cấp: {value}")
        slot["address_name"] = f"{existing.get('address_name') or ''}, {value}".strip(", ")
        slot["formatted"] = compose_driver_address(slot["address_name"], slot["components"])
        slot.update(needs_pickup_detail=False, requires_confirmation=True, clarification_kind=None, status="extracted", gate_resolved=True)
        return {"slot": slot, "tool_status": "SUCCESS"}

    augment = meta.get("operation") == "augment"
    # A new named place after an out-of-area result replaces the rejected
    # location; a province alone remains a broad, unbookable address.
    if augment and kind == 'out_of_area':
        augment = False
    raw = value
    if augment:
        if isinstance(selection, int) and not isinstance(selection, bool):
            raw = existing.get("raw") or value
        else:
            raw = merge_address_detail(existing.get("raw") or "", value, existing.get("components"))
    slot["raw"] = raw
    slot["note"] = join_notes(existing.get("note") if augment else None, meta.get("driver_note"))
    from src.services.driver_address import split_entrance
    search_raw, entrance = split_entrance(raw)
    if entrance:
        # LOC-01: kept as the customer's own instruction; verified only if the provider returns that entrance.
        slot["entrance_detail"], slot["entrance_verified"] = entrance, False
    explicit_city = explicit_province(raw) or _explicit_city(raw)
    verifying = settings.ADDRESS_VERIFICATION_ENABLED
    if verifying and explicit_city and not explicit_province(raw) and address_verification.city_is_street_word(raw):
        explicit_city = None   # "đường Nguyễn Huệ": Huế is part of the street name, not a stated city
    if explicit_city and province_key(explicit_city) not in VIETNAM_PROVINCES:
        return _apply_result(slot, map_result("NOT_FOUND", clarification_kind="out_of_area"))
    # A named place type with a stated city may be a mix-up ("sân bay Nội Bài, TP.HCM"): if nothing is found
    # in that city, the place alone is probed once below; a match elsewhere becomes a question, never a booking.
    probe_place = requested_place_name(raw, {"province_city": explicit_city}) if verifying and explicit_city else ""
    if not (probe_place and address_verification.category(probe_place)):
        probe_place = ""
    city_conflict = None
    query = search_raw
    other = (existing_slots or {}).get("destination" if target == "pickup" else "pickup") or {}
    context_city = ((other.get("components") or {}).get("province_city") if other.get("status") == "confirmed" else None)
    # LOC-01: the other confirmed address's province is a search hint only; the result is still verified.
    address_city = explicit_city or meta.get('address_city') or ((existing.get('components') or {}).get('province_city') if augment and existing.get('status') == 'confirmed' else None) or context_city
    if address_city and not explicit_province(query):
        query = query + ', ' + address_city
    tried: list[str] = []
    child_rejections: list[dict[str, Any]] = []

    if isinstance(selection, int) and not isinstance(selection, bool):
        return _apply_result(slot, map_result("AMBIGUOUS", clarification_kind="support_choice"))
    else:
        if meta.get("is_crm_alias"):
            profile = crm_profile or {}
            alias = meta.get("crm_alias_type", "")
            address = profile.get("home_address" if alias in {"home", "nhà"} else "work_address")
            if isinstance(address, dict):
                comp = address.get("components") or {}
                if in_service_area(address.get("coords"), comp.get("province_city")):
                    result = {**address, "name": address.get("address_name") or address.get("formatted", "").split(",")[0], "service_area_allowed": True, "tool_status": "SUCCESS"}
                    return _apply_result(slot, result_to_driver_address(result, raw, role))
                raw = address.get("formatted") or address.get("raw") or raw
                slot["raw"] = raw
                query = raw
        local = geo_cache.lookup_address(raw) or geo_cache.lookup_address(query)
        if not local:
            local = geo_cache.lookup_address(strip_city_suffix(query, explicit_city))
        local_candidates = [_local_candidate(place) for place in local]
        local_candidates = [c for c in local_candidates if c["service_area_allowed"] or c.get("catalog_entry")]
        if explicit_city:
            local_candidates = [c for c in local_candidates if province_key(c.get("city")) == province_key(explicit_city)]
        distinct_local = list({c["place_id"]: c for c in local_candidates}.values())
        if local_candidates and not explicit_city and len({province_key(c.get('city')) for c in local_candidates if c.get('city')}) > 1:
            # PR-08C (Q3): branches in different provinces: ask for the province first.
            return _apply_result(slot, map_result('AMBIGUOUS', clarification_kind='city'))
        if verifying and len(distinct_local) > 1:
            # Same province, several catalogue branches: ask which one, never take the first.
            result = map_result("AMBIGUOUS", candidates=distinct_local[:3], clarification_kind="distinguish")
        elif local_candidates:
            candidate = local_candidates[0]
            if candidate.get("catalog_entry") or not candidate.get('verified'):
                result = vietmap_client.resolve_address(candidate["formatted"], role=role)
            else:
                result = {**candidate, "tool_status": "SUCCESS"}
        else:
            # Specific words first (house number, alley, POI); the simplified query is a fallback only.
            # Every attempt shares the per-target request budget (PR-08C Q4).
            simplified = simplify_search_address(query)
            queries = address_verification.search_queries(query, simplified) if verifying else list(dict.fromkeys([query, simplified]))
            result = map_result("NOT_FOUND", clarification_kind="not_found")
            for attempt in queries:
                try:
                    found = vietmap_client.resolve_address(attempt, role=role, metadata={'original_input': raw})
                except BudgetExhausted:
                    if not tried:
                        return _apply_result(slot, map_result("API_ERROR", clarification_kind="request_budget_exhausted"))
                    break
                tried.append(attempt)
                query, result = attempt, found
                child_rejections += [r for r in result.get("rejected_candidates") or [] if "child_entity" in (r.get("reasons") or [])]
                if not ((result.get("tool_status") == "NOT_FOUND" and result.get("clarification_kind") != "out_of_area")
                        or result.get("clarification_kind") == "need_place"):
                    break
            if probe_place and result.get("tool_status") == "NOT_FOUND" and result.get("clarification_kind") != "out_of_area":
                try:
                    probe = vietmap_client.resolve_address(probe_place, role=role, metadata={'original_input': probe_place})
                except BudgetExhausted:
                    probe = {}
                probe_comp = probe.get("components") or {}
                if (probe.get("tool_status") == "SUCCESS" and in_service_area(probe.get("coords"), probe_comp.get("province_city"))
                        and province_key(probe_comp.get("province_city")) != province_key(explicit_city)):
                    from src.services.admin_normalizer import normalize_province_name
                    city_conflict = {"stated": explicit_city, "resolved": normalize_province_name(probe_comp.get("province_city"))}
                    tried.append(probe_place)
                    result = probe
            if verifying and result.get("tool_status") == "NOT_FOUND" and result.get("rejected_candidates") and not child_rejections:
                # Record why the provider's candidates were refused (audit trail; the slot stays not_found).
                result = {**result, "resolution_provenance": [{
                    "verification": "rejected", "reason": "no_compatible_candidate", "search_queries": tried,
                    "rejected": [{"name": r.get("name"), "reasons": r.get("reasons")} for r in result["rejected_candidates"][:3]]}]}
            if verifying and result.get("tool_status") == "NOT_FOUND" and child_rejections and result.get("clarification_kind") != "out_of_area":
                # Only something inside/attached to the requested place was found: unverified, not the place itself.
                child = child_rejections[0]
                return _apply_result(slot, {**map_result("AMBIGUOUS", clarification_kind="unverified_detail",
                                                         candidates=[{"name": child.get("name")}]),
                                            "resolution_provenance": [{"verification": "unverified", "reason": "entity",
                                                                       "requested_entity": requested_place_name(raw, {}).split(",")[0].strip(),
                                                                       "returned_entity": child.get("name"), "search_queries": tried}]})

    # Legacy/mock providers may still return candidate lists. Resolve the first
    # result through the same reference/coverage checks before reading it back.
    asks_location = result.get('clarification_kind') in {'city', 'need_place', 'need_ward'}
    if result.get("tool_status") == "AMBIGUOUS" and result.get("candidates") and verifying and not asks_location:
        # Never turn AMBIGUOUS into SUCCESS by taking the first entry; select only on evidence.
        verdict = address_verification.decide(raw, result["candidates"])
        if verdict.kind == "select":
            result = {**result, "candidates": [verdict.selected]}
        elif verdict.kind == "distinguish":
            result = {**result, "candidates": verdict.candidates, "clarification_kind": "distinguish"}
        else:
            # No candidate is compatible with what the customer said (e.g. alley numbers read as house numbers).
            result = map_result("NOT_FOUND", clarification_kind="not_found", rejected_candidates=verdict.rejected)
    if not asks_location and (result.get("tool_status") == "AMBIGUOUS" and len(result.get("candidates") or []) == 1 and
            result.get("clarification_kind") != "unverified_detail" or (
            result.get("tool_status") == "AMBIGUOUS" and result.get("candidates") and not verifying)):
        first = result["candidates"][0]
        if first.get("ref_id"):
            result = vietmap_client.resolve_address(query, role=role, metadata={"selected_candidate": first})
        elif first.get("catalog_entry"):
            result = vietmap_client.resolve_address(first["formatted"], role=role)
        else:
            # CONV-01: a candidate without its own precision inherits the provider result's (same search).
            result = {**first, "location_precision": first.get("location_precision") or result.get("location_precision"),
                      "tool_status": "SUCCESS"}

    located_outside = result.get("clarification_kind") == "out_of_area" and result.get("location_resolved")
    if result.get("tool_status") == "SUCCESS" or (located_outside and settings.ADDRESS_VERIFICATION_ENABLED):
        comp = result.get("components") or {}
        if not comp.get('province_city'):
            return _apply_result(slot, map_result('AMBIGUOUS', clarification_kind='city', components=comp))
        outside = not in_service_area(result.get("coords"), comp.get("province_city"))
        check = None
        if settings.ADDRESS_VERIFICATION_ENABLED:
            # Judge the provider's own fields against the customer's words BEFORE any readback is composed.
            check = address_verification.verify_result(raw, result)
            check.update(search_queries=tried, fallback_query=tried[-1] if len(tried) > 1 else None)
            if city_conflict:
                check["city_conflict"] = city_conflict
            if check["verification"] == "rejected":
                return _apply_result(slot, {**map_result("NOT_FOUND", clarification_kind="not_found"),
                                            "resolution_provenance": [check]})
            if check["verification"] == "unverified":
                # Street/area level at best: keep it as a hint for the question, never as the address.
                hint = {"name": result.get("name") or str(result.get("formatted") or "").split(",")[0] or None}
                return _apply_result(slot, {**map_result("AMBIGUOUS", clarification_kind="unverified_detail", candidates=[hint]),
                                            "entrance_detail": slot.get("entrance_detail"),
                                            "entrance_verified": False,
                                            "resolution_provenance": [check]})
        if outside:
            # PR-08D: only a place verified (or not checkable) as what the customer said is reported out of area.
            return _apply_result(slot, {**map_result("NOT_FOUND", clarification_kind="out_of_area",
                                                     location_resolved=True, service_area_allowed=False),
                                        "resolution_provenance": [check] if check else []})
        result["service_area_allowed"] = True
        result = result_to_driver_address(result, raw, role)
        if settings.ADDRESS_VERIFICATION_ENABLED:
            parsed = address_verification.parse_address(raw)
            if parsed["gate"] and not result.get("gate_id"):
                # The provider located the place, not this entrance: tell the driver, do not claim it.
                result["note"] = join_notes(slot.get("note"), result.get("note"), f"Lối vào khách nói: {parsed['gate']} (chưa xác minh)")
                result["gate_resolved"] = False
            result["resolution_provenance"] = list(result.get("resolution_provenance") or []) + [check]
            if city_conflict:
                # The customer named a city the place is not in: read the real place back as a question.
                result.update(tool_status="AMBIGUOUS", clarification_kind="confirm_place", requires_confirmation=True)
    return _apply_result(slot, result)


def resolve_address_update(update, target, session_city, existing_slots, crm_profile=None):
    """Keep legacy resolution intact; the optional bridge proposes candidates."""
    meta = update.get('metadata') or {}
    mode = meta.get('_bridge_mode', 'off')
    revision = meta.get('_bridge_revision', 0)
    existing = (existing_slots.get(target) or {}) if not target.startswith('stopovers:') else (
        existing_slots['stopovers'][int(target.split(':')[1])]['address']
        if int(target.split(':')[1]) < len(existing_slots.get('stopovers', [])) else {})
    selection = meta.get('bridge_selection')
    if selection is not None:
        choices = existing.get('candidates') or []
        if (mode == 'on' and isinstance(selection, int) and not isinstance(selection, bool)
                and 0 <= selection < min(2, len(choices))):
            candidate = choices[selection]
            from src.services.reply_polarity import polarity
            import re
            source = str(update.get('source_text') or '')
            ordinal = re.fullmatch(r'(?:chọn\s+)?(?:số\s+|cái\s+|phương án\s+)?(1|2|một|hai)(?:\s+ạ)?[.!]*', source.strip(), re.I)
            expected = (0 if ordinal[1] in {'1', 'một'} else 1) if ordinal else 0 if len(choices) == 1 and polarity(source) == 'confirm' else None
            if candidate.get('target') == target and candidate.get('revision') == revision and selection == expected:
                chosen = copy.deepcopy(candidate['slot'])
                from src.services.driver_address import has_place_reference
                if not has_place_reference(chosen):
                    return {'slot': copy.deepcopy(existing), 'tool_status': 'AMBIGUOUS'}
                chosen.update(raw=existing.get('raw'), requires_confirmation=True, status='extracted', candidates=[])
                chosen['resolution_provenance'] = list(chosen.get('resolution_provenance') or []) + [{
                    'source': candidate.get('source'), 'catalog_version': candidate.get('catalog_version'),
                    'source_row': candidate.get('source_row'), 'candidate_id': candidate.get('id'),
                    'target': target, 'revision': revision}]
                return {'slot': chosen, 'tool_status': 'SUCCESS'}
        return {'slot': copy.deepcopy(existing) or empty_address_slot(), 'tool_status': 'AMBIGUOUS'}
    from src.services.map_budget import BudgetExhausted
    try:
        base = _resolve_address_update(update, target, session_city, existing_slots, crm_profile)
    except BudgetExhausted:
        # PR-08C (Q4): the per-target ceiling is a controlled outcome; the customer's words are kept.
        slot = empty_address_slot()
        slot.update(raw=str(meta.get('raw_full') or update.get('value') or ''), status='needs_clarification',
                    clarification_kind='request_budget_exhausted')
        return {'slot': slot, 'tool_status': 'API_ERROR'}
    if mode not in {'shadow', 'on'}:
        return base
    query = base['slot'].get('raw') or str(update.get('value') or '')
    from src.services.addressbridge_runtime import bridge_result, local_analysis
    if mode == 'shadow':
        try:
            proposals, analysis = local_analysis(query)
            import logging
            logging.getLogger(__name__).info('AddressBridge shadow candidates=%s status=%s',
                len(proposals), analysis.get('status') if analysis else 'not_applicable')
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return base

    class Lookup:
        def __call__(self, text, selected=None):
            if selected:
                from src.services.driver_address import result_to_driver_address
                result = vietmap_client.resolve_address(text, role=target, metadata={'selected_candidate': selected})
                if result['tool_status'] == 'SUCCESS':
                    result = result_to_driver_address(result, query, 'stopover' if target.startswith('stopovers:') else target)
                return _apply_result(empty_address_slot(), result)
            return _resolve_address_update({'value': text, 'metadata': {'operation': 'replace'}}, target, None, existing_slots, crm_profile)

        def street_candidates(self, street, district):
            if vietmap_client.mode != 'live':
                return []
            from src.services.vietmap_v4 import _get_json, candidate
            from src.addressbridge.street_normalization import extract_provider_street
            from src.addressbridge.street_search import _district
            from src.services.service_area import province_key
            body = _get_json(vietmap_client, 'https://maps.vietmap.vn/api/autocomplete/v4',
                {'apikey': vietmap_client.api_key, 'text': ', '.join(x for x in [street, district, 'Hà Nội'] if x), 'display_type': 5})
            rows = body if isinstance(body, list) else body.get('data', [])
            found = []
            for row in rows:
                if not isinstance(row, dict) or not row.get('ref_id') or not extract_provider_street(row):
                    continue
                item = candidate(row)
                if province_key(item.get('city')) != province_key('Hà Nội'):
                    continue
                item.update(name=extract_provider_street(row), district=_district(row))
                found.append(item)
            return found[:3]

    return bridge_result(query, base, Lookup(), target=target, revision=revision,
                         version=meta.get('_bridge_version'))
