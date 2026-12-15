"""Map result presentation, ranking and deduplication."""

import re
from typing import Any

from src.services.maps.normalization import (
    GENERIC_BRANDS,
    _is_multi_branch_entity,
    _normalize_alley_notation,
    _poi_core,
    _strip_admin_prefix,
    _strip_house_prefix,
    _text_key,
)


def _result(tool_status: str, **fields: Any) -> dict[str, Any]:
    return {
        "formatted": None,
        "coords": None,
        "components": {},
        "location_precision": "unknown",
        "tool_status": tool_status,
        "candidates": [],
        **fields,
    }


def ambiguous_result(
    candidates: list[dict[str, Any]], city: str | None = None, kind: str | None = None
) -> dict[str, Any]:
    """Retain all candidates, classifying as city, ab, or narrow."""
    if not kind:
        kind = "city" if not city else "ab" if len(candidates) == 2 else "narrow"
    elif kind == "ab" and len(candidates) != 2:
        kind = "city" if not city else "narrow"
    return _result(
        "AMBIGUOUS",
        candidates=list(candidates),
        components={"province_city": city} if city else {},
        clarification_kind=kind,
    )


def _components(place: dict[str, Any]) -> dict[str, Any]:
    district_name = place.get("district")
    components = {
        "detail": place.get("hs_num"),
        "street": place.get("street"),
        "ward": place.get("ward"),
        "district": None,
        "province_city": place.get("city"),
    }
    for boundary in place.get("boundaries") or []:
        if not isinstance(boundary, dict):
            continue
        key = {0: "province_city", 2: "ward"}.get(boundary.get("type"))
        if key and not components.get(key):
            components[key] = boundary.get("full_name") or boundary.get("name")
        if boundary.get("type") == 1 and not district_name:
            district_name = boundary.get("full_name") or boundary.get("name")
    if district_name:
        components["_legacy_district"] = district_name
    return components


def _candidate(place: dict[str, Any]) -> dict[str, Any]:
    from src.services.admin_normalizer import normalize_to_post_merger

    components = _components(place)
    raw_fmt = place.get("display") or place.get("name") or place.get("address")
    formatted, components = normalize_to_post_merger(raw_fmt, components)
    return {
        "ref_id": place.get("ref_id"),
        "name": place.get("name"),
        "formatted": formatted,
        "city": components.get("province_city"),
        "components": components,
    }


def _match_score(query: str, candidate: dict[str, Any]) -> int:
    """Prefer the named destination itself over a shop whose name contains it."""
    name = _text_key(candidate.get("name") or "")
    query = _text_key(query)
    formatted = _text_key(candidate.get("formatted") or "")
    if name == query or formatted == query:
        return 100
    if formatted.startswith(query + " ") or name.startswith(query + " "):
        if _is_multi_branch_entity(query):
            return 75
        return 90

    # Core POI matching (strips school/hospital/hotel prefixes and trailing street names)
    core_name = _poi_core(name)
    core_query = _poi_core(query)
    if core_name and core_query and core_name == core_query:
        # If single character core (e.g. 'e' from BV E), ensure same POI category or initial prefix
        if len(core_query) <= 1:
            if name[:4] == query[:4] or ("benh vien" in name and "benh vien" in query):
                return 100
        else:
            return 100

    q_no_so = _strip_house_prefix(query)
    name_no_so = _strip_house_prefix(name)
    house = re.match(r"^(\d+[a-z]?(?:/\d+[a-z]?)*)\b", q_no_so)
    candidate_house = re.match(r"^(\d+[a-z]?(?:/\d+[a-z]?)*)\b", name_no_so)
    if house and (not candidate_house or house.group(1) != candidate_house.group(1)):
        return 0
    if name == query or name_no_so == q_no_so:
        return 100
    norm_no_road_query = re.sub(
        r"\b(?:duong|pho)\s+", "", q_no_so, flags=re.IGNORECASE
    ).strip()
    norm_no_road_name = re.sub(
        r"\b(?:duong|pho)\s+", "", name_no_so, flags=re.IGNORECASE
    ).strip()
    if (
        norm_no_road_query
        and norm_no_road_name
        and norm_no_road_query == norm_no_road_name
    ):
        return 100
    if (
        norm_no_road_name
        and norm_no_road_query
        and norm_no_road_name.startswith(norm_no_road_query + " ")
    ):
        return 85 - min(20, 4 * (len(name_no_so.split()) - len(q_no_so.split())))
    norm_name = _normalize_alley_notation(name_no_so)
    norm_query = _normalize_alley_notation(q_no_so)
    if norm_name == norm_query:
        return 100
    clean_name = _strip_admin_prefix(name)
    clean_query = _strip_admin_prefix(query)
    if clean_name and clean_query and clean_name == clean_query:
        return 100
    clean_norm_name = _strip_admin_prefix(norm_name)
    clean_norm_query = _strip_admin_prefix(norm_query)
    if clean_norm_name and clean_norm_query and clean_norm_name == clean_norm_query:
        return 100
    if name and query.startswith(name + " "):
        return 70
    if clean_name and clean_query and clean_query.startswith(clean_name + " "):
        return 70
    if query and name.startswith(query + " "):
        return 85 - min(20, 4 * (len(name.split()) - len(query.split())))
    if clean_query and clean_name and clean_name.startswith(clean_query + " "):
        return 85 - min(20, 4 * (len(clean_name.split()) - len(clean_query.split())))
    if query and query in name:
        return 65 - min(20, 4 * (len(name.split()) - len(query.split())))
    if clean_query and clean_name and clean_query in clean_name:
        return 65 - min(20, 4 * (len(clean_name.split()) - len(clean_query.split())))
    from rapidfuzz import fuzz

    base_fuzz = int(fuzz.ratio(query, name))
    norm_fuzz = int(fuzz.ratio(norm_query, norm_name))
    token_fuzz = int(fuzz.token_set_ratio(clean_query, clean_name))
    word_diff = len(clean_name.split()) - len(clean_query.split())
    if word_diff > 2:
        token_fuzz = max(0, token_fuzz - min(30, 5 * word_diff))
    return max(base_fuzz, norm_fuzz, token_fuzz)


def _deduplicate_destination_branches(
    candidates: list[dict[str, Any]], query: str
) -> list[dict[str, Any]]:
    """Collapse duplicate mall-center records, while keeping outlets and entrances distinct."""
    from src.db.in_memory_cache import normalize_city_key

    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    result: list[dict[str, Any]] = []
    for candidate in candidates:
        name = _text_key(candidate.get("name") or "")
        components = candidate.get("components") or {}
        is_explicit_mall = (
            name.startswith(("vincom ", "aeon mall "))
            and name not in GENERIC_BRANDS
            and (name == _text_key(query) or _text_key(query).startswith(name + " "))
            and ":POI:" in (candidate.get("ref_id") or "").upper()
            and bool(components.get("ward") and components.get("province_city"))
            and not any(
                word in _text_key(candidate.get("formatted") or "")
                for word in ["cong ", "sanh ", "loi vao"]
            )
        )
        if not is_explicit_mall:
            result.append(candidate)
            continue
        key = (
            name,
            _text_key(components.get("ward") or ""),
            _text_key(
                components.get("district") or components.get("_legacy_district") or ""
            ),
            normalize_city_key(components.get("province_city") or ""),
        )
        existing = grouped.get(key)
        if existing is None:
            grouped[key] = candidate
            result.append(candidate)
        else:
            # Prefer the center record that includes a street address over a complex-only record.
            display = _text_key(candidate.get("formatted") or "")
            existing_display = _text_key(existing.get("formatted") or "")
            address = display[len(name) :].strip() if display.startswith(name) else ""
            old_address = (
                existing_display[len(name) :].strip()
                if existing_display.startswith(name)
                else ""
            )
            if re.match(r"^\d+[a-z]?\b", address) and not re.match(
                r"^\d+[a-z]?\b", old_address
            ):
                result[result.index(existing)] = candidate
                grouped[key] = candidate
    return result
