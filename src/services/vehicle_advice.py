"""Vehicle questions are advice, never implicit booking changes."""

import re
from typing import Any

from src.core.validators import vehicle_capacities
from src.services.templates import VEHICLE_DISPLAY

CARS = ("oto_4_cho", "oto_7_cho")
CAR_PATTERN = re.compile(r"\b(?:xe\s+|ô tô\s+)?(4|bốn|7|bảy)\s+chỗ\b", re.I)
QUESTION = re.compile(r"\?|\b(?:bao nhiêu|mấy người|mấy khách|giá|cước|xe nào|ô tô nào|loại (?:xe|ô tô) nào|(?:những|các|mấy) loại (?:xe|ô tô)|loại xe gì|loại ô tô gì|xe gì|ô tô gì|mấy chỗ|được không|có .+ không|ở đâu|ở chỗ nào|sức chứa|chở được|hút thuốc|hành lý|thú cưng)\b", re.I)
REQUEST = re.compile(
    r"\b(?:chọn|lấy|đặt|đổi(?:\s+sang)?|muốn(?:\s+đi)?)\s+(?:loại\s+)?(?:xe\s+|ô tô\s+)?(?:4|bốn|7|bảy)\s+chỗ\b|"
    r"\b(?:đón(?:\s+(?:tôi|mình|em))?\s+(?:ở|tại)|(?:tôi|mình|em)\s+(?:đang\s+)?ở|cho\s+(?:tôi|mình|em)\s+đi|"
    r"đổi\s+(?:điểm đón|điểm đến)\s+(?:sang|thành)|ghi nhận|ghi chú|lưu ý|dặn tài xế|từ\s+.+\s+(?:đến|sang))\b", re.I,
)


def asked_vehicles(text: str) -> list[str]:
    return list(dict.fromkeys("oto_4_cho" if m[1] in {"4", "bốn"} else "oto_7_cho" for m in CAR_PATTERN.finditer(text.lower())))


def passenger_count(text: str) -> int | None:
    match = re.search(r"\b(\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)\s*(?:người|khách|hành khách)\b", text.lower())
    if not match:
        return None
    token = match[1]
    return int(token) if token.isdigit() else ["một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười"].index(token) + 1


def stated_passengers(text: str) -> int | None:
    """Exclude hypothetical capacity questions, retain adjacent actual party size."""
    clauses = re.split(r'[,;.!?]|\b(?:nhưng|thực tế|còn)\b', text, flags=re.I)
    values = [passenger_count(part) for part in clauses if not re.search(r'\b(?:nếu|giả sử|giả định)\b', part, re.I)
              and re.search(r'\b(?:ghi nhận|(?:tôi|mình|chúng tôi)\s+(?:đi|có))\b', part, re.I)]
    return next((value for value in reversed(values) if value is not None), None)


def question_text(text: str) -> str:
    """Exclude explicit booking clauses from the question's vehicle scope."""
    from src.services.utterance import question_clauses
    from src.services.utterance import booking_request
    if not booking_request(text):
        return text
    questions = question_clauses(text)
    return " ".join(questions) or text


def pure_information_question(text: str) -> bool:
    from src.services.utterance import booking_request
    return bool(QUESTION.search(text) and not booking_request(text))


def vehicle_question(text: str) -> bool:
    return bool(QUESTION.search(text) and (
        CAR_PATTERN.search(text) or re.search(
            r"\b(?:loại (?:xe|ô tô)|(?:xe|ô tô) nào|(?:xe|ô tô) gì|mấy chỗ|(?:những|các|mấy) loại (?:xe|ô tô))\b",
            text, re.I,
        )
    ))


def answer_vehicle_question(query: str, slots: dict, faq_client: Any) -> dict | None:
    text = question_text(query)
    from src.services.vehicle_policy import PATTERN
    if PATTERN.search(text) and QUESTION.search(text) and not re.search(r'\b(?:ga|bến|mang|chở|gửi|dắt|hành lý)\b',text,re.I):
        return {'category':'static_faq','success':True,
                'answer_text':'Tổng đài hiện chỉ hỗ trợ đặt ô tô bốn chỗ và bảy chỗ ạ.',
                'source':'vehicle_policy','metadata':{}}
    if not vehicle_question(text) or re.search(r"\b(?:đang chọn|đã chọn|đã đặt)\b", text, re.I):
        return None
    named = asked_vehicles(text)
    count = passenger_count(text)
    if count is None and re.search(r'xe nào|loại xe nào|phù hợp', text, re.I):
        count = slots.get('passengers', {}).get('value')
    limits = vehicle_capacities()
    capacity = bool(re.search(r"\b(?:sức chứa|chở|mấy người|bao nhiêu người|mấy khách)\b", text, re.I)) or count is not None
    fare = bool(re.search(r"\b(?:giá|cước|tiền|phí)\b", text, re.I))
    policy = bool(re.search(r"\b(?:hút thuốc|thú cưng|hành lý|trẻ em|ghế trẻ|xe lăn)\b", text, re.I))
    selected = slots.get("vehicle_type", {}).get("value")
    implicit = [selected] if selected in CARS and re.search(r"\b(?:xe này|loại xe này)\b", text, re.I) else list(CARS)
    vehicles = named or ([next((v for v in CARS if count <= limits[v]), "")] if count is not None else implicit)
    vehicles = [v for v in vehicles if v]
    suitable = [v for v in vehicles if count is None or 0 < count <= limits[v]]
    parts = []
    source = "vehicle_capacity_config"
    success = True
    detail = {}
    if count is not None and not vehicles:
        parts.append("Dạ một xe trong các loại xe hiện có không đủ sức chứa cho số hành khách này ạ.")
    elif capacity:
        for vehicle in vehicles:
            label = VEHICLE_DISPLAY[vehicle]
            if count is not None and (count <= 0 or count > limits[vehicle]):
                parts.append(f"Dạ {label} tối đa {limits[vehicle]} hành khách, không đủ sức chứa cho {count} người ạ.")
            elif count is not None:
                parts.append(f"Dạ với {count} người, mình có thể đi {label}, tối đa {limits[vehicle]} hành khách ạ.")
            else:
                parts.append(f"Dạ {label} tối đa {limits[vehicle]} hành khách ạ.")
    if fare or policy:
        for vehicle in vehicles:
            # An explicit vehicle must override the booking vehicle for retrieval.
            result = faq_client.search_faq_policy(text, vehicle_type=vehicle, strict_vehicle=True)
            parts.append(result["answer_text"])
            source = result["source"]
            success = success and result["success"]
            detail.update(result.get("metadata") or {})
    elif not capacity:
        parts.append("Dạ tổng đài hỗ trợ " + " và ".join(VEHICLE_DISPLAY[v] for v in vehicles) + " ạ.")
        result = faq_client.search_faq_policy(text, vehicle_type=named[0] if len(named) == 1 else None)
        if result.get("success"):
            source = result["source"]
            detail.update(result.get("metadata") or {})
    return {
        "category": "static_faq", "success": success,
        "answer_text": " ".join(dict.fromkeys(parts)), "source": source,
        "metadata": {**detail, "type": "vehicle_advice", "answered_vehicles": vehicles,
                     "suitable_vehicles": suitable, "advice_passengers": count,
                     "suggestion_eligible": bool(named) or capacity or not (fare or policy)},
    }
