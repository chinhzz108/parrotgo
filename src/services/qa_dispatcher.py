"""QA Dispatcher: handles state inspection, dynamic route/weather tools, and static FAQ."""

import math
import re
from typing import Optional

from src.core.state import BookingSlots, QAResponse
from src.core.time_utils import format_pickup_time_display, valid_coords
from src.db.chroma_client import chroma_faq_client
from src.services.templates import VEHICLE_DISPLAY, render_address_speech, render_optional_summary
from src.services.nlu.rules import is_booking_guidance_question


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers."""
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def inspect_session_state(query: str, slots: BookingSlots, timezone: str = "Asia/Ho_Chi_Minh") -> Optional[QAResponse]:
    """Inspect and answer queries regarding current conversation booking state."""
    q_low = query.lower()
    if is_booking_guidance_question(q_low):
        return None

    # Destination query
    if any(k in q_low for k in ["đi đâu", "đến đâu", "điểm đến", "chở đến đâu"]):
        dest = slots.get("destination", {})
        status = dest.get("status", "empty")
        addr_str = render_address_speech(dest, "destination")
        if status == "empty":
            ans = "Dạ mình chưa cung cấp điểm đến ạ."
        elif status == "needs_clarification":
            ans = f"Dạ điểm đến em đang ghi nhận là {addr_str} nhưng cần làm rõ thêm ạ."
        else:
            ans = f"Dạ điểm đến mình đã chọn là {addr_str} ạ."
        return {
            "category": "session_state",
            "success": True,
            "answer_text": ans,
            "source": "session_state",
            "metadata": {"slot": "destination"},
        }

    # Pickup query
    if any(k in q_low for k in ["đón ở đâu", "điểm đón", "đón tại đâu"]):
        pickup = slots.get("pickup", {})
        status = pickup.get("status", "empty")
        addr_str = render_address_speech(pickup, "pickup")
        if status == "empty":
            ans = "Dạ mình chưa cung cấp điểm đón ạ."
        elif status == "needs_clarification":
            ans = f"Dạ điểm đón em đang ghi nhận là {addr_str} nhưng cần làm rõ thêm ạ."
        else:
            ans = f"Dạ điểm đón mình đã chọn là {addr_str} ạ."
        return {
            "category": "session_state",
            "success": True,
            "answer_text": ans,
            "source": "session_state",
            "metadata": {"slot": "pickup"},
        }

    # Vehicle query
    from src.services.vehicle_advice import vehicle_question
    if vehicle_question(query) and not re.search(r"\b(?:đang chọn|đã chọn|đã đặt)\b", query, re.I):
        return None
    vehicle_policy_question = any(k in q_low for k in [
        "giá", "cước", "tính tiền", "phí", "hút thuốc", "thuốc lá", "thú cưng", "hành lý",
    ])
    if not vehicle_policy_question and ("xe gì" in q_low or ("loại xe" in q_low and not any(k in q_low for k in ["nào", "có những", "có loại", "những loại", "mấy", "bao nhiêu", "các"]))):
        v_slot = slots.get("vehicle_type", {})
        v_code = v_slot.get("value")
        if v_code:
            ans = f"Dạ mình đang chọn {VEHICLE_DISPLAY.get(v_code, 'xe')} ạ."
        else:
            ans = "Dạ mình chưa chọn loại xe ạ."
        return {
            "category": "session_state",
            "success": True,
            "answer_text": ans,
            "source": "session_state",
            "metadata": {"slot": "vehicle_type"},
        }

    # Repeat entire trip
    if any(k in q_low for k in ["đọc lại", "nhắc lại", "thông tin chuyến"]):
        p_addr = render_address_speech(slots.get("pickup", {}), "pickup")
        d_addr = render_address_speech(slots.get("destination", {}), "destination")
        v_code = slots.get("vehicle_type", {}).get("value")
        v_disp = VEHICLE_DISPLAY.get(v_code, "xe chưa chọn")
        t_disp = format_pickup_time_display(slots.get("pickup_time", {}), timezone)
        ans = (
            f"Dạ chuyến đi của mình hiện gồm: đón tại {p_addr}, "
            f"đến {d_addr}, {v_disp}, {t_disp}{render_optional_summary(slots)} ạ."
        )
        return {
            "category": "session_state",
            "success": True,
            "answer_text": ans,
            "source": "session_state",
            "metadata": {"type": "trip_summary"},
        }

    if any(k in q_low for k in ["đón lúc mấy", "giờ đón", "thời gian đón"]):
        ans = "Dạ thời gian mình đã chọn là " + format_pickup_time_display(slots.get("pickup_time", {}), timezone) + " ạ."
        return {"category": "session_state", "success": True, "answer_text": ans, "source": "session_state", "metadata": {"slot": "pickup_time"}}
    if "mấy người" in q_low or "bao nhiêu người" in q_low:
        count = slots.get("passengers", {}).get("value")
        ans = f"Dạ em đã ghi nhận {count} hành khách ạ." if count else "Dạ mình chưa cung cấp số hành khách ạ."
        return {"category": "session_state", "success": True, "answer_text": ans, "source": "session_state", "metadata": {"slot": "passengers"}}
    return None


def execute_route_qa_tool(query: str, slots: BookingSlots) -> Optional[QAResponse]:
    """Estimate distance and duration between pickup and destination."""
    q_low = query.lower()

    # Dispatch/pickup ETA is different from the duration of the passenger trip.
    if re.search(r"tài xế.*(?:tới|đến|đón)|(?:bao giờ|khi nào|bao lâu).*(?:xe.*(?:tới|đến đón)|tài xế)|xe.*(?:tới đón|đến đón)", q_low):
        return {"category": "dynamic_tool", "success": False, "answer_text": "Dạ em chưa có thông tin tài xế được phân công nên chưa xác định được lúc xe đến đón ạ.", "source": "pickup_eta_unavailable", "metadata": {"reason": "dispatch_not_integrated"}}

    # Route estimation keywords
    if any(k in q_low for k in ["bao xa", "bao lâu", "mấy cây", "mấy km", "mấy phút", "khoảng cách"]) or re.search(r'bao nhiêu\s*(?:km|ki lô mét|kilômét|cây số|phút)', q_low):
        p_coords = slots.get("pickup", {}).get("coords")
        d_coords = slots.get("destination", {}).get("coords")

        if not valid_coords(p_coords) or not valid_coords(d_coords) or any(slots.get(name, {}).get("requires_confirmation") or slots.get(name, {}).get("status") == "needs_clarification" for name in ["pickup", "destination"]):
            return {
                "category": "dynamic_tool",
                "success": False,
                "answer_text": "Dạ hiện tại em chưa ước tính được quãng đường và thời gian cho tuyến này ạ.",
                "source": "route_tool",
                "metadata": {"reason": "missing_coords"},
            }

        # Calculate great-circle distance with road factor 1.3
        straight_km = haversine_distance_km(
            p_coords["lat"], p_coords["lng"], d_coords["lat"], d_coords["lng"]
        )
        est_km = max(straight_km * 1.3, 1.0)
        # Average speed 25 km/h in city
        est_mins = max(est_km / 25.0 * 60.0, 5.0)

        min_km = math.floor(est_km * 0.95)
        max_km = math.ceil(est_km * 1.15)
        min_mins = math.floor(est_mins)
        max_mins = math.ceil(est_mins * 1.4)

        ans = (
            f"Dạ em ước tính sơ bộ quãng đường khoảng từ {min_km} đến {max_km} cây số, "
            f"thời gian di chuyển dự kiến khoảng {min_mins} đến {max_mins} phút "
            f"tuỳ thuộc vào tình hình giao thông thực tế ạ."
        )
        return {
            "category": "dynamic_tool",
            "success": True,
            "answer_text": ans,
            "source": "route_tool",
            "metadata": {
                "distance_km_range": [min_km, max_km],
                "duration_min_range": [min_mins, max_mins],
            },
        }

    # Weather tool
    if any(k in q_low for k in ["thời tiết", "mưa", "nắng"]):
        return {
            "category": "dynamic_tool",
            "success": False,
            "answer_text": "Dạ hiện tại em chưa có thông tin thời tiết cho khu vực này ạ.",
            "source": "weather_tool",
            "metadata": {"reason": "not_integrated"},
        }

    return None


def extract_place_from_location_query(query: str) -> Optional[str]:
    """Extract target place name from casual location questions like 'X ở đâu?'."""
    q = query.strip()
    low = q.lower()
    if not re.search(
        r"\b(?:ở đâu|ở chỗ nào|nằm ở đâu|nằm tại đâu|nằm ở chỗ nào|ở đoạn nào|ở khu nào|ở vị trí nào|ở địa chỉ nào|thuộc phường nào|thuộc quận nào|thuộc tỉnh nào|địa chỉ ở đâu)\b",
        low,
    ):
        return None
    # Strip polite prefixes
    cleaned = re.sub(
        r"^(?:dạ\s+|cho\s+(?:(?:tôi|em|anh|chị|mình)\s+)?hỏi(?:\s+xem|\s+với)?\s+|hỏi\s+xem\s+|hỏi\s+tí\s+|hỏi\s+chút\s+|tìm\s+(?:giúp|hộ)\s+|tra\s+(?:giúp|hộ|cứu)\s+)",
        "",
        q,
        flags=re.IGNORECASE,
    )
    # Strip question marker and trailing text
    pattern = r"(?:\s+(?:ở đâu|ở chỗ nào|nằm ở đâu|nằm tại đâu|nằm ở chỗ nào|ở đoạn nào|ở khu nào|ở vị trí nào|ở địa chỉ nào|thuộc phường nào|thuộc quận nào|thuộc tỉnh nào|địa chỉ ở đâu))\b.*$"
    place = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()
    place = re.sub(
        r"\s+(?:nhỉ|vậy|thế|em|anh|chị|ạ|nha|nhé|hả|ha|đấy|đó|\?)*$",
        "",
        place,
        flags=re.IGNORECASE,
    ).strip(" ?,.!")
    return place if len(place) >= 2 else None


def execute_place_lookup_qa_tool(
    query: str, session_city: Optional[str] = None
) -> Optional[QAResponse]:
    """Lookup address/location via local cache and Vietmap API when customer asks casual location questions."""
    place = extract_place_from_location_query(query)
    if not place:
        return None

    from src.db.in_memory_cache import geo_cache
    from src.services.admin_normalizer import normalize_to_post_merger
    from src.services.maps.client import vietmap_client

    # 1. Check local POI cache
    local_matches = geo_cache.lookup_poi_alias(place, city=session_city)
    local_matches = [loc for loc in local_matches if loc.get('verified') is True]
    fmt = None
    resolved = {}
    unambiguous = False
    if local_matches:
        loc = local_matches[0]
        fmt, _ = normalize_to_post_merger(loc.get("formatted_address"), loc.get("components"))
        resolved = {"coords": {"lat": loc.get("lat"), "lng": loc.get("lng")},
                    "components": loc.get("components") or {}, "place_id": loc.get("place_id")}
        unambiguous = len(local_matches) == 1

    # 2. Query Vietmap API if not in local cache
    if not fmt:
        try:
            res = vietmap_client.resolve_address(place, role="destination", address_city=session_city)
        except Exception:
            return {"category": "dynamic_tool", "success": False,
                    "answer_text": "Dạ hiện tại em chưa tra cứu được địa điểm này ạ.",
                    "source": "place_lookup_tool", "metadata": {"place_name": place, "reason": "api_error"}}
        resolved = res
        unambiguous = res.get("tool_status") == "SUCCESS" and not res.get("candidates")
        if res.get("tool_status") == "SUCCESS" and res.get("formatted"):
            fmt = res["formatted"]
        elif res.get("candidates"):
            from src.services.maps.candidates import _match_score
            first_cand = res["candidates"][0]
            score = _match_score(place, first_cand)
            cand_name = (first_cand.get("name") or "").lower()
            p_low = place.lower()
            if score >= 60 or p_low in cand_name or any(w in cand_name for w in p_low.split() if len(w) > 2):
                fmt = first_cand.get("formatted") or first_cand.get("name")
        elif res.get("formatted"):
            fmt = res["formatted"]

    if fmt:
        from src.services.service_area import in_service_area
        components = resolved.get("components") or {}
        allowed = in_service_area(resolved.get("coords"), components.get("province_city"))
        fmt, _ = normalize_to_post_merger(fmt, None)
        if fmt.lower().startswith(place.lower()):
            ans = f"Dạ {fmt} ạ."
        else:
            ans = f"Dạ {place} ở {fmt} ạ."
        if not unambiguous:
            ans = f"Dạ em tìm thấy địa điểm có thể phù hợp là {fmt}, nhưng chưa xác định chắc chắn địa điểm mình hỏi ạ."
        elif not allowed:
            from src.core.time_utils import valid_coords
            if valid_coords(resolved.get("coords")) and components.get("province_city"):
                ans += " Địa điểm này nằm ngoài phạm vi phục vụ của tổng đài ạ."
        return {
            "category": "dynamic_tool",
            "success": True,
            "answer_text": ans,
            "source": "place_lookup_tool",
            "metadata": {"place_name": place, "formatted_address": fmt,
                         "place_id": resolved.get("place_id"), "coords": resolved.get("coords"),
                         "components": components, "suggestion_allowed": unambiguous and allowed,
                         "unambiguous": unambiguous, "service_area_allowed": allowed},
        }

    return {
        "category": "dynamic_tool",
        "success": False,
        "answer_text": f"Dạ em tra cứu nhưng chưa tìm thấy địa chỉ của {place} ạ.",
        "source": "place_lookup_tool",
        "metadata": {"place_name": place, "reason": "not_found"},
    }


def handle_chitchat(query: str) -> Optional[QAResponse]:
    """Provide natural persona and greeting answers for casual queries."""
    q_low = query.lower().strip()
    if any(k in q_low for k in ["bạn là ai", "em là ai", "mày là ai", "bạn tên gì", "em tên gì", "tên bạn là gì"]):
        return {
            "category": "chit_chat",
            "success": True,
            "answer_text": "Em là trợ lý ảo đặt xe ParrotGo ạ.",
            "source": "chit_chat",
            "metadata": {"type": "identity"},
        }
    from src.services.utterance import is_greeting
    if is_greeting(query):
        return {
            "category": "chit_chat",
            "success": True,
            "answer_text": "Em nghe rõ ạ.",
            "source": "chit_chat",
            "metadata": {"type": "greeting"},
        }
    return None


def _dispatch_one(
    user_text: str,
    slots: BookingSlots,
    session_city: Optional[str] = None,
    timezone: str = "Asia/Ho_Chi_Minh",
) -> QAResponse:
    """Route questions across session state, dynamic tools, and Chroma FAQ."""
    from src.services.service_area import coverage_answer
    answer = coverage_answer(user_text)
    if answer:
        return {'category':'static_faq','success':True,'answer_text':answer,'source':'service_area_policy','metadata':{}}
    if re.search(r'(?:đặt|đi|hỗ trợ|có).*(?:máy bay|tàu hỏa|tàu hoả|xe máy|xe buýt)', user_text, re.I) and not re.search(r'ga|mang|chở|gửi|hành lý', user_text, re.I):
        return {'category':'static_faq','success':True,'answer_text':'Tổng đài hiện chỉ hỗ trợ đặt ô tô bốn chỗ và bảy chỗ ạ.', 'source':'vehicle_policy','metadata':{}}
    # 0. Chit-chat / Persona
    chitchat_res = handle_chitchat(user_text)
    if chitchat_res:
        return chitchat_res

    # 1. State inspection
    from src.services.vehicle_advice import question_text, asked_vehicles
    query = question_text(user_text)
    if re.search(r'\b(?:vali|va li|va-li)\b', query, re.I) and 'hành lý' not in query.lower():
        query += ' (hành lý)'
    state_res = inspect_session_state(query, slots, timezone)
    if state_res:
        return state_res

    from src.services.vehicle_advice import answer_vehicle_question
    vehicle_res = answer_vehicle_question(query, slots, chroma_faq_client)
    if vehicle_res:
        return vehicle_res

    # 2. Dynamic route tools
    if re.search(r'(?:tổng\s+(?:tiền|cước)|hết\s+bao nhiêu|bao nhiêu\s+tiền.*(?:chuyến|đến)|(?:chuyến|đến).*(?:bao nhiêu\s+tiền|hết\s+bao nhiêu))', query, re.I):
        return {'category': 'dynamic_tool', 'success': False, 'answer_text': 'Em chưa có giá tổng cho chuyến này. Em có thể cung cấp đơn giá đã duyệt; tổng đài viên có thể hỗ trợ thêm ạ.', 'source': 'total_fare_unavailable', 'metadata': {}}
    route_res = execute_route_qa_tool(query, slots)
    if route_res:
        return route_res

    # 3. Dynamic place/address lookup tool
    place_res = execute_place_lookup_qa_tool(query, session_city)
    if place_res:
        return place_res

    # 4. Static FAQ via Chroma
    vehicle = slots.get("vehicle_type", {}).get("value")
    faq_res = chroma_faq_client.search_faq_policy(query, vehicle_type=vehicle, strict_vehicle=bool(vehicle))
    # Operator FAQ snapshots may outlive a policy release. Never let an old
    # coverage answer reintroduce the retired National Assembly radius.
    if faq_res.get('success') and re.search(r'bán kính|quanh Nhà Quốc hội|giáp ranh|miền Bắc|bảy tỉnh|7 tỉnh', faq_res.get('answer_text', ''), re.I):
        from src.services.service_area import service_province_names
        return {'category': 'static_faq', 'success': True,
                'answer_text': 'Tổng đài hỗ trợ toàn bộ ' + ', '.join(service_province_names()) + ' ạ.',
                'source': 'service_area_policy', 'metadata': {}}
    answered = asked_vehicles(faq_res.get("answer_text", ""))
    if faq_res.get("success") and len(answered) > 1:
        faq_res = {**faq_res, "metadata": {**faq_res.get("metadata", {}), "type": "vehicle_advice",
                                          "answered_vehicles": answered, "suitable_vehicles": answered}}
    return faq_res


def dispatch_model_questions(tasks, slots, timezone='Asia/Ho_Chi_Minh'):
    """Execute typed question tasks. Never re-segment or reclassify user text."""
    from src.core.validators import vehicle_capacities
    from src.services.templates import render_address_speech
    answers = []
    for task in tasks:
        kind, query = task['kind'], task['source_text']
        try:
            if kind == 'state':
                target = task.get('target')
                if target in {'pickup', 'destination'}:
                    label = 'đón' if target == 'pickup' else 'đến'
                    text = f"Điểm {label} em đang ghi nhận là {render_address_speech(slots[target], target)} ạ."
                elif target == 'pickup_time':
                    from src.core.time_utils import format_pickup_time_display
                    text = 'Giờ đón em đang ghi nhận là ' + format_pickup_time_display(slots['pickup_time'], timezone) + ' ạ.'
                elif target == 'vehicle_type':
                    text = 'Em đang ghi nhận ' + VEHICLE_DISPLAY.get(slots['vehicle_type'].get('value'), 'loại xe chưa chọn') + ' ạ.'
                elif target == 'passengers':
                    count = slots['passengers'].get('value')
                    text = f'Em đang ghi nhận {count} hành khách ạ.' if count else 'Mình chưa cung cấp số hành khách ạ.'
                else:
                    text = 'Điểm đón: ' + render_address_speech(slots['pickup'], 'pickup') + '. Điểm đến: ' + render_address_speech(slots['destination'], 'destination') + '.'
                answer = {'success': True, 'answer_text': text, 'source': 'session_state', 'metadata': {'slot': target}}
            elif kind == 'capacity':
                vehicles = task.get('vehicles') or ([slots['vehicle_type']['value']] if slots['vehicle_type'].get('value') in VEHICLE_DISPLAY else ['oto_4_cho', 'oto_7_cho'])
                limits = vehicle_capacities()
                text = ' '.join(f'{VEHICLE_DISPLAY[v]} tối đa {limits[v]} hành khách.' for v in vehicles)
                count = task.get('party_size')
                suitable = [v for v in vehicles if count is None or 0 < count <= limits[v]]
                answer = {'success': True, 'answer_text': text, 'source': 'vehicle_capacity_config',
                          'metadata': {'type': 'vehicle_advice', 'answered_vehicles': vehicles, 'suitable_vehicles': suitable, 'suggestion_eligible': False}}
            elif kind == 'fare' and task.get('fare_kind') == 'total':
                answer = {'success': False, 'answer_text': 'Em chưa có giá tổng cho chuyến này. Tổng đài viên có thể hỗ trợ thêm ạ.', 'source': 'total_fare_unavailable', 'metadata': {}}
            elif kind == 'route':
                canonical = {'distance': 'Khoảng cách bao xa?', 'duration': 'Đi bao lâu?', 'pickup_eta': 'Tài xế bao lâu đến đón?', 'weather': 'Thời tiết?'}
                answer = execute_route_qa_tool(canonical[task.get('route_kind', 'distance')], slots)
            elif kind == 'place' and task.get('place'):
                answer = execute_place_lookup_qa_tool(task['place'] + ' ở đâu?')
            else:
                vehicles = task.get('vehicles') or []
                vehicle = vehicles[0] if len(vehicles) == 1 else slots.get('vehicle_type', {}).get('value')
                answer = chroma_faq_client.search_faq_policy(query, vehicle_type=vehicle, strict_vehicle=bool(vehicle))
            answer = {'category': 'static_faq', **answer}
        except Exception:
            answer = {'category': 'dynamic_tool', 'success': False, 'answer_text': 'Em chưa xử lý được phần câu hỏi này ạ.', 'source': 'question_unavailable', 'metadata': {'reason': 'tool_error'}}
        answers.append({**answer, 'question': query})
    if len(answers) == 1:
        return {**answers[0], 'metadata': {**answers[0].get('metadata', {}), 'answers': answers}}
    return {'category': 'static_faq', 'success': all(a['success'] for a in answers),
            'answer_text': ' '.join(a['answer_text'] for a in answers), 'source': 'model_questions', 'metadata': {'answers': answers}}


def dispatch_questions(user_text, slots, session_city=None, timezone='Asia/Ho_Chi_Minh', questions=None):
    """Answer every distinct question in order, sharing results within a turn."""
    from src.services.utterance import question_clauses
    from src.services.vehicle_advice import asked_vehicles
    queries = questions or question_clauses(user_text) or [user_text]
    answers, cache = [], {}
    previous_vehicles = []
    for query in queries:
        scoped_query = query
        named = asked_vehicles(query)
        if not named and previous_vehicles and re.search(r'\b(?:giá|cước|hành lý|hút thuốc|chở)\b', query, re.I):
            scoped_query = ' '.join(VEHICLE_DISPLAY[v] for v in previous_vehicles) + ' ' + query
        if named:
            previous_vehicles = named
        key = re.sub(r'\s+', ' ', scoped_query).strip(' .?!').casefold()
        if key in cache:
            continue
        try:
            answer = _dispatch_one(scoped_query, slots, session_city, timezone)
        except Exception:
            answer = {'category':'dynamic_tool', 'success':False,
                      'answer_text':'Dạ hiện tại em chưa xử lý được phần câu hỏi này ạ.',
                      'source':'question_unavailable', 'metadata':{'reason':'tool_error'}}
        cache[key] = answer
        answers.append({**answer, 'question':query})
    if len(answers) == 1:
        return {**answers[0], 'metadata':{**(answers[0].get('metadata') or {}), 'answers':answers}}
    return {'category':'static_faq', 'success':all(a['success'] for a in answers),
            'answer_text':' '.join(dict.fromkeys(a['answer_text'] for a in answers)),
            'source':'multi_question', 'metadata':{'answers':answers, 'answered_vehicles':list(dict.fromkeys(
                v for answer in answers for v in (answer.get('metadata') or {}).get('answered_vehicles', [])))}}
