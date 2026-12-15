"""Nationwide Vietnam coverage; missing locality is not an exclusion."""

import math
import re
from typing import Any

from src.config import settings
from src.core.time_utils import valid_coords
from src.db.in_memory_cache import normalize_geo_key
from src.services.admin_normalizer import normalize_province_name
from src.services.admin_normalizer import POST_MERGER_PROVINCES, PROVINCE_MERGER_MAP
from src.services.admin_normalizer import parse_service_area, province_key  # noqa: F401  (re-exported)

NORTHERN_PROVINCES = {
    "ha noi", "hai phong", "quang ninh", "bac ninh", "hung yen", "ninh binh", "phu tho",
}
SERVICE_PROVINCES = tuple(POST_MERGER_PROVINCES.values())
VIETNAM_PROVINCES = set(POST_MERGER_PROVINCES)
SERVICE_LABEL = "toàn quốc Việt Nam"


def coverage_answer(text: str) -> str | None:
    """Explicit scope answers bypass old regional FAQ and enumerate on request."""
    key = normalize_geo_key(text)
    mentions = {province for alias, province in {**POST_MERGER_PROVINCES, **PROVINCE_MERGER_MAP}.items()
                if re.search(r'\b' + re.escape(alias) + r'\b', key)}
    scope = re.search(r'phạm vi|bán kính|giới hạn.*100\s*(?:km|cây số)|khu vực.*(?:hỗ trợ|phục vụ)|(?:hỗ trợ|phục vụ).*(?:tỉnh|thành phố|ở đâu)', text, re.I)
    availability = re.search(r'hỗ trợ|phục vụ|(?:đón|đến|đi|đặt xe).*(?:được không|không ạ)|(?:ở|tại).*(?:có được|được không)', text, re.I)
    if not scope and not (mentions and availability):
        return None
    if len(mentions) == 1:
        province = mentions.pop()
        return f"Tổng đài {'có' if province in service_province_names() else 'chưa'} hỗ trợ tại {province} ạ."
    listing = re.search(r'những|các tỉnh|tỉnh nào|thành phố nào|cụ thể|liệt kê', text, re.I)
    return 'Tổng đài hỗ trợ ' + (', '.join(service_province_names()) if listing else service_label()) + ' ạ.'


def service_center() -> dict[str, float]:
    return {"lat": settings.SERVICE_CENTER_LAT, "lng": settings.SERVICE_CENTER_LNG}


def explicit_province(text: str) -> str | None:
    key = normalize_geo_key(text).strip(" ,.;")
    provinces = {**POST_MERGER_PROVINCES, **PROVINCE_MERGER_MAP}
    for suffix in sorted(provinces, key=len, reverse=True):
        if key == suffix or key.endswith(" " + suffix):
            # A bare one-word suffix can be part of a street name (Nguyễn Huệ).
            # Require a standalone administrative clause for that case.
            if " " not in suffix and key != suffix:
                prefix = key[:-len(suffix)].rstrip()
                if not prefix.endswith(",") and not re.search(r"(?:^|\s)(?:tinh|thanh pho|tp)\.?$", prefix):
                    continue
            return provinces[suffix]
    return None


def distance_from_center_meters(coords: Any) -> float | None:
    if not valid_coords(coords):
        return None
    lat1, lng1 = map(math.radians, (settings.SERVICE_CENTER_LAT, settings.SERVICE_CENTER_LNG))
    lat2, lng2 = map(math.radians, (float(coords["lat"]), float(coords["lng"])))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371008.8 * 2 * math.asin(min(1, math.sqrt(a)))


def serviceable_provinces() -> set[str]:
    """Booking scope of this deployment (PR-08C Q1); search coverage stays VIETNAM_PROVINCES."""
    if settings.SERVICE_AREA_MODE != "pilot":
        return set(VIETNAM_PROVINCES)
    # PR-08D: a pilot never widens to nationwide. Startup validation rejects a missing or mistyped list;
    # if it is bypassed, unknown names are ignored and an empty list serves nowhere.
    return parse_service_area(settings.SERVICE_AREA_PROVINCES)[0] & VIETNAM_PROVINCES


def service_province_names() -> tuple[str, ...]:
    provinces = serviceable_provinces()
    return tuple(name for key, name in POST_MERGER_PROVINCES.items() if key in provinces)


def service_label() -> str:
    """Spoken booking scope; equals SERVICE_LABEL unless the pilot narrows SERVICE_AREA_PROVINCES."""
    names = service_province_names()
    return SERVICE_LABEL if len(names) == len(VIETNAM_PROVINCES) else ", ".join(names) or "chưa cấu hình tỉnh nào"


def in_service_area(coords: Any, province: str | None) -> bool:
    return valid_coords(coords) and province_key(province) in serviceable_provinces()


def search_area_params() -> dict[str, Any]:
    return {"display_type": 5}
