"""Merge customer address details without importing an unconfirmed map address."""

import re
from typing import Any

from src.db.in_memory_cache import normalize_geo_key
from src.services.service_area import explicit_province, province_key


def clean_address_detail(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ,;.!?")
    text = re.sub(r"^(?:ý\s+(?:tôi|mình|em)\s+là|(?:tôi|mình|em)\s+muốn\s+nói(?:\s+là)?|ý là)\s*[,;:]?\s*", "", text, flags=re.I)
    text = re.sub(r"^(?:nhưng|mà)\s+", "", text, flags=re.I)
    text = re.sub(r"^(?:(?:tôi|mình|em)\s+)?(?:bổ sung(?: thêm)?|nói thêm|thêm thông tin)(?:\s+là)?\s*[,;:]?\s+", "", text, flags=re.I)
    text = re.sub(r"^(?:cái đó|chỗ đó|địa điểm đó|địa chỉ đó|nó)\s+(?:ở|tại)\s+", "", text, flags=re.I)
    # In a correction, only the positive clause is searchable.
    if re.match(r"^(?:dạ\s+)?(?:không|sai|nhầm|chưa đúng)", text, re.I):
        correction = re.search(r"\b(?:nhưng|mà|thực ra|địa chỉ đúng là)\s+(?:là\s+)?", text, re.I)
        if correction:
            text = text[correction.end():]
        else:
            text = re.sub(
                r"^(?:dạ\s+)?(?:không đúng|không phải(?:\s+(?:chỗ đó|nơi đó|địa chỉ đó|ở đó))?|sai(?: rồi)?|nhầm(?: rồi)?|chưa đúng|không)(?:\s+(?:em|ạ|nhé))?\s*[,;.!]?\s*",
                "", text, flags=re.I,
            )
    text = re.sub(r"^(?:dạ\s+)?(?:(?:tôi|mình|em|anh|chị)\s+)?(?:(?:địa chỉ|chỗ đó)\s+(?:là|ở)|(?:bổ sung|thêm thông tin)(?:\s+là)?|(?:nó\s+)?(?:đang\s+)?(?:ở|tại)|là)\s+", "", text, flags=re.I)
    return re.sub(r"\s+(?:ạ|nhé|nhá|giúp tôi|giúp em)$", "", text, flags=re.I).strip(" ,;.!?")


_MARKERS = re.compile(
    r"(?:^|[,;]\s*|\s+)(?=(?:phường|xã|thị trấn|quận|huyện|tỉnh|thành phố|tp\.?|đường|phố|ngõ|ngách|hẻm|số nhà|số)\s+)", re.I,
)


def _parts(text: str) -> dict[str, str]:
    chunks = [part.strip(" ,;") for clause in re.split(r"[,;]", text) for part in _MARKERS.split(clause) if part.strip(" ,;")]
    parts = {}
    for chunk in chunks:
        province = None if re.match(r"^(?:đường|phố|ngõ|ngách|hẻm|phường|xã|quận|huyện|số)\s+", chunk, re.I) else explicit_province(chunk)
        if province:
            # Separate a bare province suffix from the customer's place name.
            words = chunk.split()
            for index in range(len(words)):
                suffix = " ".join(words[index:])
                if normalize_geo_key(re.sub(r"^(?:tỉnh|thành phố|tp\.?)\s+", "", suffix, flags=re.I)) == normalize_geo_key(province):
                    if index:
                        parts.update(_parts(" ".join(words[:index])))
                    parts["province"] = suffix
                    break
            else:
                parts["province"] = province
            continue
        kind = "place"
        for field, pattern in (
            ("ward", r"^(?:phường|xã|thị trấn)\s+"),
            ("district", r"^(?:quận|huyện)\s+"),
            ("street", r"^(?:đường|phố)\s+"),
            ("alley", r"^(?:ngõ|hẻm)\s+"),
            ("branch", r"^ngách\s+"),
            ("house", r"^(?:số nhà|số|nhà số)\s+\d"),
        ):
            if re.match(pattern, chunk, re.I):
                kind = field
                break
        if kind == "place":
            house = re.match(r"^(\d+[\w/-]*)\s+(.+)$", chunk)
            if house:
                parts["house"] = house.group(1)
                chunk = house.group(2)
        parts[kind] = chunk
    return parts


def merge_address_detail(previous: str, detail: str, components: dict[str, Any] | None = None) -> str:
    """Newest component wins; administrative context comes only from customer text."""
    detail = clean_address_detail(detail)
    if not detail:
        return previous
    old, new = _parts(previous), _parts(detail)
    # Map components can classify text already spoken by the customer, but may
    # never contribute a new value to the search query.
    if "place" in old and (components or {}).get("street"):
        if normalize_geo_key(old["place"]) == normalize_geo_key(re.sub(r"^(?:đường|phố)\s+", "", components["street"], flags=re.I)):
            old["street"] = old.pop("place")
    poi_prefix = r"^(?:bệnh viện|bv|vincom|aeon|khách sạn|trường|bến xe|sân bay|chung cư|tòa nhà|chợ)\b"
    if "street" in old and "place" in new and "place" not in old:
        if not re.match(poi_prefix, new["place"], re.I):
            new["street"] = new.pop("place")
        else:
            for field in ("street", "alley", "branch", "house"):
                old.pop(field, None)
    if "province" in new and "province" in old and province_key(new["province"]) != province_key(old["province"]):
        old.pop("ward", None)
        old.pop("district", None)
    if "ward" in new:
        old.pop("district", None)
    if "street" in new and normalize_geo_key(new["street"]) != normalize_geo_key(old.get("street", "")):
        old.pop("alley", None)
        old.pop("branch", None)
        old.pop("house", None)
    if "place" in new and "place" in old:
        before, added = old["place"], new["place"]
        bkey, akey = normalize_geo_key(before), normalize_geo_key(added)
        if akey == bkey or akey.startswith(bkey + " "):
            pass
        elif bkey.startswith(akey + " ") or akey in bkey:
            new["place"] = before
        elif re.match(poi_prefix, added, re.I) or re.match(r"\d", added):
            for key in ("street", "alley", "branch", "house"):
                old.pop(key, None)
        else:
            new["place"] = f"{before} {added}"
    old.update(new)
    # House and alley qualifiers precede the named street/POI.
    return ", ".join(old[key] for key in ("house", "branch", "alley", "place", "street", "ward", "district", "province") if old.get(key))
