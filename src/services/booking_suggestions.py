"""Keep optional advice separate from the active booking question."""

import re
from copy import deepcopy

from src.core.validators import address_ready, vehicle_capacities
from src.services.templates import VEHICLE_DISPLAY


def _result(intent, updates=None, targets=None, resolution=None, polarity=None):
    return {"intents": [intent], "primary_intent": intent, "extracted_slots": updates or [],
            "addressed_slots": targets or [], "clarification_response": None, "confidence": 1.0,
            "suggestion_resolution": resolution, "suggestion_polarity": polarity}


def _update(target, value, text):
    return {"slot_name": target, "value": value, "source_text": text, "metadata": {"operation": "replace"}}


def confirmation_question(action):
    return action.get("action_type") in {"confirm_slots", "confirm_booking", "confirm_cancel"} or (
        action.get("action_type") == "clarify_address" and (action.get("metadata") or {}).get("type") in {"confirm_area", "confirm_composed", "confirm_place", "ab"}
    )


def interpret_suggestion_reply(context):
    """Resolve before address/fast/provider yes-no paths can consume an approval."""
    suggestion = context.get("pending_suggestion")
    if not suggestion:
        return None
    if not suggestion_valid(suggestion, context.get("booking_slots") or {}):
        return None
    text = str(context.get("user_text") or "").strip()
    low = re.sub(r"\s+", " ", text.lower()).strip(" .!")
    if "?" in low:
        return None
    action = context.get("suggestion_resume_action") or context.get("last_bot_action") or {}
    options = suggestion["options"]
    target = suggestion.get("target_slot")
    yes = bool(re.fullmatch(r"(?:(?:dạ|ừ|vâng)[,\s]+)?(?:vâng|đồng ý|ok|oke|ừ|được|đúng(?: rồi)?|chuẩn(?: rồi)?|chính xác|phải rồi)(?:\s+(?:ạ|em|nhé))*", low))
    no = bool(re.fullmatch(r"(?:dạ\s+)?(?:không|không đúng|không phải|sai rồi|nhầm rồi)(?:\s+(?:ạ|em|nhé))*", low))
    unresolved = len(options) != 1 or target is None
    if yes or no:
        if unresolved or confirmation_question(action):
            return _result("unclear", resolution="clarify", polarity="confirm" if yes else "deny")
        if no:
            return _result("chit_chat", resolution="reject")
        return _result("provide_info", [_update(target, options[0], text)], [target], "accept")

    if re.fullmatch(r"(?:dạ\s+)?(?:không(?:\s+(?:muốn|cần))?|bỏ qua|từ chối)\s+(?:gợi ý|đề xuất|đổi xe|đổi địa điểm)(?:\s+.*)?", low):
        return _result("chit_chat", resolution="reject")
    if suggestion["kind"] == "vehicle" and re.fullmatch(
        r"(?:dạ\s+)?(?:không|đừng)(?:\s+(?:chọn|lấy|đặt|đi|muốn|cần|đổi(?:\s+sang)?))*\s+(?:xe\s+|ô tô\s+)?(?:4|bốn|7|bảy)\s+chỗ(?:\s+(?:ạ|nhé))*", low
    ):
        return _result("chit_chat", resolution="reject")
    if re.fullmatch(r"(?:dạ\s+)?(?:(?:tôi|mình|em)\s+)?(?:đồng ý|chọn|lấy|không đồng ý)\s+(?:gợi ý|đề xuất|xe vừa nói|loại xe vừa nói|xe được gợi ý|địa điểm vừa hỏi)(?:\s+(?:ạ|nhé))*", low):
        if "không đồng ý" in low:
            return _result("chit_chat", resolution="reject")
        if unresolved:
            return _result("unclear", resolution="clarify", polarity="confirm")
        return _result("provide_info", [_update(target, options[0], text)], [target], "accept")
    # Naming the old question explicitly selects its confirmation context.
    primary_role = (action.get("target_slots") or [None])[0]
    primary_name = "điểm đón" if primary_role == "pickup" else "điểm đến" if primary_role == "destination" else "chuyến"
    names_primary = primary_name in low or (suggestion["kind"] == "vehicle" and "địa chỉ" in low)
    if names_primary and confirmation_question(action) and not re.search(r"\b(?:gợi ý|đề xuất|vừa hỏi)\b|\b(?:đổi|thay)\s+(?:điểm đón|điểm đến|địa chỉ)\b", low):
        polarity = "deny" if re.search(r"\b(?:không|sai|nhầm)\b", low) else "confirm" if re.search(r"\b(?:đúng|xác nhận|đồng ý)\b", low) else context.get("suggestion_reply_polarity")
        if polarity:
            if suggestion["kind"] == "vehicle":
                from src.services.vehicle_advice import asked_vehicles
                selected = asked_vehicles(low)
                if len(selected) == 1 and re.search(r"\b(?:chọn|lấy|đổi)\b", low):
                    result = _result(polarity, [_update("vehicle_type", selected[0], text)],
                                     list(action.get("target_slots") or []) + ["vehicle_type"], "accept")
                    result["intents"].append("provide_info")
                    return result
            return _result(polarity, targets=action.get("target_slots"), resolution="primary")
    if suggestion["kind"] == "vehicle":
        from src.services.vehicle_advice import asked_vehicles, QUESTION
        selected = asked_vehicles(low)
        if len(selected) == 1 and not QUESTION.search(low):
            if not re.fullmatch(r"(?:dạ\s+)?(?:(?:cho\s+)?(?:tôi|mình|em)\s+)?(?:(?:chọn|lấy|đặt|đi|muốn(?:\s+đi)?|đổi(?:\s+sang)?)\s+)?(?:xe\s+|ô tô\s+)?(?:4|bốn|7|bảy)\s+chỗ(?:\s+(?:ạ|nhé|giúp em|giúp tôi))*", low):
                return None
            if re.search(r"\b(?:không|đừng)\b", low):
                return _result("chit_chat", resolution="reject")
            return _result("provide_info", [_update("vehicle_type", selected[0], text)], ["vehicle_type"], "accept")
        if re.fullmatch(r"(?:gợi ý|đề xuất|xe|loại xe)(?:\s+(?:ạ|em))*", low) and context.get("suggestion_reply_polarity"):
            if context["suggestion_reply_polarity"] == "deny":
                return _result("chit_chat", resolution="reject")
            if len(options) == 1:
                return _result("provide_info", [_update("vehicle_type", options[0], text)], ["vehicle_type"], "accept")
            return _result("unclear", resolution="clarify", polarity="confirm")
    else:
        role = "pickup" if re.search(r"\b(?:đón|điểm đón)\b", low) else "destination" if re.search(r"\b(?:đến|điểm đến)\b", low) else target
        reference = re.search(r"\b(?:đó|đấy|địa điểm này|địa điểm vừa hỏi|gợi ý|đề xuất)\b", low)
        named = suggestion.get("place_name", "").lower() in low
        # Only a clear instruction accepts a place; questions and bare details remain NLU data.
        instruction = re.search(r"\b(?:đón|đến|đổi|chọn|đồng ý|xác nhận)\b", low)
        if (reference or named) and instruction and role:
            from src.services.vehicle_advice import CAR_PATTERN
            if CAR_PATTERN.search(low) or ("điểm đón" in low and "điểm đến" in low):
                return None
            if re.search(r"\b(?:không|đừng)\b", low):
                return _result("chit_chat", resolution="reject")
            if reference or named:
                return _result("provide_info", [_update(role, options[0], text)], [role], "accept")
        if re.fullmatch(r"(?:điểm đón|điểm đến|gợi ý|đề xuất)(?:\s+(?:điểm đón|điểm đến))?(?:\s+ạ)?", low) and context.get("suggestion_reply_polarity"):
            if context["suggestion_reply_polarity"] == "deny":
                return _result("chit_chat", resolution="reject")
            if role:
                return _result("provide_info", [_update(role, options[0], text)], [role], "accept")
    return None


def target_value(slots, target):
    if target == "vehicle_type":
        return slots[target].get("value")
    if target in {"pickup", "destination"}:
        slot = slots[target]
        return (slot.get("place_id"), slot.get("formatted"), slot.get("raw"), slot.get("status"))
    return None


def suggestion_valid(suggestion, slots):
    target = suggestion.get("target_slot")
    if suggestion["kind"] == "place":
        if address_ready(slots["pickup"], "pickup") and address_ready(slots["destination"], "destination"):
            return False
        if target and address_ready(slots[target], target):
            return False
        if target is None and sum(not address_ready(slots[role], role) for role in ("pickup", "destination")) != 2:
            return False
    else:
        count = slots["passengers"].get("value")
        if count and not any(count <= vehicle_capacities()[v] for v in suggestion["options"]):
            return False
    # JSON checkpointing may turn a tuple into a list.
    current = target_value(slots, target)
    saved = suggestion.get("target_value")
    return list(current) == list(saved) if isinstance(current, (tuple, list)) and isinstance(saved, (tuple, list)) else current == saved


def make_suggestion(state, action):
    qa = state.get("qa_response") or {}
    meta = qa.get("metadata") or {}
    slots = state["booking_slots"]
    kind, options, target, name, formatted = None, [], None, None, None
    if meta.get("type") == "vehicle_advice":
        kind, options, target = "vehicle", list(meta.get("suitable_vehicles") or []), "vehicle_type"
        count = slots["passengers"].get("value")
        if count:
            options = [v for v in options if count <= vehicle_capacities()[v]]
        if not qa.get("success") or not options or options == [slots["vehicle_type"].get("value")]:
            return None
    elif qa.get("source") == "place_lookup_tool" and qa.get("success") and meta.get("suggestion_allowed"):
        kind = "place"
        available = [role for role in ("pickup", "destination") if not address_ready(slots[role], role)]
        if not available:
            return None
        contextual_action = action if state.get("turn_extracted_slots") else state.get("turn_previous_action")
        if "turn_previous_action" not in state:
            contextual_action = action
        focus = ((contextual_action or {}).get("target_slots") or [None])[0]
        target = available[0] if len(available) == 1 else focus if focus in available else None
        name, formatted = meta["place_name"], meta["formatted_address"]
        options = [name]
        if target:
            slot = slots[target]
            from src.db.in_memory_cache import normalize_geo_key
            if meta.get("place_id") and slot.get("place_id") == meta["place_id"]:
                return None
            if any(normalize_geo_key(value or "") == normalize_geo_key(candidate) for value in (slot.get("formatted"), slot.get("raw")) for candidate in (name, formatted)):
                return None
    if not kind:
        return None
    return {"kind": kind, "options": options, "target_slot": target, "place_name": name,
            "formatted_address": formatted, "created_turn": state["turn_index"],
            "target_value": deepcopy(target_value(slots, target))}


def render_suggestion(suggestion, slots):
    if suggestion["kind"] == "vehicle":
        options = suggestion["options"]
        selected = slots["vehicle_type"].get("value")
        if len(options) > 1:
            if selected in options:
                other = next(v for v in options if v != selected)
                return f"Mình muốn giữ {VEHICLE_DISPLAY[selected]} hay đổi sang {VEHICLE_DISPLAY[other]} ạ?"
            return "Mình muốn chọn " + " hay ".join(VEHICLE_DISPLAY[v] for v in options) + " ạ?"
        verb = "đổi sang" if selected else "chọn"
        return f"Mình có muốn {verb} {VEHICLE_DISPLAY[options[0]]} không ạ?"
    place = suggestion["formatted_address"]
    target = suggestion.get("target_slot")
    if not target:
        return f"Mình muốn dùng {place} làm điểm đón hay điểm đến ạ?"
    role = "đón" if target == "pickup" else "đến"
    existing = slots[target].get("raw") or slots[target].get("formatted")
    if existing:
        return f"Mình có muốn đổi điểm {role} sang {place} không ạ?"
    return f"Mình có muốn xe {role} tại {place} không ạ?"


def render_suggestion_choice(state):
    suggestion = state["pending_suggestion"]
    action = state.get("suggestion_resume_action") or {}
    polarity = "đồng ý" if state.get("suggestion_reply_polarity") != "deny" else "từ chối"
    if confirmation_question(action):
        return f"Dạ mình {polarity} với phần xác nhận đang chờ hay với gợi ý vừa rồi ạ? Mình nói rõ nội dung giúp em ạ."
    return "Dạ mình nói rõ lựa chọn giúp em ạ. " + render_suggestion(suggestion, state["booking_slots"])
