"""LOC-01: explicit location evidence, kept separate from booking readiness.

Levels describe what the map evidence identifies; they are not a scalar where more detail implies coordinates:
- UNRESOLVED: nothing identified.
- AREA_ONLY: a province/ward/area, no street or place.
- STREET_LEVEL: a street without a house number or place; never an exact pickup pin.
- POI_LEVEL: a provider place located at POI precision with valid coordinates.
- ADDRESS_VERIFIED: a numbered address at exact precision whose latest map verification is "verified".

An entrance/tower/gate detail is reported separately (entrance_detail, entrance_verified). A customer-supplied
entrance never upgrades the level and never makes coordinates exact. Booking readiness stays in
src.core.validators.address_ready; this module only classifies and explains.
"""

from typing import Any

AREA_PRECISION = {"province", "district", "ward", "area", "city"}


def _valid_coords(coords: Any) -> bool:
    from src.services.service_area import valid_coords
    return valid_coords(coords)


def _latest_verification(slot: dict) -> str | None:
    for entry in reversed(slot.get("resolution_provenance") or []):
        if isinstance(entry, dict) and entry.get("verification"):
            return entry["verification"]
    return None


def location_evidence(slot: Any) -> dict:
    slot = slot if isinstance(slot, dict) else {}
    comp = slot.get("components") or {}
    precision = slot.get("location_precision")
    named = bool(slot.get("address_name") or slot.get("formatted"))
    coords = _valid_coords(slot.get("coords"))
    verification = _latest_verification(slot)
    if not named and not slot.get("raw"):
        level = "UNRESOLVED"
    elif precision == "exact" and coords and comp.get("detail") and verification == "verified":
        level = "ADDRESS_VERIFIED"
    elif precision == "poi" and coords and verification != "unverified":
        level = "POI_LEVEL"
    elif precision == "road" or (comp.get("street") and not comp.get("detail") and precision not in {"poi", "exact"}):
        level = "STREET_LEVEL"
    elif precision in AREA_PRECISION or (not comp.get("street") and not named):
        level = "AREA_ONLY"
    elif named:
        level = "STREET_LEVEL" if comp.get("street") else "AREA_ONLY"
    else:
        level = "UNRESOLVED"
    verified_coordinates = coords and level in {"POI_LEVEL", "ADDRESS_VERIFIED"}
    return {
        "level": level,
        "verified_coordinates": bool(verified_coordinates),
        "exact_pin": level == "ADDRESS_VERIFIED" or (level == "POI_LEVEL" and slot.get("entrance_verified") is True),
        "entrance_detail": slot.get("entrance_detail"),
        "entrance_verified": bool(slot.get("entrance_verified")),
        "verification": verification,
        "place_id": slot.get("place_id"),
        "original_utterance": slot.get("raw"),
    }
