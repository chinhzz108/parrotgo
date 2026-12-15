"""Autocomplete V4 + Place V4; provider order and new boundaries are authoritative."""

from typing import Any
import hashlib
import unicodedata
import httpx
from concurrent.futures import Future
from threading import Lock, BoundedSemaphore
from copy import deepcopy

from src.core.time_utils import valid_coords
from src.services.driver_address import input_level, has_place_reference, requested_place_name, place_name_key
from src.services.service_area import VIETNAM_PROVINCES, in_service_area, province_key, explicit_province
from src.config import settings
from src.db.in_memory_cache import normalize_geo_key
from src.services.ttl_cache import TTLCache
from src.services.latency import measure, observe


_flight_lock = Lock()
_flights = {}
_request_slots = BoundedSemaphore(3)
_EVAL_REQUEST_BUDGET = None


def _eval_error_summary(response, api_key) -> str:
    """Evaluation-only: short provider error text with any credential removed. Never the request URL."""
    import re
    try:
        body = response.json()
        if isinstance(body, dict):
            text = "; ".join(f"{k}={body[k]}" for k in ("code", "error", "message", "msg", "status") if k in body)
        else:
            text = str(body)
    except Exception:
        text = getattr(response, "text", "") or ""
    text = str(text)
    if api_key:
        text = text.replace(str(api_key), "<redacted>")
    text = re.sub(r"[A-Za-z0-9_-]{24,}", "<redacted>", text)
    return text[:160]


def _get_json(client, endpoint, params):
    if not settings.MAP_SINGLEFLIGHT_ENABLED:
        return _fetch_json(client, endpoint, params)
    key = (id(client), endpoint, tuple(sorted(params.items())))
    with _flight_lock:
        future = _flights.get(key)
        owner = future is None
        if owner:
            future = _flights[key] = Future()
    if not owner:
        observe('vietmap_singleflight_wait', 0)
        from src.services.deadline import remaining
        return deepcopy(future.result(timeout=remaining(settings.MAP_TIMEOUT_SECONDS)))
    try:
        value = _fetch_json(client, endpoint, params)
        future.set_result(value)
        return deepcopy(value)
    except BaseException as exc:
        future.set_exception(exc)
        raise
    finally:
        with _flight_lock:
            _flights.pop(key, None)


def _fetch_json(client, endpoint, params):
    cache = getattr(client, "_v4_cache", None)
    # Keep accents and query constraints in the key. A corrected query must
    # never reuse a previous broader autocomplete result.
    key = (endpoint, hashlib.sha256(str(client.api_key).encode()).hexdigest(),
           tuple(sorted((name, unicodedata.normalize("NFC", str(value)).strip()) for name, value in params.items() if name != "apikey")))
    if isinstance(cache, TTLCache) and settings.MAP_CACHE_TTL_SECONDS > 0:
        cached = cache.get(key)
        if cached is not None:
            observe("vietmap_cache_hit", 0)
            return cached
    stage = "vietmap_autocomplete" if "autocomplete" in endpoint else "vietmap_place"
    with measure(stage):
        from src.services.map_budget import consume
        consume()
        from src.services.deadline import active, remaining
        if not _request_slots.acquire(timeout=remaining(settings.MAP_TIMEOUT_SECONDS)):
            raise TimeoutError('Map admission deadline')
        started = __import__('time').perf_counter()
        reserved = False
        try:
            if _EVAL_REQUEST_BUDGET is not None:
                _EVAL_REQUEST_BUDGET.reserve()
                reserved = True
            kwargs = {'timeout': remaining(settings.MAP_TIMEOUT_SECONDS)} if active() else {}
            response = client._get_http_client().get(endpoint, params=params, **kwargs)
            if _EVAL_REQUEST_BUDGET is not None and reserved:
                event = {
                    "endpoint": "autocomplete" if "autocomplete" in endpoint else "place",
                    "status_code": response.status_code,
                    "latency_ms": round((__import__('time').perf_counter() - started) * 1000, 2),
                }
                if response.status_code != 200:
                    event["error"] = _eval_error_summary(response, client.api_key)
                _EVAL_REQUEST_BUDGET.record(event)
        except Exception as exc:
            if _EVAL_REQUEST_BUDGET is not None:
                _EVAL_REQUEST_BUDGET.record({
                    "endpoint": "autocomplete" if "autocomplete" in endpoint else "place",
                    "status": type(exc).__name__,
                    "latency_ms": round((__import__('time').perf_counter() - started) * 1000, 2),
                })
            raise
        finally:
            _request_slots.release()
        if response.status_code != 200:
            raise ValueError("map_http_error")
        body = response.json()
    # Never cache provider errors, empty results or incomplete place responses.
    if "autocomplete" in endpoint:
        rows = body if isinstance(body, list) else body.get("data", []) if isinstance(body, dict) else []
        valid = isinstance(rows, list) and any(isinstance(row, dict) and row.get("ref_id") for row in rows)
    else:
        valid = isinstance(body, dict) and valid_coords({"lat": body.get("lat"), "lng": body.get("lng")})
    if valid and isinstance(cache, TTLCache):
        cache.put(key, body, settings.MAP_CACHE_TTL_SECONDS)
    return body


def components(row: dict[str, Any]) -> dict[str, Any]:
    comp = {"detail": row.get("hs_num"), "street": row.get("street"), "ward": row.get("ward"), "province_city": row.get("city"), "district": None}
    for boundary in row.get("boundaries") or []:
        if not isinstance(boundary, dict):
            continue
        field = {0: "province_city", 2: "ward"}.get(boundary.get("type"))
        if field and not comp.get(field):
            comp[field] = boundary.get("full_name") or boundary.get("name")
    return comp


def candidate(row: dict[str, Any]) -> dict[str, Any]:
    comp = components(row)
    return {"ref_id": row.get("ref_id"), "name": row.get("name"), "formatted": row.get("display"), "components": comp, "city": comp.get("province_city"), "entry_points": row.get("entry_points") or [], "distance": row.get("distance"), "source": "vietmap_v4"}


def result(status: str, **fields: Any) -> dict[str, Any]:
    return {"tool_status": status, "formatted": None, "components": {}, "coords": None, "candidates": [], "location_precision": "unknown", "requires_confirmation": False, "service_area_allowed": False, **fields}


def deduplicate_candidates(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse duplicate listings without merging distinct wards or street numbers."""
    unique, seen = [], set()
    for item in items:
        comp = item.get("components") or {}
        name = normalize_geo_key(str(item.get("name") or ""))
        address = normalize_geo_key(str(item.get("formatted") or ""))
        ward = normalize_geo_key(str(comp.get("ward") or ""))
        city = province_key(comp.get("province_city") or item.get("city"))
        key = (name, address, ward, city,
               normalize_geo_key(str(comp.get("street") or "")),
               normalize_geo_key(str(comp.get("detail") or "")))
        # Missing boundaries cannot establish that two map pins are the same place.
        if name and address and ward and city:
            if key in seen:
                continue
            seen.add(key)
        unique.append(item)
    return unique


def resolve(client: Any, query: str, metadata: dict[str, Any]) -> dict[str, Any]:
    try:
        original = metadata.get('original_input') or query
        city = explicit_province(original) or explicit_province(query)
        selected = metadata.get("selected_candidate")
        if not isinstance(selected, dict) or not selected.get("ref_id"):
            # Rank by the customer's text. Combining a fixed focus with a
            # search circle can promote unrelated POIs (e.g. garages for a
            # station query). Enforce coverage using Place coordinates below.
            body = _get_json(client, "https://maps.vietmap.vn/api/autocomplete/v4", {
                "apikey": client.api_key, "text": " ".join(query.split()), "display_type": 5,
            })
            rows = body if isinstance(body, list) else body.get("data", []) if isinstance(body, dict) else []
            candidates, seen = [], set()
            outside = False
            for row in rows:
                if not isinstance(row, dict) or not row.get("ref_id") or row["ref_id"] in seen:
                    continue
                seen.add(row["ref_id"])
                item = candidate(row)
                if item['city'] and province_key(item["city"]) not in VIETNAM_PROVINCES:
                    outside = True
                    continue
                if city and item['city'] and province_key(item['city']) != province_key(city):
                    continue
                candidates.append(item)
            candidates = deduplicate_candidates(candidates)
            if not candidates:
                return result("NOT_FOUND", clarification_kind="out_of_area" if outside else "not_found")
            level = input_level(original, candidates[0])
            if level in {"province", "ward"}:
                if level == "province":
                    candidates[0]["components"]["ward"] = None
                return result("AMBIGUOUS", **candidates[0], input_level=level, clarification_kind="need_ward" if level == "province" else "need_place")
            places = [c for c in candidates if has_place_reference(c)]
            if not places:
                return result('AMBIGUOUS', components=candidates[0]['components'], clarification_kind='need_place', input_level=level)
            exact = [c for c in places if place_name_key(c.get('name') or '') == place_name_key(requested_place_name(original, c['components']))]
            if exact:
                places = exact
            # PR-08C (Q3): branches in different provinces ask for the province first; the same-province
            # choice between branches is left to the verification verdict below.
            if not city and len({province_key(c['city']) for c in places if c.get('city')}) > 1:
                return result('AMBIGUOUS', clarification_kind='city')
            selected, house_verified = places[0], None
            if settings.ADDRESS_VERIFICATION_ENABLED:
                from src.services.address_verification import decide
                verdict = decide(query, places)
                if verdict.kind == "none":
                    return result("NOT_FOUND", clarification_kind="not_found", rejected_candidates=verdict.rejected)
                if verdict.kind == "distinguish":
                    return result("AMBIGUOUS", candidates=verdict.candidates, clarification_kind="distinguish")
                selected, house_verified = verdict.selected, verdict.house_number_verified
        else:
            house_verified = None
        detail = _get_json(client, "https://maps.vietmap.vn/api/place/v4", {"apikey": client.api_key, "refid": selected["ref_id"]})
        if not isinstance(detail, dict):
            return result("API_ERROR")
        comp = {**(selected.get("components") or {}), **{k: v for k, v in components(detail).items() if v}}
        reference = {**selected, 'name': detail.get('name') or selected.get('name'), 'components': comp}
        if not has_place_reference(reference):
            return result('AMBIGUOUS', components=comp, clarification_kind='need_place')
        if not comp.get('province_city'):
            return result('AMBIGUOUS', components=comp, clarification_kind='city')
        if city and province_key(comp['province_city']) != province_key(city):
            return result('AMBIGUOUS', clarification_kind='city')
        coords = None
        try:
            point = {"lat": float(detail["lat"]), "lng": float(detail["lng"])}
            if valid_coords(point):
                coords = point
        except (KeyError, TypeError, ValueError):
            pass
        if not coords:
            return result("AMBIGUOUS", components=comp, clarification_kind="missing_reference")
        name = selected.get("name") or detail.get("name") or detail.get("address") or comp.get("street")
        mega = bool(selected.get("entry_points")) or any(word in (name or "").lower() for word in ("sân bay", "bệnh viện", "bến xe", "vincom", "aeon", "times city", "royal city"))
        if not in_service_area(coords, comp.get("province_city")):
            # PR-08C/08D (Q1): located, only outside this deployment's booking scope. The provider fields are kept
            # so the resolver verifies them first: an unverified place is never reported as out of area.
            return result("NOT_FOUND", name=name, formatted=detail.get("display") or selected.get("formatted"),
                          components=comp, coords=coords, place_id=selected["ref_id"], clarification_kind="out_of_area",
                          location_resolved=True, service_area_allowed=False, house_number_verified=house_verified)
        return result("SUCCESS", name=name, formatted=detail.get("display") or selected.get("formatted"), components=comp, coords=coords, place_id=selected["ref_id"], location_precision="anchor", is_mega_poi=mega, service_area_allowed=True, coords_purpose="service_area_reference", source="vietmap_v4", house_number_verified=house_verified)
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        # Request URLs contain an API key and must not escape to user-facing logs.
        return result("API_ERROR")
