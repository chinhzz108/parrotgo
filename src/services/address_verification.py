"""Evidence checks between what the customer said and provider candidates.

Provider order stays the tie-breaker, never the only evidence. Scores here are
token-overlap heuristics for ordering and conflict detection; they are not
probabilities and must not be presented or tuned as such. Thresholds live in
settings (ADDRESS_NAME_MATCH_MIN, ADDRESS_AMBIGUITY_MARGIN) and are tuned on
development cases only.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from src.config import settings

# Generic place types. Matched on whole leading tokens (Vietnamese) or trailing tokens (English names).
CATEGORIES = {
    "hospital": ("benh vien", "bv", "hospital"),
    "clinic": ("phong kham", "clinic"),
    "pharmacy": ("nha thuoc", "hieu thuoc", "pharmacy"),
    "station": ("ga", "ben xe", "station"),
    "airport": ("san bay", "cang hang khong", "airport"),
    "school": ("dai hoc", "truong", "hoc vien", "cao dang", "university", "school"),
    "hotel": ("khach san", "nha nghi", "hotel"),
    "restaurant": ("nha hang", "quan an", "restaurant"),
    "shop": ("tiem", "cua hang", "shop", "store"),
    "museum": ("bao tang", "museum"),
    "park": ("cong vien", "park"),
    "market": ("cho",),
}
_GENERIC = {"so", "nha", "duong", "pho", "ngo", "ngach", "hem", "kiet", "phuong", "xa", "quan", "huyen", "thi", "tran",
            "thanh", "tinh", "tp", "o", "tai", "gan", "doi", "dien", "ben", "canh", "cong", "sanh", "loi", "vao", "tang",
            "toa", "cua", "cho", "toi", "em", "minh", "di", "den", "don", "va", "co", "so"}
_GATE = re.compile(r"\b((?:cổng|cong|sảnh|sanh|lối vào|loi vao|cửa|cua)\s+[^,;]{1,40}?)(?=\s+(?:bệnh viện|benh vien|sân bay|san bay|nhà ga|nha ga|trường|đại học|ga\b|bến xe)|,|;|$)", re.I)
_HOUSE = re.compile(r"^\s*(?:số\s+nhà\s+|số\s+|so\s+nha\s+|so\s+)?(\d+[a-zA-Z]?(?:/\d+)*)\b")
# Alley levels a customer can name; each (level, number) must be matched as a pair, never as a house number.
_ALLEY = re.compile(r"(?<!\w)(ngõ|ngo|ngách|ngach|hẻm|hem|kiệt|kiet)\s+(\d+[a-zA-Z]?(?:/\d+)*)", re.I)
_ALLEY_LEVEL = {"ngo": "ngo", "ngach": "ngach", "hem": "hem", "kiet": "hem"}
_STREET = re.compile(r"(?<!\w)(?:đường|duong|phố|pho)\s+([^,]+)", re.I)
_ONE_WORD_CITIES = {"hue", "hcm", "tphcm"}
# Descriptor words that may sit inside an official name without making it a different place.
_DESCRIPTORS = {"quoc", "te", "trung", "uong", "da", "khoa", "quan", "doi", "nhan", "dan", "thanh", "pho", "tinh",
                "hanh", "khach", "lien", "hop", "chinh", "co", "so", "phia", "bac", "nam", "dong", "tay", "moi", "cu"}


def norm(text: Any) -> str:
    text = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9/]+", " ", text).split())


def category(name: Any) -> str | None:
    key = norm(name)
    for label, words in CATEGORIES.items():
        for word in words:
            if key == word or key.startswith(word + " ") or (word.isascii() and key.endswith(" " + word) and word in {"hospital", "station", "airport", "university", "school", "hotel", "restaurant", "museum", "park", "pharmacy", "clinic", "shop", "store"}):
                return label
    return None


def house_number(text: Any) -> str | None:
    match = _HOUSE.match(str(text or ""))
    return match.group(1).lower() if match else None


def alleys(text: Any) -> set[tuple[str, str]]:
    """(level, number) pairs: 'ngách 12 ngõ 68' -> {('ngach', '12'), ('ngo', '68')}."""
    return {(_ALLEY_LEVEL[norm(level)], number.lower()) for level, number in _ALLEY.findall(str(text or ""))}


def street_name(text: Any) -> str | None:
    match = _STREET.search(str(text or ""))
    return match.group(1).strip(" ,;") if match else None


def _marks(word: str) -> tuple[str, ...]:
    """Diacritics of a word regardless of where they sit (hoà == hòa, nhàn != nhân)."""
    return tuple(sorted(ch for ch in unicodedata.normalize("NFD", word) if unicodedata.category(ch) == "Mn")) + \
        (("đ",) if "đ" in word else ())


def accent_conflicts(query_text: Any, candidate_text: Any) -> set[str]:
    """Words the customer spelled with diacritics that the candidate spells with different diacritics.

    Accent-free input still matches (STT/typing without accents); only two accented spellings that differ
    are a conflict, because in Vietnamese they are different words (Tồn != Tôn, Nhàn != Nhân).
    """
    def words(text):
        return [(norm(w), w) for w in re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", str(text or "").lower()))]
    candidate: dict[str, set[tuple[str, ...]]] = {}
    for key, word in words(candidate_text):
        candidate.setdefault(key, set()).add(_marks(word))
    conflicts = set()
    for key, word in words(query_text):
        marks = _marks(word)
        if not marks or key not in candidate or key in _GENERIC:
            continue
        accented = {m for m in candidate[key] if m}
        if accented and marks not in candidate[key]:
            conflicts.add(key)
    return conflicts


def _ordered_tokens(text: Any) -> list[str]:
    return [t for t in norm(text).split() if t not in _GENERIC and not t[0].isdigit()]


# CONV-01: developer prefixes that name the SAME development ("Vinhomes Times City" for "Times City"). Deliberately
# narrow: mall/centre brands (Vincom Mega Mall, Vincom Center, Aeon Mall, Lotte Mart) name a different place inside or
# beside a development and stay child entities, so a mall is never confirmed for a residential area or vice versa.
SAME_PLACE_PREFIXES = frozenset({"vinhomes"})


def is_child_entity(query: str, candidate: dict[str, Any]) -> bool:
    """Candidate is something inside/attached to the requested place ('Lotte Mart … Center' for 'Lotte Center',
    'Pedro Vincom Center Bà Triệu' for 'Vincom Center Bà Triệu'): all requested words are present, but extra
    name words come before or between them. Extra words after the request (a branch name) are allowed."""
    place = _ADMIN_TAIL.split(query, maxsplit=1)
    requested = list(dict.fromkeys(_ordered_tokens(place[0])))
    if not requested:
        return False
    location = set(norm(place[1] if len(place) > 1 else "").split())
    comp = candidate.get("components") or {}
    location |= set(norm(" ".join(str(comp.get(k) or "") for k in ("ward", "province_city", "street", "district"))).split())
    location |= set(norm(str(candidate.get("formatted") or "").split(",", 1)[1] if "," in str(candidate.get("formatted") or "") else "").split())
    tokens = [t for t in _ordered_tokens(_candidate_name(candidate)) if t in requested or t not in location]
    if not set(requested) <= set(tokens):
        return False
    first, last = min(tokens.index(t) for t in requested), max(tokens.index(t) for t in requested)
    lead = [t for t in tokens[:first] if t not in requested]
    if lead and " ".join(lead) not in SAME_PLACE_PREFIXES:
        return True                       # a different name in front: "Pedro Vincom…", "Nhà thuốc Bệnh viện…"
    # Words between the requested ones: common descriptors ("Sân bay Quốc tế Nội Bài") keep the same place;
    # anything else ("Lotte Mart … Center") names a different, contained place.
    return any(t not in requested and t not in _DESCRIPTORS for t in tokens[first:last])


def city_is_street_word(raw: str) -> bool:
    """'đường Nguyễn Huệ' ends with a one-word city name (Huế) that is part of the street name, not a stated city."""
    from src.db.in_memory_cache import normalize_geo_key
    key = normalize_geo_key(raw).strip(" ,.;")
    words = key.split()
    if len(words) < 2 or words[-1] not in _ONE_WORD_CITIES:
        return False
    prefix = key[: -len(words[-1])].rstrip()
    return not (prefix.endswith(",") or re.search(r"(?:^|\s)(?:tinh|thanh pho|tp)\.?$", prefix))


def gate_phrase(raw: str) -> str | None:
    match = _GATE.search(raw or "")
    return match.group(1).strip(" ,;") if match else None


def _distinct_tokens(text: Any) -> set[str]:
    key = norm(text)
    cat = category(text)
    if cat:
        for word in CATEGORIES[cat]:
            if key.startswith(word + " ") or key == word:
                key = key[len(word):]
                break
            if key.endswith(" " + word):
                key = key[: -len(word)]
                break
    return {t for t in key.split() if t not in _GENERIC and not t[0].isdigit()}


def parse_address(raw: str) -> dict[str, Any]:
    """Customer-provided parts; never written back over the raw text or booking detail."""
    alley = re.search(r"\b(?:ngõ|ngo)\s+(\d+[\w/]*)", raw or "", re.I)
    lane = re.search(r"\b(?:ngách|ngach|hẻm|hem)\s+(\d+[\w/]*)", raw or "", re.I)
    return {"raw": raw, "house_number": house_number(raw), "alley": alley.group(1) if alley else None,
            "lane": lane.group(1) if lane else None, "gate": gate_phrase(raw), "category": category(raw)}


def search_queries(raw: str, simplified: str) -> list[str]:
    """Most specific first; the simplified street/POI query is only a fallback."""
    if not settings.ADDRESS_VERIFICATION_ENABLED:
        return [simplified]
    gate = gate_phrase(raw)
    place_only = " ".join(raw.replace(gate, " ").split()).strip(" ,;") if gate else None
    return list(dict.fromkeys(q for q in (raw.strip(" ,;"), place_only, simplified) if q))


def _candidate_name(candidate: dict[str, Any]) -> str:
    return str(candidate.get("name") or str(candidate.get("formatted") or "").split(",")[0])


def _candidate_number(candidate: dict[str, Any]) -> str | None:
    comp = candidate.get("components") or {}
    value = comp.get("detail") or comp.get("house_number") or candidate.get("hs_num") or house_number(_candidate_name(candidate))
    return str(value).lower() if value else None


@dataclass
class Assessment:
    candidate: dict[str, Any]
    compatible: bool
    score: float
    reasons: list[str] = field(default_factory=list)
    house_number_verified: bool | None = None
    alley_verified: bool | None = None


_ADMIN_TAIL = re.compile(r",|\s+(?:phường|xã|quận|huyện|thị trấn|tỉnh|thành phố|tp\.?)\s+", re.I)


def assess(query: str, candidate: dict[str, Any]) -> Assessment:
    # Only the place part identifies the place; an administrative tail is location evidence.
    q_tokens = _distinct_tokens(_ADMIN_TAIL.split(query, maxsplit=1)[0])
    tail = _distinct_tokens(query) - q_tokens
    name = _candidate_name(candidate)
    name_tokens = _distinct_tokens(name) | set(norm(name).split())
    address_tokens = set(norm(candidate.get("formatted") or candidate.get("display") or "").split()) | \
        set(norm(" ".join(str(v) for v in (candidate.get("components") or {}).values() if v)).split())
    reasons = []
    name_hits = len(q_tokens & name_tokens)
    name_cov = name_hits / len(q_tokens) if q_tokens else 1.0
    evidence = (q_tokens - name_tokens) | tail
    extra = len(evidence & address_tokens) / (len(q_tokens) + len(tail)) if q_tokens or tail else 0.0
    compatible = name_cov >= settings.ADDRESS_NAME_MATCH_MIN
    if not compatible:
        reasons.append("name_mismatch")
    q_cat, c_cat = category(query), category(name)
    if q_cat and c_cat and q_cat != c_cat:
        compatible = False
        reasons.append("category_conflict")
    q_num, c_num = house_number(query), _candidate_number(candidate)
    verified = None
    if q_num:
        verified = bool(c_num and c_num == q_num)
        if c_num and c_num != q_num:
            compatible = False
            reasons.append("house_number_conflict")
    place_part = _ADMIN_TAIL.split(query, maxsplit=1)[0]
    # Similarity never overrides a spelling conflict or a different street.
    if accent_conflicts(place_part, name) & q_tokens:
        compatible = False
        reasons.append("accent_conflict")
    q_street, c_street = street_name(place_part), comp_street(candidate)
    if q_street and c_street:
        qs, cs = _distinct_tokens(q_street), _distinct_tokens(c_street)
        if qs and cs and not qs & cs:
            compatible = False
            reasons.append("street_conflict")
    if is_child_entity(query, candidate):
        compatible = False
        reasons.append("child_entity")
    q_alleys = alleys(query)
    alley_ok = None
    if q_alleys:
        c_alleys = alleys(f"{name} {str(candidate.get('formatted') or '').split(',')[0]}")
        alley_ok = q_alleys <= c_alleys
        if not q_num and c_num and not c_alleys and c_num in {n for _, n in q_alleys}:
            # 'hẻm 5 ngách 12' answered by '12 Phố …': an alley number read as a street house number.
            compatible = False
            reasons.append("alley_as_house_number")
    return Assessment(candidate, compatible, name_cov + extra, reasons, verified, alley_ok)


def comp_street(candidate: dict[str, Any]) -> str | None:
    return (candidate.get("components") or {}).get("street") or street_name(_candidate_name(candidate))


FATAL_AT_RESULT = {"house_number_conflict", "street_conflict", "alley_as_house_number"}


_MALL = ("mega mall", "trung tam thuong mai", "mall", "plaza", "vincom")
_RESIDENTIAL = ("vinhomes", "khu do thi", "kdt", "khu chung cu", "chung cu")


def _venue_kind(text: Any) -> str | None:
    key = " " + norm(text) + " "
    if any(" " + word + " " in key for word in _MALL):
        return "mall"
    if any(" " + word + " " in key for word in _RESIDENTIAL):
        return "residential"
    return None


def venue_conflict(raw: str, returned: Any) -> bool:
    """CONV-01: a shopping mall and a residential development sharing a name ('Ocean Park') are different places."""
    asked, found = _venue_kind(raw), _venue_kind(returned)
    return bool(asked and found and asked != found)


def verify_result(raw: str, result: dict[str, Any]) -> dict[str, Any]:
    """Final check of a provider result against what the customer said (raw), not the query that found it.

    Uses provider fields only; never the readback composed from the customer's words. Name/category similarity
    was judged when the candidate was selected; here only hard conflicts and missing evidence count.
    """
    view = {"name": result.get("name"), "formatted": result.get("formatted"), "components": result.get("components") or {},
            "hs_num": result.get("hs_num")}
    a = assess(raw, view)
    requested_house, requested_alleys = house_number(raw), sorted(alleys(raw))
    record = {"house_number": requested_house, "house_number_verified": a.house_number_verified,
              "alleys": [f"{level} {number}" for level, number in requested_alleys], "alley_verified": a.alley_verified,
              "returned_entity": _candidate_name(view) or None}
    fatal = sorted(FATAL_AT_RESULT & set(a.reasons))
    if fatal:
        return {**record, "verification": "rejected", "reason": fatal[0]}
    if "child_entity" in a.reasons or venue_conflict(raw, _candidate_name(view)):
        return {**record, "verification": "unverified", "reason": "entity"}
    if requested_house and a.house_number_verified is not True:
        return {**record, "verification": "unverified", "reason": "house_number"}
    if requested_alleys and not a.alley_verified:
        return {**record, "verification": "unverified", "reason": "alley"}
    return {**record, "verification": "verified", "reason": None}


@dataclass
class Verdict:
    kind: str                       # select | distinguish | none
    selected: dict[str, Any] | None = None
    candidates: list[dict[str, Any]] = field(default_factory=list)
    house_number_verified: bool | None = None
    rejected: list[dict[str, Any]] = field(default_factory=list)


def decide(query: str, candidates: list[dict[str, Any]]) -> Verdict:
    """Select one only when evidence separates it; otherwise ask, or report no compatible place."""
    graded = [assess(query, c) for c in candidates]
    rejected = [{"name": _candidate_name(a.candidate), "reasons": a.reasons} for a in graded if not a.compatible]
    compatible = sorted((a for a in graded if a.compatible), key=lambda a: -a.score)  # stable: provider order breaks ties
    if not compatible:
        return Verdict("none", rejected=rejected)
    if len(compatible) > 1 and compatible[0].score - compatible[1].score < settings.ADDRESS_AMBIGUITY_MARGIN:
        return Verdict("distinguish", candidates=[a.candidate for a in compatible[:3]], rejected=rejected)
    best = compatible[0]
    return Verdict("select", selected=best.candidate, house_number_verified=best.house_number_verified, rejected=rejected)
