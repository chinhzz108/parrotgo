"""Local NLU patterns and context-aware address rules."""

import re
from typing import Any, Dict, List, Optional

from src.core.state import ExtractedSlotUpdate, Intent
from src.core.time_utils import NUMBER_TOKEN

QUESTION_PHRASES = (
    "bao nhiêu",
    "giá",
    "bao xa",
    "bao lâu",
    "mấy cây",
    "mấy km",
    "mấy phút",
    "khoảng cách",
    "chở chó",
    "thú cưng",
    "hành lý",
    "đi đâu",
    "đến đâu",
    "đón ở đâu",
    "xe gì",
    "thời tiết",
    "trời mưa",
    "có mưa",
    "nắng không",
    "thanh toán",
    "trả tiền",
    "phụ phí",
    "trẻ em",
    "ghế trẻ",
    "thông tin chuyến",
    "đón lúc mấy",
    "giờ đón",
    "nghĩa là gì",
    "thông tin gì",
    "cần cung cấp",
    "làm sao",
    "như thế nào",
    "ở đâu",
    "ở chỗ nào",
    "nằm ở đâu",
    "nằm tại đâu",
    "nằm ở chỗ nào",
    "địa chỉ ở đâu",
)


VEHICLE_PATTERN = re.compile(
    r"\b(bảy chỗ|7 chỗ|xe gia đình|bốn chỗ|4 chỗ|xe con|xe máy|xe ôm|hai bánh)\b",
    re.IGNORECASE,
)


PICKUP_PATTERN = r"\b(?:(?:điểm đón)\s*(?:là|:)\s*|đón(?:\s+(?:tôi|mình|em|anh|chị|bác|cháu|con|ông|bà|cô|chú))?(?:\s+(?:ở|tại))?|(?:tôi|mình|em|anh|chị|bác|cháu|con|ông|bà|cô|chú)\s+(?:đang\s+)?ở|đang ở|ở|tại)\s+"


DESTINATION_PATTERN = r"\b(?:(?:điểm đến)\s*(?:là|:)\s*|cho\s+(?:tôi|mình|em)\s+đi(?:\s+đến)?|cho đi|đi đến|sang|đến|tới|về|ra|đi)\s+"


TIME_PATTERN = re.compile(
    rf"\b(?:đi ngay|đón ngay|ngay bây giờ|bây giờ|sau\s+{NUMBER_TOKEN}\s+(?:phút|tiếng|giờ)|"
    rf"{NUMBER_TOKEN}\s+(?:phút|tiếng|giờ)\s+nữa|nửa\s+(?:tiếng|giờ)|"
    rf"\d{{1,2}}:\d{{2}}|\d{{1,2}}h\d{{1,2}}\b|{NUMBER_TOKEN}\s*(?:giờ|h)\b|"
    r"(?:mai|ngày kia|hôm nay|ngày\s+\d{1,2}[/.-]\d{1,2})\b)",
    re.IGNORECASE,
)


def _has_question(text: str) -> bool:
    return (
        text.endswith("?")
        or any(k in text for k in QUESTION_PHRASES)
        or bool(
            re.search(
                r"\b(?:được không|có .+ không|mấy giờ|khi nào|ở đâu|ở chỗ nào|nằm ở đâu|nằm tại đâu|là đâu|loại xe nào|xe nào|mấy người|sức chứa)\b",
                text,
            )
        )
    )


def is_booking_guidance_question(text: str) -> bool:
    """Feature/how-to questions are not an instruction to alter a booking."""
    low = text.lower().strip()
    if not _has_question(low):
        return False
    how_or_capability = re.search(
        r"\b(?:làm sao|như thế nào|có thể|có được|được không|phí|mất tiền)\b", low
    )
    feature = re.search(
        r"\b(?:hẹn|giờ đón|ghé|điểm dừng|thay|đổi|bỏ|xóa|hủy|đặt xe|điểm đến|điểm đón)\b",
        low,
    )
    concrete_request = re.search(
        r"\b(?:đón(?:\s+tôi)?\s+(?:ở|tại)|tôi\s+(?:đang\s+)?ở|cho\s+(?:tôi|mình|em)\s+đi|đổi\s+sang\s+xe|(?:điểm đến|điểm đón)\s*(?:là|:)|từ\s+.+\s+(?:đến|sang))\b",
        low,
    )
    return bool(how_or_capability and feature and not concrete_request)


def _result(
    intents: List[Intent],
    updates: List[ExtractedSlotUpdate],
    addressed: List[str],
    response: Optional[str] = None,
) -> Dict[str, Any]:
    unique_intents = list(dict.fromkeys(intents)) or (
        ["provide_info"] if updates else ["unclear"]
    )
    return {
        "intents": unique_intents,
        "primary_intent": unique_intents[0],
        "extracted_slots": updates,
        "addressed_slots": list(dict.fromkeys(addressed)),
        "clarification_response": response,
        "confidence": 0.95,
    }


def _address_value(segment: str) -> str:
    """Trim booking clauses without changing the customer's street/POI spelling."""
    stop = re.search(
        r"(?:[,;.]\s*)?\b(?:bằng\s+(?:xe|ô tô)|(?:đi\s+)?xe\s+(?:bốn|bảy|4|7|máy|con|gia đình)|"
        r"(?:đi\s+)?(?:ô tô\s+)?(?:bốn|bảy|4|7)\s+chỗ|\d+\s+(?:người|khách)|"
        r"(?:đón|đi)\s+ngay|bây giờ|sau\s+\d+\s+phút|"
        r"(?:vào|lúc)\s+(?:\d|mai|ngày)|(?:ngày\s+)?mai\b|"
        rf"{NUMBER_TOKEN}\s*(?:giờ|h)\b|"
        r"\d{1,2}:\d{2}|\d{1,2}h\d{1,2}\b|(?:rồi\s+|sau đó\s+)?(?:ghé|dừng chân)|ghi chú|lưu ý|giá\s+bao nhiêu|bao xa|bao lâu|mấy\s+(?:km|phút|cây))",
        segment,
        re.IGNORECASE,
    )
    if stop:
        segment = segment[: stop.start()]
    return re.sub(
        r"\s+(?:giúp\s+(?:tôi|em|mình)|nhé|nhá|ạ|thôi|mà|rồi|sau đó)\s*$",
        "",
        segment,
        flags=re.IGNORECASE,
    ).strip(" ,;.")


def _address_metadata(value: str, role: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"operation": "replace", "raw_full": value}
    alley = re.search(r"\bngõ\s+[^,;]+", value, re.IGNORECASE)
    if "ngách" in value.lower() and alley and role == "pickup":
        head = alley.group(0).strip()
        head = head[0].upper() + head[1:]
        detail = value[: alley.start()].strip(" ,;")
        meta.update(
            detail=detail, driver_note=f"Địa chỉ chi tiết khách cung cấp: {value}."
        )
    sub = re.findall(r"\b(?:cột|sảnh|tầng|cổng|tòa)\s+[\w/-]+", value, re.IGNORECASE)
    if sub:
        meta.update(
            sub_poi=" ".join(sub),
            driver_note=f"Khách cung cấp vị trí chi tiết: {' '.join(sub)}.",
        )
    dir_match = re.search(
        r"\b(đối diện|bên cạnh|gần|phía sau|ngay trước)\b", value, re.IGNORECASE
    )
    if dir_match:
        direction = dir_match.group(1).lower()
        meta.update(direction_modifier=direction, driver_note=f"Hướng: {direction}")
    if value.lower() in {"nhà", "nhà tôi", "công ty", "công ty tôi"}:
        meta.update(
            is_crm_alias=True,
            crm_alias_type="home" if "nhà" in value.lower() else "work",
        )
    return meta


def _explicit_address_request(text: str) -> bool:
    """An explicit address role takes precedence over the current clarification focus."""
    return bool(
        re.search(
            r"\b(?:đón(?:\s+(?:tôi|mình|em|anh|chị|bác|cháu|con|ông|bà|cô|chú))?|rước(?:\s+(?:tôi|mình|em))?|"
            r"(?:tôi|mình|em|anh|chị|bác|cháu|con|ông|bà|cô|chú)\s+(?:đang\s+)?ở|đang ở|"
            r"(?:điểm đón|điểm đến)\s*(?:là|:)|cho\s+(?:tôi|mình|em)\s+đi|"
            r"đi đến|đi|đến|tới|sang|về|ra|ghé|dừng)\s+",
            text,
            re.IGNORECASE,
        )
    )


def _candidate_order_is_spoken(context: Dict[str, Any]) -> bool:
    """Only interpret an ordinal when the preceding bot actually offered A/B choices."""
    last = context.get("last_bot_action") or {}
    targets = last.get("target_slots") or []
    if last.get("action_type") != "clarify_address" or len(targets) != 1:
        return False
    slots = context.get("booking_slots") or {}
    target = targets[0]
    if target.startswith("stopovers:"):
        try:
            slot = slots.get("stopovers", [])[int(target.split(":", 1)[1])]["address"]
        except (ValueError, IndexError, KeyError, TypeError):
            return False
    else:
        slot = slots.get(target) or {}
    if len(slot.get("candidates") or []) < 2:
        return False
    for turn in reversed(context.get("recent_dialog_turns") or []):
        if turn.get("role") in {"bot", "assistant"}:
            return bool(
                re.search(r"\bhay\b", str(turn.get("content") or ""), re.IGNORECASE)
            )
    return False


def _focused_address_reply(context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Bare place replies, including 'ở X', belong to the address currently being clarified."""
    last = context.get("last_bot_action") or {}
    targets = last.get("target_slots") or []
    text = re.sub(r"\s+", " ", str(context.get("user_text") or "")).strip()
    low = text.lower()
    from src.services.reply_polarity import polarity, soft_confirm
    if polarity(text) or soft_confirm(text):
        return None                       # CONV-01: an answer or filler is never a bare place reply
    focused_action = (
        last.get("action_type") in {"clarify_address", "confirm_slots"}
        or (last.get("metadata") or {}).get("type") == "support_choice"
    )
    if not focused_action or len(targets) != 1 or len(text) < 2:
        return None
    target = targets[0]
    if target not in {"pickup", "destination"} and not target.startswith("stopovers:"):
        return None
    if _has_question(low) or _explicit_address_request(text):
        return None
    if re.search(
        r"\b(?:không|đừng|hủy|nhân viên|người thật|nói lại|nhắc lại|đọc lại|nói chậm|ghi chú|lưu ý|dặn tài xế)\b",
        low,
    ):
        return None
    if re.fullmatch(
        r"(?:(?:dạ|ừ|vâng)[,\s]+)?(?:đúng(?: rồi)?|chuẩn(?: rồi)?|chính xác|đồng ý|oke|ok|ừ|vâng|phải rồi|được|chào|xin chào|alo)(?:\s+(?:em|ạ|nhé))*[!.]*",
        low,
    ):
        return None
    selection = re.fullmatch(
        r"(?:vị trí|địa điểm|cái|phương án|số)?\s*(1|2|a|b|một|hai)(?:\s*(?:ạ|nhé))?",
        low,
    )
    if selection:
        if not _candidate_order_is_spoken(context):
            return _result(["unclear"], [], [])
        index = 0 if selection.group(1) in {"1", "a", "một"} else 1
        update = {
            "slot_name": target,
            "value": text,
            "source_text": text,
            "metadata": {
                "operation": "augment",
                "candidate_selection": index,
                "raw_full": text,
            },
        }
        return _result(["provide_info"], [update], [target], "detail")
    if (
        VEHICLE_PATTERN.search(text)
        or TIME_PATTERN.search(low)
        or re.search(rf"\b{NUMBER_TOKEN}\s+(?:người|khách|hành khách)\b", low)
    ):
        return None
    value = re.sub(r"^(?:dạ\s+)?(?:ở|tại)\s+", "", text, flags=re.IGNORECASE)
    value = _address_value(value)
    if not value:
        return None
    # A focused question does not make arbitrary speech an address. Ambiguous
    # conversational replies must reach contextual NLU instead of map lookup.
    from src.services.service_area import explicit_province
    address_words = re.search(r'\b(?:số|đường|phố|ngõ|ngách|hẻm|tòa|toà|khu|phường|xã|quận|huyện|sân bay|bệnh viện|bến xe|ga|cổng|trường|chợ|khách sạn|công viên|vincom|aeon|times city|royal city)\b', value, re.I)
    proper_name = re.search(r'\b[A-ZĐÀ-Ỹ][\w]+\s+[A-ZĐÀ-Ỹ][\w]+', value)
    if not (address_words or proper_name or explicit_province(value) or re.search(r'\d', value)):
        return None
    metadata = {
        "operation": "augment",
        "action": "disambiguation_resolve",
        "raw_full": text,
    }
    updates = []
    kind = (last.get("metadata") or {}).get("type")
    if kind == 'out_of_area':
        metadata['operation'] = 'replace'
    if kind == "city":
        value = re.sub(
            r"^(?:thành phố|tỉnh|tp\.?)\s+", "", value, flags=re.IGNORECASE
        ).strip()
        metadata.update(component_type="city", address_city=value)
    elif kind in {"mega_poi_gate", "pickup_detail"}:
        dir_m = re.search(r"\b(đối diện|bên cạnh|gần|phía sau|ngay trước)\b", low)
        if dir_m:
            metadata.update(
                direction_modifier=dir_m.group(1).lower(),
                sub_poi=value,
                driver_note=f"Hướng: {dir_m.group(1).lower()}",
            )
        else:
            metadata.update(
                sub_poi=value, driver_note=f"Khách cung cấp vị trí chi tiết: {value}."
            )
    updates.append(
        {"slot_name": target, "value": value, "source_text": text, "metadata": metadata}
    )
    return _result(["provide_info"], updates, [target], "detail")
