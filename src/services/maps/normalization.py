"""Spoken address normalization and geographic names."""

import re


def normalize_lookup_key(text: str) -> str:
    """Normalize text for mock matching."""
    from src.db.in_memory_cache import normalize_geo_key

    return normalize_geo_key(text)


GENERIC_BRANDS = {
    "vincom",
    "vincom center",
    "vincom plaza",
    "vincom mega mall",
    "aeon",
    "aeon mall",
    "lotte",
}


CAMPUS_POI_KEYWORDS = {
    "dai hoc",
    "hoc vien",
    "cao dang",
    "truong dai hoc",
    "benh vien",
    "toa an",
    "chi cuc thue",
}


UNIQUE_NATIONAL_POIS = {
    "lang bac": {"city": "Hà Nội", "street": "Hùng Vương"},
    "bao tang phong khong khong quan": {"city": "Hà Nội", "street": "Trường Chinh"},
    "bao tang ho chi minh": {"city": "Hà Nội", "street": "Chùa Một Cột"},
    "bao tang lich su quan su viet nam": {
        "city": "Hà Nội",
        "street": "Đại lộ Thăng Long",
    },
    "ho guom": {"city": "Hà Nội", "street": "Đinh Tiên Hoàng"},
    "dinh doc lap": {"city": "Hồ Chí Minh", "street": "Nam Kỳ Khởi Nghĩa"},
}


def _is_multi_branch_entity(query_text: str) -> bool:
    norm = _text_key(query_text)
    if norm in GENERIC_BRANDS:
        return True
    return any(keyword in norm for keyword in CAMPUS_POI_KEYWORDS)


def preprocess_spoken_address(query: str) -> str:
    """Chuẩn hóa cách đọc khẩu ngữ ngõ/ngách/hẻm thành dạng số chuẩn."""
    text = query.strip()

    # Conservative whole-phrase aliases for common Vietnamese renderings of
    # foreign POI names.  Keep surrounding building/gate/address details.
    spoken_pois = (
        (r"\b(?:ô|âu|o)\s+(?:sừn|sen|xơn|sin)\s+(?:pạt|pắc|pác|park)\b", "Ocean Park"),
        (r"\b(?:xì|sì|sờ)\s+mát\s+(?:xi|si)\s+ti\b", "Smart City"),
        (r"\b(?:e|ê|i|ai)\s+on\s+(?:mon|mo|mall)\b", "Aeon Mall"),
        (r"\blốt\s+te\s+(?:mon|mo|mall)\b", "Lotte Mall"),
        (r"\blăng\s+bác\b", "Lăng Chủ tịch Hồ Chí Minh"),
    )
    for pattern, canonical in spoken_pois:
        text = re.sub(pattern, canonical, text, flags=re.IGNORECASE)

    # 0. Chuẩn hóa tiền tố "số", "nhà số" trước số nhà
    text = re.sub(r"\b(?:nhà\s+)?số\s+(\d+)\b", r"\1", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:nha\s+)?so\s+(\d+)\b", r"\1", text, flags=re.IGNORECASE)

    # 1. Thay thế các từ khẩu ngữ chỉ dấu gạch chéo /
    slash_pattern = (
        r"\b(\d+)\s*(?:trên|tren|xuyệt|xuyet|xẹt|xet|gạch|gach|phần|phan|\/)\s*(\d+)\b"
    )
    text = re.sub(slash_pattern, r"\1/\2", text, flags=re.IGNORECASE)

    # 2. Chuẩn hóa hoán vị: "ngách 51/16" -> "ngách 16 ngõ 51"
    text = re.sub(
        r"\bngách\s+(\d+)/(\d+)\b", r"ngách \2 ngõ \1", text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\bngach\s+(\d+)/(\d+)\b", r"ngach \2 ngo \1", text, flags=re.IGNORECASE
    )
    text = re.sub(r"\bhẻm\s+(\d+)/(\d+)\b", r"hẻm \2 ngõ \1", text, flags=re.IGNORECASE)
    text = re.sub(r"\bhem\s+(\d+)/(\d+)\b", r"hem \2 ngo \1", text, flags=re.IGNORECASE)

    # 3. Chuẩn hóa từ viết tắt "tp.", "q.", "p." (chỉ khi có dấu chấm hoặc đứng độc lập)
    text = re.sub(r"\btp\.\s*|\btp\b\s+", "thành phố ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bq\.\s*|\bq\b\s+", "quận ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bp\.\s*|\bp\b\s+", "phường ", text, flags=re.IGNORECASE)

    return text.strip()


def _text_key(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9/ ]", " ", normalize_lookup_key(text)).split())


def _explicit_city(raw_address: str) -> str | None:
    from src.services.admin_normalizer import normalize_province_name

    key = _text_key(raw_address)
    for suffix, city in [
        ("ho chi minh", "TP. Hồ Chí Minh"),
        ("tphcm", "TP. Hồ Chí Minh"),
        ("hcm", "TP. Hồ Chí Minh"),
        ("sai gon", "TP. Hồ Chí Minh"),
        ("ha noi", "Hà Nội"),
        ("ha tay", "Hà Nội"),
        ("da nang", "Đà Nẵng"),
        ("hai phong", "Hải Phòng"),
        ("can tho", "Cần Thơ"),
        ("quang ninh", "Quảng Ninh"),
        ("vung tau", "TP. Hồ Chí Minh"),
        ("ba ria vung tau", "TP. Hồ Chí Minh"),
        ("binh duong", "TP. Hồ Chí Minh"),
        ("nha trang", "Khánh Hòa"),
        ("khanh hoa", "Khánh Hòa"),
        ("da lat", "Lâm Đồng"),
        ("lam dong", "Lâm Đồng"),
        ("hue", "Thừa Thiên Huế"),
        ("ninh binh", "Ninh Bình"),
        ("bac ninh", "Bắc Ninh"),
        ("bac giang", "Bắc Ninh"),
        ("hai duong", "Hải Phòng"),
        ("hung yen", "Hưng Yên"),
        ("nam dinh", "Ninh Bình"),
        ("ha nam", "Ninh Bình"),
        ("thai binh", "Hưng Yên"),
        ("quang nam", "Đà Nẵng"),
        ("phu quoc", "An Giang"),
    ]:
        if key == suffix or key.endswith(" " + suffix):
            return normalize_province_name(city) or city
    return None


ADMIN_PREFIX = re.compile(
    r"^(?:thanh pho|tp|tinh|quan|huyen|thi xa|tx|phuong|xa|thi tran|duong|pho)\s+",
    re.IGNORECASE,
)


POI_PREFIX = re.compile(
    r"^(?:truong\s+dai\s+hoc|dai\s+hoc|truong\s+cao\s+dang|cao\s+dang|truong\s+tieu\s+hoc|truong\s+thcs|truong\s+thpt|truong\s+mam\s+non|truong|benh\s+vien|bv|khach\s+san|ks|toa\s+nha|chung\s+cu|cho|ben\s+xe|ubnd|cong\s+an)\s+",
    re.IGNORECASE,
)


STREET_SUFFIX = re.compile(
    r"\s+(?:duong|pho|ngo|ngach|hem|kiet)\s+.*$",
    re.IGNORECASE,
)


def _strip_admin_prefix(text: str) -> str:
    cleaned = text.strip()
    while True:
        sub = ADMIN_PREFIX.sub("", cleaned).strip()
        if sub == cleaned:
            break
        cleaned = sub
    return cleaned


def _strip_poi_prefix(text: str) -> str:
    cleaned = text.strip()
    while True:
        sub = POI_PREFIX.sub("", cleaned).strip()
        if sub == cleaned:
            break
        cleaned = sub
    return cleaned


def _poi_core(text: str) -> str:
    cleaned = text.strip()
    if re.match(r"^\d+", cleaned) or re.match(
        r"^(?:so|nha|so nha)\s+\d+", cleaned, re.IGNORECASE
    ):
        return ""
    t = _strip_poi_prefix(STREET_SUFFIX.sub("", cleaned)).strip()
    return t


def _strip_house_prefix(text: str) -> str:
    return re.sub(r"^(?:so\s+nha|so|nha)\s+", "", text.strip(), flags=re.IGNORECASE)


def _normalize_alley_notation(text: str) -> str:
    """Normalize deep alley transpositions: 'ngach 51/16' -> 'ngach 16 ngo 51'."""
    t = re.sub(r"\b(?:ngach|ngo|hem)\s+(\d+)/(\d+)\b", r"ngach \2 ngo \1", text)
    t = re.sub(r"\bngo\s+(\d+)\s+ngach\s+(\d+)\b", r"ngach \2 ngo \1", t)
    return t
