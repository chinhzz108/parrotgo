"""Administrative boundary normalizer supporting Vietnam's 2-level post-merger system (post 01/07/2025).

Vietnam abolished the district level (quận, huyện, thị xã, thành phố thuộc tỉnh)
and merged provinces down to 34 provincial units and consolidated communes/wards.
This module ensures:
1. Both pre-merger and post-merger inputs are accepted and understood.
2. All output results (formatted addresses and components) are standardized to the
   post-merger 2-level system (district is None, formatted address has no district,
   and provinces/wards follow the official consolidated administrative units).
"""

import re
import unicodedata
from typing import Any, Dict, Optional, Tuple

# Official 34 post-merger provinces/cities
POST_MERGER_PROVINCES: dict[str, str] = {
    "ha noi": "Hà Nội",
    "ho chi minh": "Hồ Chí Minh",
    "da nang": "Đà Nẵng",
    "hai phong": "Hải Phòng",
    "can tho": "Cần Thơ",
    "hue": "Huế",
    "an giang": "An Giang",
    "bac ninh": "Bắc Ninh",
    "ca mau": "Cà Mau",
    "cao bang": "Cao Bằng",
    "dak lak": "Đắk Lắk",
    "dien bien": "Điện Biên",
    "dong nai": "Đồng Nai",
    "dong thap": "Đồng Tháp",
    "gia lai": "Gia Lai",
    "ha tinh": "Hà Tĩnh",
    "hung yen": "Hưng Yên",
    "khanh hoa": "Khánh Hòa",
    "lai chau": "Lai Châu",
    "lam dong": "Lâm Đồng",
    "lang son": "Lạng Sơn",
    "lao cai": "Lào Cai",
    "nghe an": "Nghệ An",
    "ninh binh": "Ninh Bình",
    "phu tho": "Phú Thọ",
    "quang ngai": "Quảng Ngãi",
    "quang ninh": "Quảng Ninh",
    "quang tri": "Quảng Trị",
    "son la": "Sơn La",
    "tay ninh": "Tây Ninh",
    "thai nguyen": "Thái Nguyên",
    "thanh hoa": "Thanh Hóa",
    "tuyen quang": "Tuyên Quang",
    "vinh long": "Vĩnh Long",
}

# Pre-merger province mapping to the consolidated 34 provinces
PROVINCE_MERGER_MAP: dict[str, str] = {
    # Historical / former provinces
    "ha tay": "Hà Nội",
    # 2025 mergers (based on Vietmap official administrative mapping)
    "bac giang": "Bắc Ninh",
    "bac kan": "Thái Nguyên",
    "ha giang": "Tuyên Quang",
    "hoa binh": "Phú Thọ",
    "vinh phuc": "Phú Thọ",
    "hai duong": "Hải Phòng",
    "thai binh": "Hưng Yên",
    "ha nam": "Ninh Bình",
    "nam dinh": "Ninh Bình",
    "quang binh": "Quảng Trị",
    "quang nam": "Đà Nẵng",
    "binh dinh": "Gia Lai",
    "phu yen": "Đắk Lắk",
    "dak nong": "Lâm Đồng",
    "binh thuan": "Lâm Đồng",
    "ninh thuan": "Khánh Hòa",
    "binh duong": "Hồ Chí Minh",
    "ba ria vung tau": "Hồ Chí Minh",
    "vung tau": "Hồ Chí Minh",
    "binh phuoc": "Đồng Nai",
    "long an": "Tây Ninh",
    "tien giang": "Đồng Tháp",
    "ben tre": "Vĩnh Long",
    "tra vinh": "Vĩnh Long",
    "hau giang": "Cần Thơ",
    "soc trang": "Cần Thơ",
    "kien giang": "An Giang",
    "bac lieu": "Cà Mau",
    "yen bai": "Lào Cai",
}

# Known pre-merger district names to remove if they appear without administrative prefix
COMMON_PRE_MERGER_DISTRICTS = {
    "ba dinh", "hoan kiem", "hai ba trung", "dong da", "tay ho", "cau giay",
    "thanh xuan", "hoang mai", "long bien", "nam tu liem", "bac tu liem",
    "ha dong", "son tay", "ba vi", "chuong my", "dan phuong", "dong anh",
    "gia lam", "hoai duc", "me linh", "my duc", "phu xuyen", "phuc tho",
    "quoc oai", "soc son", "thach that", "thanh oai", "thanh tri", "thuong tin", "ung hoa",
    "quan 1", "quan 2", "quan 3", "quan 4", "quan 5", "quan 6", "quan 7", "quan 8",
    "quan 9", "quan 10", "quan 11", "quan 12", "binh tan", "binh thanh", "go vap",
    "phu nhuan", "tan binh", "tan phu", "thu duc", "binh chanh", "can gio",
    "cu chi", "hoc mon", "nha be",
    "hai chau", "thanh khe", "son tra", "ngu hanh son", "lien chieu", "cam le", "hoa vang",
    "hong bang", "ngo quyen", "le chan", "hai an", "kien an", "do son", "duong kinh",
    "ninh kieu", "binh thuy", "cai rang", "o mon", "thot not",
}


def _norm_text(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    plain = "".join(c for c in plain if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def normalize_province_name(name: str | None) -> str | None:
    """Normalize pre-merger merged province names to consolidated post-merger provinces."""
    if not isinstance(name, str) or not name.strip():
        return None
    key = _norm_text(name)
    key = re.sub(r"^(?:thanh pho|tinh|tp)\s+", "", key).strip()
    if key in PROVINCE_MERGER_MAP:
        return PROVINCE_MERGER_MAP[key]
    return name.strip()


def strip_district_from_formatted(
    formatted: str | None, district_hint: str | None = None
) -> str | None:
    """Strip district names from a formatted address string to adhere to 2-level format.
    
    Examples:
        "15 Lê Văn Lương, Nhân Chính, Thanh Xuân, Hà Nội" -> "15 Lê Văn Lương, Nhân Chính, Hà Nội"
        "191 Phố Bà Triệu, Phường Lê Đại Hành, Quận Hai Bà Trưng, Thành Phố Hà Nội"
            -> "191 Phố Bà Triệu, Phường Lê Đại Hành, Thành Phố Hà Nội"
        "Ngõ 78 Cầu Giấy, Quan Hoa, Cầu Giấy, Hà Nội" -> "Ngõ 78 Cầu Giấy, Quan Hoa, Hà Nội"
    """
    if not isinstance(formatted, str) or not formatted.strip():
        return formatted

    parts = [p.strip() for p in formatted.split(",") if p.strip()]
    if len(parts) <= 2:
        return formatted

    target_districts = set()
    if district_hint:
        target_districts.add(_norm_text(district_hint))
        hint_clean = re.sub(r"^(?:quan|huyen|thi xa|tx|thanh pho|tp)\s+", "", _norm_text(district_hint)).strip()
        if hint_clean:
            target_districts.add(hint_clean)

    filtered_parts: list[str] = []
    for i, part in enumerate(parts):
        is_second_to_last = (i == len(parts) - 2)
        part_norm = _norm_text(part)
        part_clean = re.sub(r"^(?:quan|huyen|thi xa|tx|thanh pho|tp)\s+", "", part_norm).strip()

        has_district_prefix = bool(
            re.match(r"^(?:quận|huyện|thị xã|tx)\s+", part, re.IGNORECASE)
        )

        should_remove = False
        if has_district_prefix and (is_second_to_last or len(parts) >= 4):
            should_remove = True
        elif is_second_to_last:
            if target_districts and (part_norm in target_districts or part_clean in target_districts):
                should_remove = True
            elif part_clean in COMMON_PRE_MERGER_DISTRICTS:
                should_remove = True

        if not should_remove:
            filtered_parts.append(part)

    result = ", ".join(filtered_parts)
    tokens = [t.strip() for t in result.split(",")]
    deduped = []
    for token in tokens:
        if not deduped or _norm_text(token) != _norm_text(deduped[-1]):
            deduped.append(token)
    return ", ".join(deduped)


def normalize_to_post_merger(
    formatted: str | None,
    components: dict[str, Any] | None,
) -> tuple[str | None, dict[str, Any]]:
    """Convert any address format (pre-merger 3-level or post-merger 2-level) to post-merger.
    
    1. If components has district, store in _legacy_district and set district to None.
    2. components["province_city"] is normalized if from a merged province.
    3. formatted string is stripped of district tokens.
    """
    comp = dict(components or {})
    district_hint = comp.get("district")
    if "district" in comp and comp["district"] is not None:
        comp["_legacy_district"] = comp["district"]
        comp["district"] = None

    if comp.get("province_city"):
        key = _norm_text(comp["province_city"])
        key = re.sub(r"^(?:thanh pho|tinh|tp)\s+", "", key).strip()
        if key in PROVINCE_MERGER_MAP:
            comp["province_city"] = PROVINCE_MERGER_MAP[key]

    new_formatted = strip_district_from_formatted(formatted, district_hint) if formatted else formatted

    return new_formatted, comp


def province_key(value: str | None) -> str:
    """Accent-free province key; pure so configuration validation can use it."""
    from src.db.in_memory_cache import normalize_geo_key
    value = normalize_province_name(value) or ""
    key = re.sub(r"[^a-z0-9 ]", " ", normalize_geo_key(value))
    key = re.sub(r"^(?:thanh pho|tinh|tp)\s+", "", " ".join(key.split()))
    return {"hn": "ha noi", "hcm": "ho chi minh", "tphcm": "ho chi minh"}.get(key, key)


def parse_service_area(value: str | None) -> tuple[set[str], list[str]]:
    """(valid province keys, unknown names) of a comma-separated SERVICE_AREA_PROVINCES value."""
    valid, unknown = set(), []
    for name in str(value or "").split(","):
        if name.strip():
            key = province_key(name)
            (valid.add(key) if key in POST_MERGER_PROVINCES else unknown.append(name.strip()))
    return valid, unknown
