"""Deterministic offline parser."""

import re
from typing import Any, Dict, List, Optional

from src.core.state import ExtractedSlotUpdate, Intent
from src.services.address_dialogue import _names_other_slot
from src.services.nlu.rules import (
    DESTINATION_PATTERN,
    PICKUP_PATTERN,
    TIME_PATTERN,
    VEHICLE_PATTERN,
    _address_metadata,
    _address_value,
    _explicit_address_request,
    _focused_address_reply,
    _has_question,
    _result,
    is_booking_guidance_question,
)


# "chiều nay", "sáng mai": a time of day without an hour, held for clarification by the reducer (PR-09C).
DAY_PART = re.compile(r"\b(?:sáng|trưa|chiều|tối|đêm)\s+(?:nay|mai)\b", re.IGNORECASE)


def mock_extract(context: Dict[str, Any]) -> Dict[str, Any]:
    """Parse all explicit clauses once; never discard a polite booking request."""
    from src.services.utterance import clauses, question_clauses, request_text, conversation_control, polite_request, NEGATIVE_VEHICLE
    text = str(context.get('user_text') or '').strip()
    control = conversation_control(text)
    if control and not control['remaining']:
        result = _result(['repeat_request'], [], [])
        result.update(conversation_control=control, questions=[])
        return result
    if control:
        text = control['remaining']
    if NEGATIVE_VEHICLE.fullmatch(text):
        result = _result(['chit_chat'], [], [])
        result.update(suggestion_resolution='reject', suggestion_polarity=None)
        return result
    from src.services.booking_suggestions import interpret_suggestion_reply
    suggested = interpret_suggestion_reply({**context, 'user_text': text})
    if suggested is not None:
        return suggested
    parts = clauses(text, join_routes=True)
    questions = question_clauses(text)
    if len(parts) == 1 and not polite_request(text):
        result = _mock_extract_one({**context, 'user_text':text})
    else:
        results = [_mock_extract_one({**context, 'user_text':request_text(part), 'last_bot_action':
                   context.get('last_bot_action') if len(parts) == 1 else {}})
                   for part in parts if part not in questions]
        intents = [i for r in results for i in r['intents'] if i != 'unclear']
        updates = [u for r in results for u in r['extracted_slots']]
        if questions:
            intents.append('ask_question')
        result = _result(intents, updates, [target for item in results for target in item['addressed_slots']])
    if questions:
        result['intents'] = list(dict.fromkeys(result['intents'] + ['ask_question']))
    result['questions'] = questions
    if control:
        result['conversation_control'] = control
    return result


def _mock_extract_one(context: Dict[str, Any]) -> Dict[str, Any]:
    """Conservative deterministic parser for explicit offline demonstrations/tests."""
    text = re.sub(r"\s+", " ", str(context.get("user_text") or "")).strip()
    from src.services.booking_suggestions import interpret_suggestion_reply
    from src.services.vehicle_advice import pure_information_question
    suggested = interpret_suggestion_reply(context)
    if suggested is not None:
        return suggested
    if pure_information_question(text):
        return _result(["ask_question"], [], [])
    low = text.lower()
    explicit_confirmation = re.fullmatch(r'(?:(?:dạ|ừ|vâng)[,\s]+)?(điểm đón|điểm đến|địa chỉ|chuyến)(?:\s+(?:này|đó))?\s+(đúng(?: rồi)?|không đúng|sai rồi|xác nhận|đồng ý)[.!]*', low)
    if explicit_confirmation:
        target = 'pickup' if explicit_confirmation[1] == 'điểm đón' else 'destination' if explicit_confirmation[1] == 'điểm đến' else None
        intent = 'deny' if explicit_confirmation[2] in {'không đúng','sai rồi'} else 'confirm'
        return _result([intent], [], [target] if target else [])
    replacement = re.search(r"đổi\s+(điểm đón|điểm đến)\s+(?:sang|thành)\s+(.+)", text, re.I)
    if replacement:
        target = 'pickup' if replacement[1].lower() == 'điểm đón' else 'destination'
        value = _address_value(replacement[2])
        return _result(['change_info', 'provide_info'], [{'slot_name':target, 'value':value, 'source_text':value,
                        'metadata':_address_metadata(value,target)}], [target])
    last = context.get("last_bot_action") or {}
    last_type = last.get("action_type")
    targets = last.get("target_slots") or []
    updates: List[ExtractedSlotUpdate] = []
    intents: List[Intent] = []
    addressed: List[str] = []
    response: Optional[str] = None

    def add(
        name: str, value: Any, source: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        updates.append(
            {
                "slot_name": name,
                "value": value,
                "source_text": source,
                "metadata": metadata or {"operation": "replace"},
            }
        )
        addressed.append(name)
        if "provide_info" not in intents:
            intents.append("provide_info")

    if is_booking_guidance_question(low):
        return _result(["ask_question"], [], [])

    cancel_negative = bool(
        re.search(r"\b(?:không(?:\s+cần)?|đừng|thôi đừng)\s+hủy", low)
    )
    cancel_positive = bool(
        re.search(
            r"\b(?:hủy(?:\s+đặt)?\s+xe|hủy\s+(?:yêu cầu|đơn)(?:\s+đặt\s+xe)?|hủy\s+chuyến|hủy\s+(?:giúp|cho)\s+(?:tôi|em|mình)|không đi nữa|thôi không đặt)\b",
            low,
        )
    )
    if cancel_negative:
        return _result(["deny"], [], [])
    if cancel_positive:
        return _result(
            ["confirm" if last_type == "confirm_cancel" else "cancel"], [], []
        )
    if re.search(
        r"\b(?:người thật|tổng đài viên|nhân viên|gặp trực tiếp)\b", low
    ) and not re.search(
        r"\b(?:không(?: cần)?|đừng)\s+(?:gặp\s+)?(?:người thật|nhân viên)", low
    ):
        return _result(["request_operator"], [], [])

    # "nhỉ" ends a tag question ("Hôm nay trời đẹp nhỉ"); a question never fills a slot below (PR-09C).
    question = _has_question(low) or bool(re.search(r"\bnhỉ\s*[?.!]*$", low))
    if question:
        intents.append("ask_question")
    if any(
        k in low for k in ["nhắc lại", "đọc lại", "nói lại giúp em", "nghe không rõ", "nghe lại"]
    ):
        intents.append("repeat_request")
    if re.fullmatch(
        r"(?:xin\s+)?chào(?:\s+(?:em|bạn|anh|chị))?[!.]*|alo[!.]*|em ơi[!.]*", low
    ):
        return _result(["chit_chat"], [], [])

    deny = (
        bool(
            re.search(
                r"^(?:dạ\s+)?(?:không\b|sai rồi|nhầm rồi)|\b(?:không phải|sai rồi|nhầm rồi)\b",
                low,
            )
        )
        and not question
    )
    from src.services.reply_polarity import polarity
    confirm = polarity(text) == 'confirm'
    if deny:
        intents.append("deny")
    elif confirm:
        return _result(["confirm"], [], [])

    focused = _focused_address_reply(context)
    if focused is not None:
        return focused

    if (
        last_type == "clarify_address"
        and not question
        and not _explicit_address_request(text)
    ):
        if any(
            k in low
            for k in [
                "không biết",
                "không nhớ",
                "chỗ nào cũng được",
                "cứ đến cổng chính",
            ]
        ):
            return _result(intents or ["provide_info"], [], targets, "unknown")
        if any(
            k in low
            for k in ["không phải nơi đó", "không phải cả hai", "đều không đúng"]
        ):
            return _result(["deny"], [], targets, "reject_candidates")
        response = "detail"

    # A pure state/FAQ query must never overwrite existing booking fields.
    explicit_booking = bool(
        re.search(
            r"\b(?:đón(?:\s+tôi)?\s+(?:ở|tại)|tôi\s+(?:đang\s+)?ở|cho\s+(?:tôi|mình|em)\s+đi|muốn\s+(?:đi|đổi|xe|hẹn|đón)|ghi chú|lưu ý|dặn tài xế|đổi\s+(?:sang|thành)|(?:đổi|sửa|thay)\s+(?:giờ đón|thời gian đón)\s+(?:sang|thành)|từ\s+.+\s+(?:đến|sang))\b",
            low,
        )
    )
    if question and not explicit_booking:
        return _result(intents, [], [], response)

    vehicles = []
    previous_end = 0
    for match in VEHICLE_PATTERN.finditer(text):
        prefix = low[max(previous_end, match.start() - 35) : match.start()]
        prefix = re.split(r"[,;]|\b(?:à thôi|nhưng|mà)\b", prefix)[-1]
        previous_end = match.end()
        if re.search(
            r"\b(?:không|đừng)(?:\s+(?:cần|lấy|đi|muốn|chọn|đặt|đổi(?:\s+sang)?))*\s*(?:xe\s*)?$", prefix
        ):
            continue
        # "xe bảy chỗ chở mấy người" asks about a vehicle; it does not request one (PR-09C).
        if re.match(r"\s*(?:chở|ngồi|có)?\s*(?:được\s+)?(?:mấy|bao nhiêu)\b|\s*(?:có\s+)?sức chứa\b",
                    low[match.end():].split(",")[0]):
            continue
        token = match.group(0).lower()
        code = (
            "oto_7_cho"
            if token in {"bảy chỗ", "7 chỗ", "xe gia đình"}
            else "oto_4_cho"
            if token in {"bốn chỗ", "4 chỗ", "xe con"}
            else "xe_may"
        )
        vehicles.append((match, code))
    if vehicles:
        match, code = vehicles[-1]
        add("vehicle_type", code, match.group(0))
        if len(vehicles) > 1 or re.search(r"\b(?:đổi|à thôi|không cần)\b", low):
            intents.append("change_info")

    passenger = re.search(
        r"\b(\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s*(?:người|khách|hành khách)\b",
        low,
    )
    if passenger and (not question or re.search(r"\bghi nhận\b", low)):
        counts = {
            "một": 1,
            "hai": 2,
            "ba": 3,
            "bốn": 4,
            "năm": 5,
            "sáu": 6,
            "bảy": 7,
            "tám": 8,
            "chín": 9,
            "mười": 10,
        }
        token = passenger.group(1)
        add(
            "passengers",
            int(token) if token.isdigit() else counts[token],
            passenger.group(0),
        )
    if TIME_PATTERN.search(low) or DAY_PART.search(low) or (
        last_type == "ask_slot"
        and targets == ["pickup_time"]
        and not intents
        and not updates
    ):
        match = TIME_PATTERN.search(text)
        value = text
        if match and re.search(r"đi ngay|đón ngay|ngay bây giờ|bây giờ", match[0], re.I):
            value = 'now'
        add("pickup_time", value, text)

    if re.search(
        r"\b(?:bỏ|xóa|không cần)\s+(?:tất cả\s+)?(?:điểm dừng|ghé|dừng chân)", low
    ):
        add("stopovers", [], text, {"operation": "clear"})
    else:
        stop_matches = list(
            re.finditer(
                r"\b(?:ghé(?:\s+qua)?|dừng(?:\s+chân)?\s+(?:ở|tại))\s+(.+?)(?=\s+(?:rồi|sau đó)\b|$)",
                text,
                re.IGNORECASE,
            )
        )
        if stop_matches:
            stops = [_address_value(m.group(1)) for m in stop_matches]
            if all(stops):
                add(
                    "stopovers",
                    stops,
                    text,
                    {
                        "operation": "append"
                        if (context.get("booking_slots") or {}).get("stopovers")
                        or "thêm" in low
                        else "replace"
                    },
                )
    if re.search(
        r"\b(?:ghi chú|lưu ý|dặn tài xế)\s*[:：]?\s*(.+)", text, re.IGNORECASE
    ):
        note = re.search(
            r"\b(?:ghi chú|lưu ý|dặn tài xế)\s*[:：]?\s*(.+)", text, re.IGNORECASE
        )
        add("general_note", note.group(1).strip(), note.group(0))

    # Split semantic clauses with case-insensitive matches, never substring split.
    pair = re.search(
        r"\b(?:từ|đón(?:\s+(?:tôi|mình|em))?(?:\s+(?:ở|tại))?)\s+(.+?)\s+\b(?:sang|đến|tới|đi đến)\s+(.+)",
        text,
        re.IGNORECASE,
    )
    address_found = False
    if pair:
        for name, segment in [
            ("pickup", pair.group(1)),
            ("destination", pair.group(2)),
        ]:
            val = _address_value(segment)
            if val and not re.search(
                r"\b(?:đâu|mấy|bao|ngay|bây giờ)\b", val, re.IGNORECASE
            ):
                add(name, val, val, _address_metadata(val, name))
                address_found = True
    else:
        for name, pattern in [
            ("pickup", PICKUP_PATTERN),
            ("destination", DESTINATION_PATTERN),
        ]:
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                continue
            segment = text[match.end() :]
            # A following explicit semantic marker starts another clause.
            other = re.search(
                DESTINATION_PATTERN if name == "pickup" else PICKUP_PATTERN,
                segment,
                re.IGNORECASE,
            )
            if other:
                segment = segment[: other.start()]
            val = _address_value(segment)
            if (
                val
                and not re.search(
                    r"\b(?:đâu|mấy|bao|ngay|bây giờ|phút nữa)\b", val, re.IGNORECASE
                )
                and not VEHICLE_PATTERN.search(val)
                and not _names_other_slot(val)
            ):
                effective_name = name
                implicit_preposition = match.group(0).strip().lower() in {"ở", "tại"}
                if (
                    name == "pickup"
                    and implicit_preposition
                    and last_type == "clarify_address"
                    and len(targets) == 1
                    and not _explicit_address_request(text)
                ):
                    effective_name = targets[0]
                meta = _address_metadata(val, effective_name)
                if (
                    implicit_preposition
                    and effective_name in targets
                    and last_type == "clarify_address"
                ):
                    meta.update(operation="augment", action="disambiguation_resolve")
                add(effective_name, meta.get("head_alley", val), val, meta)
                address_found = True
    if not address_found and not updates and not intents and targets and len(text) > 1:
        target = targets[0]
        if target in {"pickup", "destination"} or target.startswith("stopovers:"):
            meta = _address_metadata(text, target)
            if last_type == "clarify_address":
                meta["operation"] = "augment"
            add(target, meta.get("head_alley", text), text, meta)
    return _result(intents, updates, addressed, response)
