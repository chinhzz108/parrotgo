"""Commit a turn before reporting a successful or terminal outcome."""

import copy
import sqlite3
from uuid import uuid4
from typing import Any, Dict
from src.core.state import ParrotGoGraphState
from src.core.validators import CORE_SLOTS, addresses_serviceable, addresses_verified
from src.db.sqlite_manager import PersistenceError, get_default_db_manager


def persistence_node(state: ParrotGoGraphState, db_manager=None) -> Dict[str, Any]:
    manager = db_manager or get_default_db_manager()
    candidate = copy.deepcopy(state)
    if candidate.get("booking_status") == "booking_pending" and not addresses_verified(candidate.get("booking_slots")):
        # PR-06M defence in depth: an address whose detail was never verified is not booked, whatever
        # path set booking_pending. The request goes to an operator with its status stated, not as a booking.
        from src.config import settings
        if settings.DASHBOARD_ENABLED:
            text = ("Dạ địa chỉ này em chưa xác minh được trên bản đồ nên chưa xác nhận chuyến. "
                    "Em chuyển tổng đài viên hỗ trợ mình ạ.")
            status = "operator_required"
        else:
            # PR-08E: no operator queue in this deployment, so no handoff is promised or recorded.
            text = ("Dạ địa chỉ này em chưa xác minh được trên bản đồ nên chưa xác nhận chuyến. "
                    "Anh/chị vui lòng kiểm tra lại địa chỉ giúp em ạ.")
            status = "collecting"
        candidate.update(booking_status=status, is_terminal=False, final_response_text=text,
                         address_verification_block=True)
        messages = candidate.get("messages") or []
        if messages and messages[-1].get("role") == "bot":
            messages[-1]["content"] = text
    if candidate.get("booking_status") == "booking_pending" and not addresses_serviceable(candidate.get("booking_slots")):
        # PR-08D defence in depth: an address outside (or not provably inside) the pilot scope is never booked.
        from src.services.templates import out_of_area_text
        text = out_of_area_text()
        candidate.update(booking_status="collecting", is_terminal=False, final_response_text=text, service_area_block=True)
        messages = candidate.get("messages") or []
        if messages and messages[-1].get("role") == "bot":
            messages[-1]["content"] = text
    from src.services.contact_capture import contact_missing
    if candidate.get("booking_status") == "booking_pending" and contact_missing(candidate):
        # AUTH-01 defence in depth: no booking without the customer's own contact number.
        from src.services.templates import RESPONSE_TEMPLATES
        text = RESPONSE_TEMPLATES["ask_contact"]
        candidate.update(booking_status="collecting", is_terminal=False, final_response_text=text, contact_block=True,
                         last_bot_action={"action_type": "general_reply", "target_slots": [], "status": "collecting",
                                          "metadata": {"type": "ask_contact"}})
        messages = candidate.get("messages") or []
        if messages and messages[-1].get("role") == "bot":
            messages[-1]["content"] = text
    if candidate.get("booking_status") == "booking_pending":
        candidate["booking_status"] = "booked"
        candidate["is_terminal"] = True
    try:
        result = manager.persist_turn(candidate)
    except (PersistenceError, sqlite3.Error):
        status = state.get("booking_status", "collecting")
        if status in {"booking_pending", "booked"}:
            status = "confirming"
            action = {
                "action_type": "confirm_booking", "target_slots": list(CORE_SLOTS),
                "metadata": {"booking_revision": state.get("booking_revision", 0)},
            }
            text = "Dạ hiện tại em chưa lưu được yêu cầu. Mình xác nhận lại để em thử lưu một lần nữa ạ."
        elif status == "canceled":
            status = "cancel_pending"
            action = {"action_type": "confirm_cancel", "target_slots": [], "metadata": {}}
            text = "Dạ em chưa lưu được việc hủy yêu cầu. Mình xác nhận lại giúp em ạ."
        else:
            status = "collecting" if status == "operator_required" else status
            action = state.get("last_bot_action")
            text = "Dạ em chưa lưu được thông tin, thông tin vẫn được giữ trong phiên này. Mình thử lại giúp em ạ."
        messages = copy.deepcopy(state.get("messages", []))
        if messages and messages[-1].get("role") == "bot":
            messages[-1]["content"] = text
        response_id = uuid4().hex
        return {
            "booking_status": status, "is_terminal": False,
            "last_bot_action": action, "final_response_text": text,
            "messages": messages, "persistence_error": "commit_failed",
            "response_plan": [{'kind':'question' if status in {'confirming','cancel_pending'} else 'answer', 'text':text, 'response_id':response_id}],
            "presented_question": {'text':text, 'action':action, 'booking_revision':state.get('booking_revision',0),
                                   'response_id':response_id} if status in {'confirming','cancel_pending'} else None,
            "pending_suggestion": None, "deferred_suggestion": None, "resume_after_answer": False,
        }
    out = {
        **{k: v for k, v in result.items() if k != 'booking_id'},
        "booking_id": result.get("booking_id"),
        "booking_status": candidate["booking_status"],
        "is_terminal": candidate.get("is_terminal", False),
        "persistence_error": None,
    }
    if candidate.get("address_verification_block") or candidate.get("service_area_block"):
        out.update(booking_id=None, final_response_text=candidate["final_response_text"], messages=candidate.get("messages", []))
    if candidate.get("contact_block"):
        out.update(booking_id=None, final_response_text=candidate["final_response_text"], messages=candidate.get("messages", []),
                   last_bot_action=candidate["last_bot_action"], presented_question=None,
                   response_plan=[{'kind': 'question', 'text': candidate["final_response_text"], 'response_id': uuid4().hex}])
    return out
