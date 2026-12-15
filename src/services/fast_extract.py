"""Strict whole-utterance rules; mixed clauses always go to contextual NLU."""

import re


def simple_reply(context):
    from src.services.nlu.rules import _result
    from src.services.booking_suggestions import interpret_suggestion_reply
    suggested = interpret_suggestion_reply(context)
    if suggested is not None:
        return suggested

    text = str(context.get("user_text") or "").strip()
    low = re.sub(r"\s+", " ", text.lower()).strip(" .!")
    last = context.get("last_bot_action") or {}
    action = last.get("action_type")
    # Do not interpret a question ending with '?' as approval or booking data.
    if low.endswith("?"):
        return None
    if re.fullmatch(r"(?:xin\s+)?chào(?:\s+(?:em|bạn|anh|chị))?|alo|em ơi", low):
        return _result(["chit_chat"], [], [])
    if re.fullmatch(r"(?:dạ\s+)?(?:nhắc lại|đọc lại|nói lại)(?:\s+(?:giúp|cho)\s+(?:tôi|em|mình))?(?:\s+(?:ạ|nhé))?", low):
        return _result(["repeat_request"], [], [])
    if action in {"confirm_slots", "clarify_address", "confirm_booking", "confirm_cancel"}:
        from src.services.reply_polarity import polarity
        decision = polarity(text)
        if decision:
            return _result([decision], [], last.get('target_slots') or [])
    cleaned = re.sub(r"^(?:dạ\s+)?", "", low)
    cleaned = re.sub(r"\s+(?:ạ|nhé)$", "", cleaned)
    vehicle = re.fullmatch(r"(?:(?:cho\s+(?:tôi|mình|em)|lấy|chọn|đổi sang)\s+)?(?:xe\s+)?(4 chỗ|bốn chỗ|7 chỗ|bảy chỗ|xe con|xe gia đình)", cleaned)
    slot, value = None, None
    if action == 'ask_slot' and last.get('target_slots') == ['vehicle_type'] and cleaned in {'4', '7', 'bốn', 'bảy'}:
        return _result(['provide_info'], [{'slot_name': 'vehicle_type', 'value': 'oto_7_cho' if cleaned in {'7', 'bảy'} else 'oto_4_cho',
                         'source_text': text, 'metadata': {'operation': 'replace'}}], ['vehicle_type'])
    if vehicle:
        token = vehicle.group(1)
        slot = "vehicle_type"
        value = "oto_7_cho" if token in {"7 chỗ", "bảy chỗ", "xe gia đình"} else "oto_4_cho"
    elif re.fullmatch(r"(?:(?:đón|đi)\s+)?(?:ngay|ngay bây giờ|bây giờ)", cleaned):
        slot, value = "pickup_time", "now"
    else:
        passengers = re.fullmatch(r"(?:(?:tôi|mình|chúng tôi)\s+(?:đi|có)\s+)?(\d{1,2}|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s+(?:người|khách)", cleaned)
        if passengers:
            token = passengers.group(1)
            names = ["một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười"]
            value = int(token) if token.isdigit() else names.index(token) + 1
            if value > 0:
                slot = "passengers"
    if slot:
        update = {"slot_name": slot, "value": value, "source_text": text, "metadata": {"operation": "replace"}}
        return _result(["provide_info"], [update], [slot])
    return None
