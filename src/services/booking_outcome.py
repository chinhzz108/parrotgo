"""Render a committed booking consistently for speech, UI and restoration."""
from copy import deepcopy
from uuid import uuid4
import hashlib


def customer_reference(booking_id, salt=0):
    """Stable customer reference; uniqueness is enforced by SQLite persistence."""
    digest = hashlib.sha256(f'{booking_id}:{salt}'.encode('utf-8')).hexdigest()[:12].upper()
    return f'PG-{digest}'


def booking_outcome(state, booking_id, reference=None):
    if not booking_id or state.get('booking_status') != 'booked':
        return {}
    scheduled = ((state.get('booking_slots') or {}).get('pickup_time') or {}).get('value') != 'now'
    reference = reference or customer_reference(booking_id)
    text = ('Dạ em đã lưu yêu cầu đặt xe' + (' theo giờ hẹn' if scheduled else '')
            + f' của mình thành công ạ. Mã tham chiếu của mình là {reference}. '
            'Nhân viên điều phối sẽ xác nhận khả năng phục vụ; hiện chưa có tài xế được phân công ạ.')
    if state.get('response_language') == 'en':
        from src.services.language import outcome_en
        text = outcome_en(reference, scheduled)
    previous = state.get('response_plan') or []
    response_id = previous[0].get('response_id') if previous else None
    messages = deepcopy(state.get('messages') or [])
    if messages and messages[-1].get('role') == 'bot':
        messages[-1]['content'] = text
    return {'final_response_text': text, 'booking_reference': reference, 'messages': messages,
            'response_plan': [{'kind': 'answer', 'text': text, 'response_id': response_id or uuid4().hex}],
            'presented_question': None, 'resume_after_answer': False,
            'pending_suggestion': None, 'deferred_suggestion': None}
