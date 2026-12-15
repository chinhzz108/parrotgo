"""Separate map search text from the address that a driver reads."""

import re
import unicodedata
from typing import Any

from src.db.in_memory_cache import normalize_geo_key
from src.services.admin_normalizer import POST_MERGER_PROVINCES, PROVINCE_MERGER_MAP
from src.services.service_area import province_key


CODE = r"(?:[A-Za-z]{1,3}\d{1,3}[A-Za-z]?|\d{1,3}[A-Za-z]?|[A-Za-z](?=\s*(?:,|$)))"
ENTRANCE = re.compile(
    r"(?:lối vào chính|main\s+entrance|(?:sảnh|tòa(?:\s+nhà)?|tower|lobby)\s+" + CODE +
    r"|(?:tầng|floor)\s+\d{1,3}(?:\s+tòa(?:\s+nhà)?\s+" + CODE + r")?|(?:nhà\s+ga|terminal)\s+T?\d|gate\s+\d{1,3})\b", re.I)


def split_entrance(raw: str) -> tuple[str, str | None]:
    """LOC-01: 'Times City, tòa T5' -> ('Times City', 'Tòa T5'). The entrance is a pickup instruction, not a new
    search. Deliberately strict: only coded towers/lobbies/floors, terminals, numbered gates in English and
    'lối vào chính/main entrance', and only AFTER a place name ('tầng 30 tòa Lotte Center' is a place, not a
    detail). Vietnamese 'cổng ...' stays with the existing gate handling (gate_phrase + driver note)."""
    text = str(raw or "")
    found = [m for m in ENTRANCE.finditer(text) if m.start() > 0 and re.search(r"[^\W\d_]{3,}", text[:m.start()])]
    if not found:
        return text, None
    place = text
    for m in reversed(found):
        place = place[:m.start()] + " " + place[m.end():]
    place = " ".join(place.replace(" ,", ",").split()).strip(" ,;")
    if not re.search(r"[^\W\d_]{3,}", place):
        return text, None
    detail = ", ".join(dict.fromkeys(m.group().strip() for m in found))
    detail = re.sub(r"(?i)main\s+entrance", "lối vào chính", detail)
    return place, detail[:1].upper() + detail[1:]


def _canonical_spelling(name: str, street: str | None) -> str:
    """LOC-01: '15 Le Van Luong' said without accents keeps the customer's words, but the street the provider
    returned ('Lê Văn Lương') is read back with its own spelling. Only an exact accent-insensitive match is replaced."""
    if not street or re.search(r"[^\x00-\x7f]", name):
        return name
    fold = lambda text: "".join(c for c in unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
                                if unicodedata.category(c) != "Mn").lower()
    folded_name, folded_street = fold(name), fold(street)
    index = folded_name.find(folded_street)
    if index < 0 or len(folded_name) != len(name) or len(folded_street) != len(street):
        return name
    return name[:index] + street + name[index + len(street):]


def simplify_search_address(raw: str) -> str:
    text = raw.strip(" ,;")
    # Preserve the parent alley; the branch/house number is only a driver detail.
    text = re.sub(r"\b(?:ngách|ngach|hẻm|hem)\s+(\d+)/(\d+)(?:/\d+)*", r"ngõ \1", text, flags=re.I)
    text = re.sub(r"\b(?:ngách|ngach|hẻm|hem)\s+\d+[\w/-]*\s+(?=(?:ngõ|ngo|đường|duong|phố|pho)\b)", "", text, flags=re.I)
    text = re.sub(r"^(?:số\s+nhà\s+|(?:nhà\s+)?số\s+|nha\s+so\s+|so\s+)?\d+[a-zA-Z]?(?:[/.-]\d+[a-zA-Z]?)*\s*[,;]?\s+", "", text, flags=re.I)
    text = re.sub(r"\b(?:ngách|ngach|hẻm|hem)\s+\d+[\w/-]*\s*[,;]?", "", text, flags=re.I)
    return " ".join(text.split()).strip(" ,;") or raw.strip()


def area_key(text: str) -> str:
    key = normalize_geo_key(text).strip(" ,.;")
    return re.sub(r"^(?:thanh pho|tinh|tp\.?|phuong|xa|thi tran)\s+", "", key)


def input_level(raw: str, candidate: dict[str, Any] | None = None) -> str:
    key = area_key(raw)
    provinces = set(POST_MERGER_PROVINCES) | set(PROVINCE_MERGER_MAP)
    if key in provinces:
        return "province"
    comp = (candidate or {}).get("components") or {}
    city = comp.get("province_city") or ""
    if city:
        city_tail = re.sub(r"^(?:thành phố|tỉnh|tp\.?)\s+", "", city, flags=re.I)
        locality = re.sub(r"(?:,\s*|\s+)(?:(?:thành phố|tỉnh|tp\.?)\s+)?" + re.escape(city_tail) + r"\s*$", "", raw, flags=re.I)
        if re.match(r"^(?:phường|phuong|xã|xa|thị trấn|thi tran)\s+", locality.strip(), re.I) and "," not in locality and not re.search(r"\b(?:ngõ|ngách|đường|phố|số nhà|ngo|ngach|duong|pho)\b", locality, re.I):
            return "ward"
        if area_key(locality) and area_key(locality) == area_key(comp.get("ward") or ""):
            return "ward"
    if key and key == area_key(comp.get("ward") or ""):
        return "ward"
    if re.match(r"^(?:phường|phuong|xã|xa|thị trấn|thi tran)\s+", raw.strip(), re.I) and "," not in raw:
        return "ward"
    if comp.get("province_city") and key == province_key(comp["province_city"]):
        return "province"
    return "place"


def requested_place_name(raw: str, components: dict[str, Any]) -> str:
    """Keep customer details; omit administrative tails and legacy district."""
    text = raw.strip(" ,;")
    # Prefixes delimit an administrative tail even when speech omitted commas.
    text = re.split(r"(?:,\s*|\s+)(?:phường|xã|thị trấn|quận|huyện|tỉnh|thành phố)\s+", text, maxsplit=1, flags=re.I)[0]
    for field in ("province_city", "ward", "_legacy_district", "district"):
        tail = components.get(field)
        if tail:
            tail = re.sub(r"^(?:thành phố|tỉnh|tp\.?|phường|xã|quận|huyện)\s+", "", str(tail), flags=re.I)
            boundary = r"(?:,\s*|\s+)" if field == 'province_city' else r"(?:,\s*|\s+(?:phường|xã|quận|huyện)\s+)"
            text = re.sub(boundary + r"(?:(?:thành phố|tỉnh|tp\.?|phường|xã|quận|huyện)\s+)?" + re.escape(tail) + r"\s*$", "", text, flags=re.I).strip(" ,;")
    return text


def compose_driver_address(name: str, components: dict[str, Any]) -> str:
    return ", ".join(str(part).strip(" ,;") for part in (name, components.get("ward"), components.get("province_city")) if part)


def place_name_key(text: str) -> str:
    """Ignore street markers, preserving every house number and qualifier."""
    return ' '.join(re.sub(r'\b(?:duong|pho|so nha|so)\b', ' ', normalize_geo_key(text)).split())


def has_full_address(slot: dict[str, Any]) -> bool:
    comp = slot.get("components") or {}
    name = slot.get("address_name") or ""
    if comp.get("ward"):
        return bool(name and comp.get("province_city") and area_key(name) not in {area_key(comp["ward"]), area_key(comp["province_city"])})
    # CONV-01: a provider POI located at POI precision is identified by its name and coordinates; its post-merger
    # ward is often absent from the provider, and asking the customer for it is an irrelevant question.
    from src.services.service_area import valid_coords
    return bool(name and comp.get("province_city") and area_key(name) != area_key(comp["province_city"])
                and slot.get("location_precision") == "poi" and valid_coords(slot.get("coords")))


def _provider_place_name(result: dict[str, Any], comp: dict[str, Any]) -> str:
    """First segment of the provider's own formatted address (POI or numbered street), never invented."""
    from src.config import settings
    if not settings.ADDRESS_VERIFICATION_ENABLED or not result.get("formatted"):
        return ""
    first = str(result["formatted"]).split(",")[0].strip()
    if not first or area_key(first) in {area_key(comp.get("ward") or ""), area_key(comp.get("province_city") or "")}:
        return ""
    return first


def has_place_reference(result: dict[str, Any]) -> bool:
    """Provider evidence of a street/POI, independent of customer house details."""
    comp = result.get('components') or {}
    name = result.get('name') or result.get('address_name') or requested_place_name(result.get('formatted') or '', comp)
    if re.match(r'^(?:phường|phuong|xã|xa|thị trấn|thi tran|tỉnh|tinh|thành phố|thanh pho)\s+', name, re.I):
        return False
    if comp.get('street'):
        return True
    if area_key(name) in {area_key(comp.get('ward') or ''), area_key(comp.get('province_city') or '')}:
        return False
    return bool(comp.get('street') or name)


def result_to_driver_address(result: dict[str, Any], raw: str, role: str) -> dict[str, Any]:
    result = dict(result)
    comp = dict(result.get("components") or {})
    from src.services.admin_normalizer import normalize_province_name
    comp["province_city"] = normalize_province_name(comp.get("province_city"))
    # Never strip arbitrary bare district names from a new-format address.
    comp["district"] = None
    result["components"] = comp
    result["requested_name"] = requested_place_name(raw, comp)
    level = input_level(raw, result)
    result["input_level"] = level
    result["coords_purpose"] = "service_area_reference"
    if level == 'place' and not has_place_reference(result):
        result.update(tool_status='AMBIGUOUS', clarification_kind='need_place', requires_confirmation=False,
                      address_name=None, coords=None, service_area_allowed=False)
        return result
    if level == "province":
        result.update(tool_status="AMBIGUOUS", clarification_kind="need_ward", requires_confirmation=False, address_name=None)
        return result
    if level == "ward":
        result.update(tool_status="AMBIGUOUS", clarification_kind="need_place", requires_confirmation=False, address_name=None)
        return result
    name = result.get("name") or _provider_place_name(result, comp)
    if not name and result.get("location_precision") == "poi" and result.get("formatted"):
        # CONV-01: a POI is read back by its own name, never by the street it stands on.
        name = requested_place_name(result["formatted"], comp)
    name = name or comp.get("street") or ""
    if not name and result.get('formatted'):
        # Older adapters provide a formatted POI but no separate name. Preserve
        # that provider name; never fill a missing administrative component.
        name = requested_place_name(result['formatted'], comp)
    if area_key(name) in {area_key(comp.get("ward") or ""), area_key(comp.get("province_city") or "")}:
        name = ""
    # Only carry the customer's name immediately when fine details were removed
    # for searching. A different POI name is explicitly confirmed in two stages.
    if simplify_search_address(raw) != raw.strip(" ,;") and result["requested_name"]:
        from src.config import settings
        from src.services.address_verification import alleys, house_number
        requested_name = result["requested_name"]
        requested_key = normalize_geo_key(requested_name)
        anchor = normalize_geo_key(comp.get('street') or name)
        anchor = re.sub(r'^(?:duong|pho)\s+', '', anchor)
        same_key = place_name_key(name) == place_name_key(requested_name)
        same_place = same_key or bool(anchor and re.search(r'\b' + re.escape(anchor) + r'\b', requested_key))
        if settings.ADDRESS_VERIFICATION_ENABLED:
            # PR-08C (Q2): never read back a bare number, keep the provider's name when it already carries the
            # customer's house number, and never substitute one side's number/alley for the other's.
            raw_hn, name_hn = house_number(raw), house_number(name)
            conflict = bool(raw_hn and name_hn and raw_hn != name_hn) or bool(
                alleys(name) and alleys(raw) and alleys(name) != alleys(raw))
            keep_provider = not re.search(r"[^\W\d_]", requested_name) or bool(raw_hn and name_hn == raw_hn)
            # An identical key is the same name; the provider's name is kept only against a looser anchor match.
            same_place = same_place and not conflict and bool(re.search(r"[^\W\d_]", requested_name)) and (
                same_key or not keep_provider)
        if same_place:
            name = _canonical_spelling(requested_name, comp.get("street"))
    result["address_name"] = name
    result["formatted"] = compose_driver_address(name, comp)
    result["requires_confirmation"] = True
    result["is_mega_poi"] = bool(result.get("is_mega_poi"))
    physical_detail = bool(re.search(r"cổng|sảnh|tòa|tầng|đối diện|bên cạnh|ngay trước", raw, re.I))
    needs_detail = role in {"pickup", "stopover"} and ((result["is_mega_poi"] and not physical_detail) or (comp.get("street") and not comp.get("detail") and not physical_detail and not re.search(r"\d", raw)))
    result["needs_pickup_detail"] = bool(needs_detail)
    if not has_full_address(result):
        if name and not comp.get('ward'):
            result.update(tool_status='AMBIGUOUS', requires_confirmation=True, clarification_kind='confirm_place')
        else:
            result.update(tool_status="AMBIGUOUS", requires_confirmation=False, clarification_kind="need_place" if comp.get("ward") else "need_ward")
    return result
