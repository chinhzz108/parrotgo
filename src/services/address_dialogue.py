"""Deterministic replies and transitions for address confirmation and help choices."""

import re
from typing import Any

from src.core.validators import get_target, set_target
from src.core.state import empty_address_slot
from src.services.driver_address import compose_driver_address, has_full_address, input_level

TIMEOUT_MESSAGE = "[Không có phản hồi trong 10 giây]"


def _names_other_slot(value: str) -> bool:
    """PR-09A: "đổi sang 7 chỗ / 3 người / 8 giờ sáng mai" changes that slot, never the address being asked.

    A vehicle or passenger phrase anywhere defers the whole utterance to normal extraction. A time defers
    only when it is the entire value, so a place such as "Hoàng Mai" stays an address."""
    from src.core.time_utils import NUMBER_TOKEN
    from src.services.nlu.rules import TIME_PATTERN, VEHICLE_PATTERN
    low = value.lower().strip(" .!?")
    if VEHICLE_PATTERN.search(low) or re.search(rf"\b{NUMBER_TOKEN}\s+(?:người|khách|hành khách)\b", low):
        return True
    day_part = r"\b(?:sáng|trưa|chiều|tối|đêm)\b"
    rest = TIME_PATTERN.sub(" ", low)
    rest = re.sub(day_part + r"|\b(?:nay|ngày|lúc|vào|khoảng|đúng|ạ|nhé)\b|[,.]", " ", rest)
    return rest.strip() == "" and bool(TIME_PATTERN.search(low) or re.search(day_part, low))


def focused_reply(context: dict[str, Any]) -> dict[str, Any] | None:
    last = context.get("last_bot_action") or {}
    targets = last.get("target_slots") or []
    text = str(context.get("user_text") or "").strip()
    low = text.lower().strip(" .!?")
    kind = (last.get("metadata") or {}).get("type")
    if kind == 'bridge_candidates' and len(targets) == 1:
        from src.services.reply_polarity import polarity
        from src.services.nlu.rules import _result
        from src.core.validators import get_target
        if 'presented_question' in context and context['presented_question'] is None:
            return _result(['unclear'], [], [])
        choices = get_target(context.get('booking_slots') or {}, targets[0]).get('candidates') or []
        decision = polarity(text)
        ordinal = re.fullmatch(r'(?:chọn\s+)?(?:số\s+|cái\s+|phương án\s+)?(1|một)(?:\s+ạ)?[.!]*', low)
        index = 0 if ordinal or decision == 'confirm' and choices else None
        if index is not None:
            if choices and choices[0].get('revision') == context.get('booking_revision'):
                return _result(['provide_info'], [{'slot_name': targets[0], 'value': text, 'source_text': text,
                    'metadata': {'operation': 'replace', 'bridge_selection': 0,
                                 'customer_confirmed_candidate': True}}], targets)
            return _result(['unclear'], [], [])
        if decision:
            return _result([decision if decision == 'deny' else 'unclear'], [], targets)
    if len(targets) == 1 and (targets[0] in {'pickup', 'destination'} or targets[0].startswith('stopovers:')):
        replace = re.match(r'^(?:không[, ]+)?(?:đổi|chuyển)(?:\s+sang|\s+thành)\s+(.+)$', text, re.I)
        if replace and not _names_other_slot(replace[1]):
            from src.services.nlu.rules import _result, _address_metadata
            value = replace[1].strip(' .!')
            target = targets[0]
            return _result(['change_info','provide_info'], [{'slot_name':target, 'value':value, 'source_text':text,
                           'metadata':_address_metadata(value,target)}], [target])
    if re.search(r'\bđổi\s+(?:điểm đón|điểm đến)\s+(?:sang|thành)\b', text, re.I):
        return None

    def answer(intent: str, response: str | None = None, updates: list | None = None) -> dict[str, Any]:
        return {"intents": [intent], "primary_intent": intent, "extracted_slots": updates or [], "addressed_slots": targets, "clarification_response": response, "confidence": 1.0}

    asking = last.get("action_type") in {"ask_slot", "clarify_address", "confirm_slots", "confirm_booking", "confirm_cancel"} or kind == "support_choice"
    operator_negative = re.search(r"\b(?:không|đừng)\s+(?:cần\s+|muốn\s+)?(?:chuyển(?: máy)?(?:\s+(?:cho\s+)?(?:tổng đài viên|nhân viên|người thật))?|gặp(?:\s+(?:tổng đài viên|nhân viên|người thật))?|tổng đài viên|nhân viên|người thật)", low)
    if re.search(r"\b(?:chuyển máy|chuyển cuộc gọi|tổng đài viên|người thật|nhân viên)\b", low) and not operator_negative:
        return answer("request_operator")
    if asking and len(targets) == 1 and (last.get("action_type") in {"clarify_address", "confirm_slots"} or kind == "support_choice"):
        from src.services.address_refinement import clean_address_detail
        from src.services.nlu.rules import _focused_address_reply
        detail = text
        if operator_negative:
            detail = text[:operator_negative.start()] + text[operator_negative.end():]
        # An inability/refusal can coexist with a useful positive address clause.
        if re.match(r"^(?:dạ\s+)?(?:(?:tôi|mình|em)\s+)?(?:không biết|không nhớ|không rõ|không muốn|từ chối)", detail, re.I):
            tail = re.search(r"(?:[,;]|\b(?:nhưng|mà))\s*(.+)$", detail, re.I)
            if not tail:
                tail = re.search(r"\b(?:ở|tại)\s+(?!đâu\b)(.+)$", detail, re.I)
            detail = tail.group(1) if tail else ""
        detail = clean_address_detail(detail)
        if detail and detail != text and not re.fullmatch(r"(?:đúng|đúng rồi|phải|sai|không|không phải|không đúng|rồi|cả hai|cả hai đều sai)", detail, re.I):
            reply = _focused_address_reply({**context, "user_text": detail})
            if reply and reply.get("extracted_slots"):
                for update in reply["extracted_slots"]:
                    update["source_text"] = text
                return reply
    if text == TIMEOUT_MESSAGE or (asking and re.search(r"\b(?:không biết|không nhớ|chưa biết|không rõ|không trả lời được|không chọn|tùy em|tuỳ em|cái nào cũng được|chỗ nào cũng được)\b", low)):
        return answer("unclear", "unknown")
    continuation = low
    if operator_negative:
        continuation = (low[:operator_negative.start()] + low[operator_negative.end():]).strip(" ,;")
    if kind == "support_choice" and re.fullmatch(r"(?:dạ\s+)?(?:(?:tôi|mình|em|cho tôi)\s+)?(?:muốn\s+)?(?:tiếp tục(?: cuộc gọi)?|nói rõ|cung cấp thêm thông tin|nói thêm)(?:\s+(?:ạ|nhé|đi))?", continuation):
        return answer("confirm", "continue")
    if last.get("action_type") not in {"clarify_address", "confirm_slots"} or len(targets) != 1:
        return None
    from src.services.reply_polarity import polarity, soft_confirm
    decision = polarity(text)
    if decision:
        return answer(decision, 'reject_candidates' if decision == 'deny' and kind == 'ab' else None)
    if soft_confirm(text):
        # CONV-01: "ừm/uh" answers the address question; it is never a new place. A/B choices need a real answer.
        return answer("unclear") if kind == "ab" else answer("confirm")
    if kind == "ab":
        ordinal = re.fullmatch(r"(?:dạ\s+)?(?:(?:tôi|mình|em)\s+)?(?:chọn\s+)?(?:(?:địa điểm|vị trí|phương án|cái|số)\s+)?(thứ 1|thứ 2|1|2|a|b|một|hai|đầu tiên|thứ nhất|thứ hai|đầu|sau)(?:\s+(?:ạ|nhé))?", low)
        if ordinal:
            return answer("unclear")
    return None


def bind_address_confirmation(context: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Bind an explicit approval clause to the delivered address, independently of new slots.

    Runs after whole-turn extraction; never calls a provider or infers approval
    from an address update. Model-v2 owns its separate reference contract.
    """
    from src.services.reply_polarity import polarity
    from src.services.utterance import clauses
    result = {**result, 'address_confirmation': None}
    if 'confirm' not in result.get('intents', []) or set(result['intents']).intersection({'deny', 'cancel'}):
        return result
    parts = clauses(str(context.get('user_text') or ''))
    if not parts or polarity(parts[0]) != 'confirm':
        return result
    presented = context.get('presented_question')
    revision = context.get('booking_revision', 0)
    if 'presented_question' in context:
        if not presented or presented.get('booking_revision') != revision:
            return result
        last = presented.get('action') or {}
    else:
        last = context.get('last_bot_action') or {}
    targets = last.get('target_slots') or []
    if last.get('action_type') not in {'confirm_slots', 'clarify_address'} or len(targets) != 1:
        return result
    target = targets[0]
    if target not in {'pickup', 'destination'} and not target.startswith('stopovers:'):
        return result
    updates = result.get('extracted_slots') or []
    updated_targets = {u['slot_name'] for u in updates}
    if target in updated_targets or (target.startswith('stopovers:') and 'stopovers' in updated_targets):
        return result  # A correction to this address takes priority over approval.
    kind = (last.get('metadata') or {}).get('type')
    if kind == 'bridge_candidates':
        selected = focused_reply({**context, 'last_bot_action': last, 'user_text': parts[0]})
        if not selected or not selected.get('extracted_slots'):
            return result
        result['extracted_slots'] = [*updates, *selected['extracted_slots']]
    result['address_confirmation'] = {'target': target, 'booking_revision': revision,
        'response_id': (presented or {}).get('response_id')}
    return result


def reduce_confirmation(slots: dict[str, Any], state: dict[str, Any], replaced: set[str]) -> None:
    last = state.get("last_bot_action") or {}
    kind = (last.get("metadata") or {}).get("type")
    intents = set(state.get("intents") or [])
    if state.get("clarification_response") in {"unknown", "continue"}:
        return
    if last.get("action_type") not in {"confirm_slots", "clarify_address"}:
        return
    for target in last.get("target_slots") or []:
        if target in replaced or (target not in {"pickup", "destination"} and not target.startswith("stopovers:")):
            continue
        slot = get_target(slots, target)
        if "deny" in intents:
            slot["requires_confirmation"] = False
            slot["status"] = "needs_clarification"
            if kind == "confirm_area":
                fresh = empty_address_slot()
                fresh.update(raw=slot.get("raw"), status="needs_clarification", clarification_kind="not_found")
                set_target(slots, target, fresh)
            else:
                slot['candidates'] = []
                slot['coords'] = None
                slot['place_id'] = None
                slot["clarification_kind"] = "support_choice"
        elif "confirm" in intents:
            if kind == 'confirm_place':
                slot.update(status='needs_clarification', requires_confirmation=False, clarification_kind='need_ward')
            elif kind == "confirm_area":
                name = slot.get("requested_name") or ""
                if not name or input_level(name, slot) != "place":
                    slot.update(clarification_kind="need_place", requires_confirmation=False, status="needs_clarification")
                else:
                    slot.update(address_name=name, formatted=compose_driver_address(name, slot["components"]), customer_composed=True, requires_confirmation=True, clarification_kind="confirm_composed", status="extracted")
                    slot["note"] = "Địa chỉ do khách xác nhận; tọa độ chỉ tham chiếu khu vực phục vụ."
            elif kind in {"proposed_address", "confirm_composed"} and has_full_address(slot) and slot.get("service_area_allowed"):
                slot["requires_confirmation"] = False
                if slot.get("needs_pickup_detail"):
                    slot.update(status="needs_clarification", clarification_kind="pickup_detail")
                else:
                    slot.update(status="confirmed", clarification_kind=None)
            elif kind == "ab":
                slot.update(status="needs_clarification", clarification_kind="support_choice")
