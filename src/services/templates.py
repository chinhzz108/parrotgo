"""Spoken text templates and response rendering for TTS."""

import re
import math
from typing import Any, Dict, Optional
from src.core.state import BotAction, BookingSlots
from src.db.in_memory_cache import normalize_city_key, normalize_geo_key, strip_city_suffix
from src.services.maps.normalization import GENERIC_BRANDS

VEHICLE_DISPLAY = {
    "xe_may": "xe máy",
    "oto_4_cho": "ô tô bốn chỗ",
    "oto_7_cho": "ô tô bảy chỗ",
}

ROLE_DISPLAY = {
    "pickup": "đón",
    "destination": "đến",
    "stopover": "dừng chân",
}

RESPONSE_TEMPLATES = {
    "greeting": "Em chào mình. Xe đón mình ở đâu ạ?",
    "ask_pickup": "Xe đón mình ở đâu ạ?",
    "ask_destination": "Dạ mình muốn đi đến đâu ạ?",
    "ask_vehicle_type": "Mình chọn ô tô bốn chỗ hay bảy chỗ ạ?",
    "ask_pickup_time": "Dạ mình muốn đón vào ngày nào, lúc mấy giờ ạ?",
    "ask_passengers": "Dạ mình đi bao nhiêu người ạ?",
    "clarify_city": "Dạ địa điểm này thuộc tỉnh hoặc thành phố nào ạ?",
    "clarify_ab": "Dạ mình muốn {role_text} tại {area_a} hay {area_b} ạ?",
    "clarify_narrow": "Dạ mình cho em thêm số nhà hoặc mốc dễ tìm gần đó ạ?",
    "clarify_destination": "Dạ mình cho em một mốc dễ tìm gần điểm đến này ạ?",
    "clarify_stopover": "Dạ điểm dừng thứ {order} của mình ở địa chỉ hoặc mốc nào ạ?",
    "clarify_mega_gate": "Dạ ở {poi_name}, mình đang gần cổng, tòa nhà hoặc mốc nào dễ thấy ạ?",
    "confirm_proposed_address": "Dạ có phải mình muốn {role_text} tại {address} không ạ?",
    "ask_modify_slot": "Dạ mình muốn điều chỉnh thông tin nào của chuyến đi ạ?",
    "confirm_booking": (
        "Dạ em ghi nhận {vehicle_type} đón tại {pickup_address}, "
        "đi đến {destination_address}, {pickup_time_display}.{optional_summary} "
        "Thông tin này đã đúng chưa ạ?"
    ),
    "ask_contact": "Dạ mình cho em xin số điện thoại để tài xế liên hệ khi đón ạ?",
    "inform_success_immediate": "Dạ em đã lưu yêu cầu đặt xe của mình thành công ạ.",
    "inform_success_scheduled": "Dạ em đã lưu yêu cầu đặt xe theo giờ hẹn của mình thành công ạ.",
    "confirm_cancel": "Dạ mình có chắc muốn hủy yêu cầu đặt xe này không ạ?",
    "cancel_support_choice": "Dạ mình muốn tiếp tục đặt xe, hủy yêu cầu, hay gặp tổng đài viên ạ? Mình nói “tiếp tục”, “hủy” hoặc “gặp tổng đài viên” giúp em.",
    "cancel_hold_overflow": "Dạ em chưa ghi nhận thêm được thông tin mới; những thông tin trước đó em vẫn giữ.",
    "resume_or_cancel": "Dạ mình muốn tiếp tục đặt xe hay hủy yêu cầu ạ? Thông tin mình vừa nói em sẽ ghi nhận khi mình chọn tiếp tục.",
    "inform_canceled": "Dạ em đã hủy yêu cầu đặt xe trong phiên này ạ.",
    "human_handoff": "Dạ trường hợp này cần nhân viên hỗ trợ để xử lý chính xác ạ.",
    "unclear_prompt": "Dạ em chưa hiểu rõ, mình nói lại giúp em ạ?",
    "nlu_retry": "Dạ em chưa xử lý được câu vừa rồi. Mình thử nói lại giúp em ạ?",
    "nlu_unavailable": "Dạ hiện tại em chưa xử lý được yêu cầu. Mình thử lại sau ít phút giúp em ạ.",
    "nlu_rate_limited": "Em đang gặp trục trặc khi xử lý. Thông tin chuyến vẫn được giữ, mình thử lại sau ít phút giúp em nhé.",
    "map_retry": "Dạ em chưa tra được bản đồ lúc này. Mình thử lại địa chỉ giúp em ạ?",
    "capacity_conflict": "Dạ số khách vượt số chỗ của loại xe đã chọn. Mình chọn xe khác hoặc điều chỉnh số khách giúp em ạ?",
    "persistence_error": "Dạ hiện tại em chưa thể xác nhận việc lưu yêu cầu, mình thử lại sau giúp em ạ.",
}


def _address_for_target(slots: BookingSlots, target: str) -> Dict[str, Any]:
    if target.startswith("stopovers:"):
        try:
            return slots.get("stopovers", [])[int(target.split(":", 1)[1])].get("address", {})
        except (IndexError, ValueError, TypeError):
            return {}
    return slots.get(target, {}) if target in {"pickup", "destination"} else {}


def _short_place_name(value: Any) -> str:
    """Read the place/street name, leaving the administrative hierarchy in state."""
    if not isinstance(value, str):
        return ""
    head = value.split(",", 1)[0].strip()
    head = re.split(r"\s+(?:phường|xã|quận|huyện|tỉnh|thành phố)\s+", head, maxsplit=1, flags=re.IGNORECASE)[0]
    return head.strip(" ,;")


def _short_address_label(slot: Dict[str, Any]) -> str:
    return _short_place_name(slot.get("formatted") or slot.get("raw")) or "địa điểm này"


def _candidate_label(candidate: Dict[str, Any]) -> str:
    return _short_place_name(candidate.get("name") or candidate.get("formatted") or candidate.get("formatted_address") or candidate.get("address"))


def _candidate_component(candidate: Dict[str, Any], field: str) -> str:
    components = candidate.get("components") or {}
    if field == "city":
        return str(candidate.get("city") or components.get("province_city") or "").strip()
    return str(candidate.get(field) or components.get(field) or "").strip()


def _city_label(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"^(?:thành phố|tp\.?|tỉnh)\s+", "", value.strip(), flags=re.IGNORECASE)


def _clarification_city(slot: Dict[str, Any], candidates: list[Dict[str, Any]], meta: Dict[str, Any]) -> str:
    city = _city_label((slot.get("components") or {}).get("province_city") or meta.get("city"))
    if city:
        return city
    cities = [_candidate_component(candidate, "city") for candidate in candidates]
    if cities and all(cities) and len({normalize_city_key(value) for value in cities}) == 1:
        return _city_label(cities[0])
    return ""


def _generic_branch_label(slot: Dict[str, Any], city: str) -> str:
    raw = str(slot.get("raw") or "").strip()
    if strip_city_suffix(raw, city or None) not in GENERIC_BRANDS:
        return ""
    label = _short_place_name(raw)
    if city:
        label = re.sub(r",?\s+(?:(?:thành phố|tp\.?)\s+)?" + re.escape(city) + r"\s*$", "", label, flags=re.IGNORECASE)
    return label or "địa điểm này"


def _open_clarification(slot: Dict[str, Any], target: str, candidates: list[Dict[str, Any]], city: str) -> str:
    """Ask for one useful attribute, even if the map supplied many candidates."""
    if not city:
        return RESPONSE_TEMPLATES["clarify_city"]
    if not candidates:
        if target == "destination":
            return RESPONSE_TEMPLATES["clarify_destination"]
        if target.startswith("stopovers:"):
            order = int(target.split(":", 1)[1]) + 1
            return f"Dạ mình cho em một mốc dễ tìm tại điểm dừng thứ {order} ạ?"
        return "Dạ gần mình có mốc nào dễ tìm ạ?"
    for field, question in [
        ("district", "Dạ địa điểm này ở quận hoặc huyện nào ạ?"),
        ("ward", "Dạ địa điểm này ở phường hoặc xã nào ạ?"),
    ]:
        values = {_candidate_component(candidate, field) for candidate in candidates}
        values.discard("")
        if len(values) > 1:
            return question
    if target == "destination":
        return RESPONSE_TEMPLATES["clarify_destination"]
    if target.startswith("stopovers:"):
        order = int(target.split(":", 1)[1]) + 1
        return f"Dạ mình cho em một mốc dễ tìm tại điểm dừng thứ {order} ạ?"
    return "Dạ gần mình có mốc nào dễ tìm ạ?"


def _render_address_clarification(slot: Dict[str, Any], target: str, kind: str, meta: Dict[str, Any]) -> str:
    candidates = [candidate for candidate in (slot.get("candidates") or []) if isinstance(candidate, dict)]
    city = _clarification_city(slot, candidates, meta)
    if kind == "city":
        return RESPONSE_TEMPLATES["clarify_city"]
    brand = _generic_branch_label(slot, city)
    if brand:
        if not city:
            return RESPONSE_TEMPLATES["clarify_city"]
        role_text = ROLE_DISPLAY.get("stopover" if target.startswith("stopovers:") else target, "đón")
        return f"Dạ mình muốn {role_text} {brand} chi nhánh nào ở {city} ạ?"
    if kind != "ab" or len(candidates) != 2:
        return _open_clarification(slot, target, candidates, city)
    cities = {_candidate_component(candidate, "city") for candidate in candidates}
    cities.discard("")
    if len({normalize_city_key(value) for value in cities}) > 1:
        return RESPONSE_TEMPLATES["clarify_city"]
    # Two homonymous streets are distinguished by one district/ward, not a full chain.
    labels = []
    for field in ("district", "ward"):
        values = [_candidate_component(candidate, field) for candidate in candidates]
        if all(values) and normalize_geo_key(values[0]) != normalize_geo_key(values[1]):
            labels = values
            break
    if not labels:
        values = [_candidate_label(candidate) for candidate in candidates]
        if all(values) and normalize_geo_key(values[0]) != normalize_geo_key(values[1]):
            labels = values
    if not labels:
        return _open_clarification(slot, target, candidates, city)
    role_text = ROLE_DISPLAY.get("stopover" if target.startswith("stopovers:") else target, "đón")
    return RESPONSE_TEMPLATES["clarify_ab"].format(role_text=role_text, area_a=labels[0], area_b=labels[1])


def _with_entrance(slot: Any, text: str) -> str:
    """LOC-01: read back the customer's entrance/tower detail with the place (it stays unverified unless mapped)."""
    detail = (slot or {}).get("entrance_detail") if isinstance(slot, dict) else None
    if detail and detail.lower() not in str(text).lower():
        return f"{text}, {detail}"
    return text


def _street_segment_question(slot: Dict[str, Any], slots: BookingSlots, target: str) -> Optional[str]:
    """LOC-01: 'đi đường Trần Quốc Hoàn' with the city already known: ask only for the missing part of the street."""
    match = re.search(r"(?:đường|phố)\s+(.+?)\s*$", str(slot.get("raw") or ""), re.I)
    if not match:
        return None
    from src.services.language import pilot_city
    known = [((slots.get(name) or {}).get("components") or {}).get("province_city") for name in ("pickup", "destination")]
    if not any(known) and not pilot_city():
        return None
    street = match.group(1).strip(" .,")
    verb = "đến" if target == "destination" else "được đón ở"
    return f"Dạ, mình muốn {verb} đoạn nào trên đường {street} ạ? Mình có số nhà hoặc địa điểm gần đó không?"


def render_address_speech(addr_slot: Any, role: str = "pickup") -> str:
    """Tạo chuỗi phát ngôn tự nhiên cho địa chỉ, bao gồm cả từ chỉ hướng/mốc đứng."""
    if not isinstance(addr_slot, dict) or not addr_slot:
        return "chưa có địa chỉ"
    raw = str(addr_slot.get("raw") or "")
    formatted = addr_slot.get("formatted") or raw or "địa chỉ chưa rõ"
    note = str(addr_slot.get("note") or "")

    anchor_prefix = ""
    for direction in ["đối diện", "bên cạnh", "gần", "phía sau", "ngay trước"]:
        if direction in note.lower() or direction in raw.lower():
            anchor_prefix = f"{direction} "
            break

    base = formatted
    if anchor_prefix and not base.lower().startswith(anchor_prefix.strip().lower()):
        base = f"{anchor_prefix}{base}".strip()

    if note and "bản đồ ghim" in note.lower() and raw:
        return f"{raw}, bản đồ ghim tại {formatted or raw}"
    if addr_slot.get("default_point_used") and addr_slot.get("gate_id"):
        base = f"{base}, theo điểm đón mặc định"
    if note and (addr_slot.get("gate_resolved") or addr_slot.get("default_point_used")):
        # Không lặp lại nếu note chỉ thuần túy là thông tin hướng đã đưa vào prefix
        direction_notes = {f"hướng: {d}" for d in ["đối diện", "bên cạnh", "gần", "phía sau", "ngay trước"]} | {
            d for d in ["đối diện", "bên cạnh", "gần", "phía sau", "ngay trước"]
        }
        if note.strip().lower() not in direction_notes:
            base = f"{base}, lưu ý: {note}"
    return _with_entrance(addr_slot, base.strip())


def render_optional_summary(slots: BookingSlots) -> str:
    """Render summary text for stopovers, passengers, and general notes."""
    parts = []
    stopovers = slots.get("stopovers", [])
    if stopovers:
        stop_strs = []
        for s in stopovers:
            addr_str = render_address_speech(s.get("address", {}), "stopover")
            stop_strs.append(f"điểm dừng thứ {s.get('order', 1)} tại {addr_str}")
        parts.append(" có " + ", ".join(stop_strs))

    passengers = slots.get("passengers", {})
    if passengers.get("status") in {"extracted", "confirmed"} and passengers.get("value"):
        parts.append(f" dành cho {passengers['value']} hành khách")

    note = slots.get("general_note")
    if note:
        parts.append(f", ghi chú: {note}")

    if parts:
        return "," + "".join(parts)
    return ""


def out_of_area_text(label: str | None = None) -> str:
    """PR-08E approved pilot wording; offers an operator only where the dashboard handoff queue exists."""
    from src.config import settings
    text = "Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại địa điểm"
    if settings.DASHBOARD_ENABLED:
        return text + " hoặc để em chuyển tổng đài viên hỗ trợ ạ."
    return text + " giúp em ạ."


def render_template_by_action(
    action: BotAction,
    slots: BookingSlots,
    customer_name: Optional[str] = None,
    pickup_time_display: Optional[str] = None,
    previous_bot_text: Optional[str] = None,
) -> str:
    """Render spoken text corresponding to chosen BotAction."""
    act_type = action.get("action_type")
    meta = action.get("metadata") or {}
    targets = action.get("target_slots") or []

    if meta.get("suppress_action_text") and not meta.get("repeat_previous"):
        return ""
    if meta.get("repeat_previous") and previous_bot_text and not meta.get("suppress_action_text"):
        return previous_bot_text

    if act_type == "answer_question":
        return ""

    if act_type == "inform_canceled":
        if meta.get('reason') == 'no_response':
            return 'Em xin kết thúc vì chưa nhận được phản hồi. Khi thuận tiện, mình gọi lại hoặc nhập yêu cầu giúp em nhé.'
        return RESPONSE_TEMPLATES["inform_canceled"]

    if act_type == "human_handoff":
        return 'Dạ trường hợp này cần nhân viên hỗ trợ. Em sẽ gửi yêu cầu chuyển máy; mình theo dõi trạng thái chờ hoặc kết nối trên màn hình nhé.'

    if act_type == "confirm_cancel":
        if meta.get("type") == "resume_or_cancel":
            return RESPONSE_TEMPLATES["resume_or_cancel"]
        if meta.get("type") == "cancel_support_choice":
            prefix = RESPONSE_TEMPLATES["cancel_hold_overflow"] + " " if meta.get("overflow") else ""
            return prefix + RESPONSE_TEMPLATES["cancel_support_choice"]
        return RESPONSE_TEMPLATES["confirm_cancel"]

    if act_type == "general_reply":
        subtype = meta.get("type")
        if subtype == 'address_role':
            return f"Mình muốn xe đón tại {meta['phrase']} hay đi đến đó ạ?"
        if subtype == 'address_dispute':
            return 'Em có thể đã chọn nhầm địa điểm. Mình cho em tên hoặc khu vực đúng giúp em nhé?'
        if subtype == 'outing':
            return meta['text']
        if subtype == 'location_query':
            return 'Em chưa xác định được địa điểm vừa hỏi. Mình cho em tên hoặc khu vực rõ hơn giúp em nhé?'
        if subtype == "support_choice":
            return "Dạ mình muốn chuyển máy cho tổng đài viên hỗ trợ, hay tiếp tục cuộc gọi và cung cấp thông tin chi tiết hơn ạ?"
        if subtype == "ask_contact":
            return "Dạ cho em xin số điện thoại để tài xế có thể liên hệ với mình ạ?"
        if subtype == "greeting":
            return RESPONSE_TEMPLATES["greeting"]
        if subtype == 'nlu_rate_limited' and meta.get('retry_after'):
            try:
                seconds = max(1, math.ceil(float(meta['retry_after'])))
                return f"Em đang gặp trục trặc khi xử lý. Thông tin chuyến vẫn được giữ, mình thử lại sau khoảng {seconds} giây hoặc nhờ tổng đài viên hỗ trợ nhé."
            except (ValueError, TypeError, OverflowError):
                pass
        if subtype in {"ask_modify_slot", "nlu_retry", "nlu_unavailable", "nlu_rate_limited", "map_retry", "capacity_conflict", "ask_contact"}:
            return RESPONSE_TEMPLATES[subtype]
        return RESPONSE_TEMPLATES["unclear_prompt"]

    if act_type == "inform_success":
        p_val = slots.get("pickup_time", {}).get("value")
        if p_val == "now":
            return RESPONSE_TEMPLATES["inform_success_immediate"]
        return RESPONSE_TEMPLATES["inform_success_scheduled"]

    if act_type == "ask_slot":
        target = targets[0] if targets else "pickup"
        subtype = meta.get("type")
        if subtype == 'replace_address':
            label = 'điểm đón' if target == 'pickup' else 'điểm đến' if target == 'destination' else 'điểm dừng'
            return f"Mình muốn đổi {label} sang địa chỉ nào ạ?"
        if subtype == 'nearby_landmark':
            return "Dạ không sao ạ. Mình cho em một địa điểm dễ thấy gần chỗ mình, như cửa hàng, ngân hàng hoặc tòa nhà ạ?"
        if subtype == 'unsupported_vehicle':
            return 'Tổng đài hiện hỗ trợ ô tô bốn chỗ và bảy chỗ. Mình chọn loại nào ạ?'
        if target == "pickup":
            dest_slot = slots.get("destination", {})
            dest_name = _short_address_label(dest_slot) if dest_slot.get("formatted") or dest_slot.get("raw") else None
            if subtype == "explain_destination_ask_pickup" and dest_name:
                return f"Dạ điểm đến {dest_name} em đã ghi nhận rồi ạ. Mình đang ở địa chỉ nào để xe đến đón ạ?"
            if dest_name:
                return f"Dạ em đã ghi nhận điểm đến là {dest_name} rồi ạ. Cho em xin địa chỉ xe đón mình ở đâu ạ?"
            return RESPONSE_TEMPLATES["ask_pickup"]
        elif target == "destination":
            pickup_slot = slots.get("pickup", {})
            pickup_name = _short_address_label(pickup_slot) if pickup_slot.get("formatted") or pickup_slot.get("raw") else None
            if subtype == "explain_pickup_ask_destination" and pickup_name:
                return f"Dạ điểm đón tại {pickup_name} em đã ghi nhận rồi ạ. Mình muốn xe chở đến đâu ạ?"
            if pickup_name:
                return f"Dạ em đã ghi nhận điểm đón tại {pickup_name} rồi ạ. Mình muốn xe chở đến đâu ạ?"
            return RESPONSE_TEMPLATES["ask_destination"]
        elif target == "vehicle_type":
            return RESPONSE_TEMPLATES["ask_vehicle_type"]
        elif target == "pickup_time":
            return RESPONSE_TEMPLATES["ask_pickup_time"]
        elif target == "passengers":
            return RESPONSE_TEMPLATES["ask_passengers"]
        elif target.startswith("stopovers:"):
            order = int(target.split(":")[1]) + 1
            return RESPONSE_TEMPLATES["clarify_stopover"].format(order=order)
        return RESPONSE_TEMPLATES["ask_pickup"]

    if act_type == "clarify_address":
        target = targets[0] if targets else "pickup"
        kind = meta.get("type") or "narrow"
        slot = _address_for_target(slots, target)
        comp = slot.get("components") or {}
        if meta.get('no_progress', 0) >= 2:
            label = 'điểm đón' if target == 'pickup' else 'điểm đến' if target == 'destination' else 'điểm dừng'
            return f"Em vẫn chưa xác định được {label}; các thông tin khác đã được giữ. Mình cho em một tên đường hoặc mốc gần {label} trong vùng phục vụ nhé?"
        area = ", ".join(str(v) for v in (comp.get("ward"), comp.get("province_city")) if v)
        if kind == "generic_landmark":
            from src.services.vague_location import generic_landmark_question
            return generic_landmark_question(meta)
        if kind == "nearby_landmark":
            return "Dạ không sao ạ. Mình cho em một địa điểm dễ thấy gần đó, như cửa hàng, ngân hàng hoặc tòa nhà ạ?"
        if kind in {"city", "narrow", "not_found", "need_place", "need_ward"}:
            segment = _street_segment_question(slot, slots, target)
            if segment:
                return segment
        if kind == "ab":
            candidates = slot.get("candidates") or []
            if candidates:
                first = candidates[0]
                address = first.get("formatted") or first.get("name") or "địa điểm này"
                return RESPONSE_TEMPLATES["confirm_proposed_address"].format(
                    role_text=ROLE_DISPLAY.get(target, "dừng chân"), address=address,
                )
        if kind == "need_ward":
            return f"Dạ ở {comp.get('province_city') or 'tỉnh hoặc thành phố mình vừa nói'}, mình muốn {ROLE_DISPLAY.get(target, 'dừng chân')} tại xã hoặc phường nào ạ?"
        if kind == "need_place":
            role_label = 'điểm đón' if target == 'pickup' else 'điểm đến' if target == 'destination' else 'điểm dừng'
            if slot.get('input_level') == 'place' and slot.get('raw'):
                return f"Em đã nhận {role_label} là {slot['raw']}, nhưng bản đồ mới xác định được {area or 'khu vực hành chính'}. Mình cho thêm phường hoặc mốc gần {role_label} đó để em xác minh tên đường, địa điểm nhé?"
            return f"Dạ tại {area or 'xã hoặc phường này'}, mình cho em tên địa điểm hoặc tên đường cụ thể cho {role_label} ạ?"
        if kind == "confirm_area":
            return f"Dạ xã/phường và tỉnh/thành là {area} có đúng khu vực mình muốn {ROLE_DISPLAY.get(target, 'dừng chân')} không ạ?"
        if kind == 'confirm_place':
            return f"Dạ địa điểm mình muốn {ROLE_DISPLAY.get(target, 'dừng chân')} là {_with_entrance(slot, slot.get('formatted'))}, đúng không ạ?"
        if kind == "confirm_composed":
            return f"Mình muốn {ROLE_DISPLAY.get(target, 'dừng chân')} tại {slot.get('formatted')}, đúng không ạ?"
        if kind == "pickup_detail":
            if slot.get("is_mega_poi"):
                # CONV-01: inside a large place the driver needs a building/entrance, not a house number.
                return f"Dạ tại {slot.get('formatted')}, mình đang ở tòa, cổng hoặc sảnh nào để tài xế đón đúng chỗ ạ?"
            return f"Dạ tại {slot.get('formatted')}, mình cho em số nhà, cổng hoặc mốc cụ thể để tài xế tìm mình ạ?"
        if kind == "out_of_area":
            label = 'điểm đón' if target == 'pickup' else 'điểm đến' if target == 'destination' else 'điểm dừng'
            from src.config import settings
            if settings.SERVICE_AREA_MODE == "pilot":
                return out_of_area_text(label)
            return f"{label.capitalize()} chưa xác định được trong Việt Nam. Tổng đài hỗ trợ toàn quốc. Mình cho em địa chỉ kèm tỉnh hoặc thành phố để kiểm tra lại nhé?"
        if kind == 'bridge_candidates':
            choices = slot.get('candidates') or []
            label = (choices[0].get('formatted') or choices[0].get('name')) if choices else None
            if label:
                return f"Em tìm thấy {label}. Có đúng địa điểm mình muốn chọn không ạ?"
            return 'Mình cho em tên địa điểm kèm đường hoặc khu vực giúp em nhé?'
        if kind == 'alias_ambiguous':
            return 'Em chưa nghe chắc tên địa điểm. Mình nói lại tên kèm đường hoặc khu vực giúp em nhé?'
        if kind == 'bridge_admin':
            return 'Tên phường và quận cũ trong địa chỉ đang chưa khớp. Mình cho em tên đường hoặc một mốc gần địa điểm đó để phân biệt nhé?'
        if kind == "support_choice":
            return "Mình cho em thêm tên đường hoặc mốc gần địa điểm này ạ?"
        if kind == "missing_reference":
            return "Em chưa xác định được vị trí địa điểm này. Mình cho em biết tỉnh hoặc thành phố ạ?"
        if kind == "not_found":
            return "Dạ em chưa tìm được địa điểm này. Mình cho em tên địa điểm, xã/phường và tỉnh/thành rõ hơn ạ?"
        if kind == "unverified_detail":
            # PR-06M: the map only confirmed something less specific than what the customer said.
            # Name only what the provider returned and what the customer said; never present it as verified.
            check = next((e for e in reversed(slot.get("resolution_provenance") or []) if isinstance(e, dict) and e.get("verification")), {})
            hint = next((c.get("name") for c in slot.get("candidates") or [] if c.get("name")), None)
            if check.get("reason") == "entity":
                detail = check.get("requested_entity") or "địa điểm mình nói"
            elif check.get("reason") == "alley":
                detail = " ".join(check.get("alleys") or []) or "ngõ/ngách mình nói"
            else:
                detail = f"số nhà {check['house_number']}" if check.get("house_number") else "địa chỉ cụ thể"
            if slot.get("entrance_detail"):
                detail = f"{detail}, {slot['entrance_detail']}"
            found = f"em mới thấy {hint} trên bản đồ, " if hint else ""
            return (f"Dạ {found}em chưa xác minh được {detail}. Mình cho em một mốc gần đó, "
                    "hoặc em chuyển tổng đài viên hỗ trợ mình nhé?")
        if kind == "distinguish":
            # Several equally plausible places: one short question using only names/areas in state.
            return _render_address_clarification(slot, target, "ab", meta)
        if kind == "mega_poi_gate":
            poi_name = _short_address_label(slot)
            return RESPONSE_TEMPLATES["clarify_mega_gate"].format(poi_name=poi_name)
        return _render_address_clarification(slot, target, kind, meta)

    if act_type == "confirm_slots":
        target = targets[0] if targets else "pickup"
        role_text = "đón" if target == "pickup" else ("đến" if target == "destination" else "dừng chân")
        slot = _address_for_target(slots, target)
        addr_text = _with_entrance(slot, slot.get("formatted") or slot.get("raw") or "địa điểm này")
        return RESPONSE_TEMPLATES["confirm_proposed_address"].format(role_text=role_text, address=addr_text)

    if act_type == "confirm_booking":
        v_code = slots.get("vehicle_type", {}).get("value")
        v_disp = VEHICLE_DISPLAY.get(v_code, "xe")
        p_addr = render_address_speech(slots.get("pickup", {}), "pickup")
        d_addr = render_address_speech(slots.get("destination", {}), "destination")
        time_disp = pickup_time_display or "đón ngay"
        opt_summary = render_optional_summary(slots)
        if meta.get("contact_phone"):
            from src.services.contact_capture import spoken_phone
            opt_summary += f" Số điện thoại liên hệ {spoken_phone(meta['contact_phone'])}."
        return RESPONSE_TEMPLATES["confirm_booking"].format(
            vehicle_type=v_disp,
            pickup_address=p_addr,
            destination_address=d_addr,
            pickup_time_display=time_disp,
            optional_summary=opt_summary,
        )

    return RESPONSE_TEMPLATES["greeting"]
