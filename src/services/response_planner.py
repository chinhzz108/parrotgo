"""Choose answers and a single offered decision, independent of pending work."""

import re
from copy import deepcopy
from uuid import uuid4

from src.services.templates import render_address_speech, VEHICLE_DISPLAY
from src.services.language import confirmed_address_transition as confirmed_address_transition_en
from src.core.time_utils import format_pickup_time_display


def long_answer(text):
    # Sentence-final punctuation only; decimal prices/abbreviations are not
    # treated as individual sentences.
    return len(text.split()) > 80 or len(re.findall(r'[.!?](?:\s|$)', text)) > 3


def answer_segments(answer):
    """Group complete sentences into short playback units without truncation."""
    sentences = re.split(r'(?<=[.!?])\s+', answer['answer_text'].strip())
    result, group = [], []
    for sentence in sentences:
        if group and (len(group) >= 2 or len((' '.join(group) + ' ' + sentence).split()) > 80):
            result.append({'kind':'answer','text':' '.join(group),'question':answer.get('question')})
            group = []
        group.append(sentence)
    if group:
        result.append({'kind':'answer','text':' '.join(group),'question':answer.get('question')})
    return result


def short_question(action, state):
    kind = action.get('action_type')
    slots = state['booking_slots']
    if kind == 'confirm_booking':
        previous = state.get('presented_question') or {}
        if previous.get('action', {}).get('action_type') == kind and previous.get('booking_revision') == state.get('booking_revision', 0):
            return 'Thông tin chuyến đi vừa xác nhận đã đúng chưa ạ?'
    if kind == 'confirm_slots' and action.get('target_slots'):
        target = action['target_slots'][0]
        if target in {'pickup', 'destination'}:
            label = 'đón' if target == 'pickup' else 'đến'
            return f"Điểm {label} của mình là {render_address_speech(slots[target], target)}, đúng không ạ?"
    return None


def repeat_target(state, target):
    slots = state['booking_slots']
    if target in {'pickup', 'destination'}:
        label = 'đón' if target == 'pickup' else 'đến'
        return f"Điểm {label} em đang ghi nhận là {render_address_speech(slots[target], target)} ạ."
    if target == 'vehicle_type':
        vehicle = VEHICLE_DISPLAY.get(slots[target].get('value'), 'xe chưa chọn')
        return f'Em đang ghi nhận {vehicle} ạ.'
    if target == 'pickup_time':
        return 'Giờ đón em đang ghi nhận là ' + format_pickup_time_display(slots[target], state.get('timezone', 'Asia/Ho_Chi_Minh')) + ' ạ.'
    return ''


def _short_address_name(slot):
    value = str(slot.get('formatted') or slot.get('raw') or 'địa điểm này')
    return value.split(',', 1)[0].strip()


def confirmed_address_transition(state, action):
    """Acknowledge one confirmed address before asking about the other one."""
    if 'confirm' not in set(state.get('intents') or []):
        return None
    previous = state.get('turn_previous_action') or {}
    previous_targets = previous.get('target_slots') or []
    next_targets = action.get('target_slots') or []
    if (previous.get('action_type') not in {'confirm_slots', 'clarify_address'}
            or len(previous_targets) != 1 or len(next_targets) != 1
            or previous_targets[0] == next_targets[0]):
        return None
    target = previous_targets[0]
    if target not in {'pickup', 'destination'}:
        return None
    slot = state['booking_slots'].get(target) or {}
    if slot.get('status') != 'confirmed':
        return None
    if state.get('response_language') == 'en':
        return confirmed_address_transition_en(slot, target)
    role = 'điểm đón' if target == 'pickup' else 'điểm đến'
    return f"Dạ, em đã xác nhận {role} là {_short_address_name(slot)} ạ."


def make_response_plan(state, action, action_text, qa, suggestion):
    from src.services.booking_suggestions import render_suggestion, suggestion_valid
    control = state.get('conversation_control') or {}
    previous_plan = state.get('response_plan') or []
    previous_question = state.get('presented_question')
    answers = (qa.get('metadata') or {}).get('answers') or ([qa] if qa.get('answer_text') else [])
    answer_parts = list(dict.fromkeys(a['answer_text'] for a in answers if a.get('answer_text')))
    rate = .85 if control.get('command') == 'slow' else 1.0 if control.get('command') == 'normal' else state.get('speech_rate', 1.0)
    plan = []
    deferred = state.get('deferred_suggestion')
    if state.get('turn_suggestion_resolution') in {'accept','reject','primary'}:
        deferred = None
    if deferred and not suggestion_valid(deferred, state['booking_slots']):
        deferred = None
    kind = action.get('action_type')
    blocking = kind in {'human_handoff','confirm_cancel','inform_success','inform_canceled'} or state.get('nlu_error') or (action.get('metadata') or {}).get('type') in {'map_retry','support_choice','suggestion_choice'}
    active_suggestion = None
    offered_action = action

    if control.get('command') == 'stop' and not blocking:
        plan = [{'kind': 'answer', 'text': 'Dạ, mình cứ nói tiếp ạ.'}]
    elif control.get('command') in {'repeat', 'slow', 'normal', 'explain'} and not state.get('turn_extracted_slots') and not answer_parts and not blocking:
        target = control.get('target')
        if target:
            if target in {'fare','capacity','route','policy'}:
                patterns = {'fare':r'giá|cước', 'capacity':r'sức chứa|chở|mấy người', 'route':r'bao lâu|bao xa|quãng đường', 'policy':r'quy định|hút thuốc|hành lý|thú cưng'}
                plan = [dict(part) for part in previous_plan if part['kind'] == 'answer' and re.search(patterns[target], part.get('question') or part['text'], re.I)]
                if not plan:
                    plan = [{'kind':'answer','text':'Em chưa có phần thông tin này để đọc lại ạ.'}]
            elif previous_question and target in previous_question['action'].get('target_slots', []):
                plan = [{'kind':'question','text':previous_question['text']}]
                offered_action = previous_question['action']
                active_suggestion = state.get('pending_suggestion')
            else:
                plan = [{'kind':'answer', 'text':repeat_target(state, target)}]
        elif previous_question:
            plan = [{'kind':'question', 'text':previous_question['text']}]
            offered_action = previous_question['action']
            active_suggestion = state.get('pending_suggestion')
        elif previous_plan:
            plan = [dict(part) for part in previous_plan if part['kind'] == 'answer']
        if control.get('command') == 'explain':
            targets = action.get('target_slots') or []
            explanation = 'Em cần mình xác nhận thông tin này trước khi tiếp tục ạ.'
            if kind == 'ask_slot':
                names = {'pickup':'nơi xe đón mình','destination':'nơi mình muốn đến','vehicle_type':'loại xe mình chọn','pickup_time':'ngày và giờ xe đón mình'}
                explanation = 'Em cần biết ' + names.get(targets[0] if targets else '', 'thông tin còn thiếu') + ' ạ.'
            plan = [{'kind':'answer','text':explanation}, {'kind':'question','text':action_text}]
        if not plan:
            plan = [{'kind':'question','text':action_text}]
    else:
        if blocking:
            plan = [{'kind':'question' if '?' in action_text else 'answer','text':action_text}]
            if (action.get('metadata') or {}).get('type') == 'suggestion_choice':
                active_suggestion = state.get('pending_suggestion')
            if not state.get('nlu_error'):
                deferred = None
        else:
            plan = [part for answer in answers for part in answer_segments(answer)]
            if (state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2' and control.get('command') == 'repeat' and state.get('turn_extracted_slots'):
                targets = [control['target']] if control.get('target') else list(dict.fromkeys(
                    u['slot_name'] for u in state['turn_extracted_slots'] if u['slot_name'] in {'pickup','destination','vehicle_type','pickup_time'}))
                repeated = ' '.join(repeat_target(state, target) for target in targets)
                if repeated:
                    plan.insert(0, {'kind':'answer','text':repeated})
            is_long = long_answer(' '.join(answer_parts))
            same_target = suggestion and kind == 'ask_slot' and (action.get('target_slots') == [suggestion.get('target_slot')] or (suggestion['kind'] == 'place' and suggestion.get('target_slot') is None))
            if suggestion:
                deferred = suggestion
            candidate = suggestion or deferred
            if not answer_parts and candidate and kind == 'ask_slot' and action.get('target_slots') == [candidate.get('target_slot')]:
                same_target = True
                suggestion = candidate
            if not is_long:
                if same_target:
                    action_text = render_suggestion(suggestion, state['booking_slots'])
                    active_suggestion, deferred = suggestion, None
                elif answer_parts:
                    action_text = short_question(action, state) or action_text
                if action_text:
                    plan.append({'kind':'question' if '?' in action_text else 'answer', 'text':action_text})
    # A connection check must be acknowledged even while address support is
    # pending. Keep its pending question, rather than swallowing the greeting.
    greeting = qa.get('source') == 'chit_chat' and (qa.get('metadata') or {}).get('type') == 'greeting'
    if greeting and blocking and kind not in {'human_handoff', 'confirm_cancel', 'inform_success', 'inform_canceled'} and not state.get('nlu_error'):
        plan = answer_segments(qa) + ([{'kind': 'question', 'text': action_text}] if action_text else [])
    transition = confirmed_address_transition(state, action)
    if transition and plan and not state.get('nlu_error'):
        plan.insert(0, {'kind': 'answer', 'text': transition})
    response_id = uuid4().hex
    plan = [{**part,'response_id':response_id} for part in plan if part.get('text')]
    questions = [part for part in plan if part['kind'] == 'question']
    question = {'text':questions[-1]['text'], 'action':offered_action, 'booking_revision':state.get('booking_revision',0), 'response_id':response_id} if questions else None
    if question and (offered_action.get('metadata') or {}).get('type') == 'bridge_candidates':
        targets = offered_action.get('target_slots') or []
        if len(targets) == 1:
            candidates = (state['booking_slots'].get(targets[0]) or {}).get('candidates') or []
            question['candidate_choices'] = ([{'target': targets[0], 'index': 0}]
                                              if candidates else [])
    if state.get('nlu_error'):
        # A provider failure does not withdraw a question the customer already
        # heard. It must not offer any new decision either.
        question = deepcopy(previous_question)
        active_suggestion = state.get('pending_suggestion')
    return {'response_plan':plan, 'presented_question':question, 'pending_suggestion':active_suggestion,
            'deferred_suggestion':deferred, 'speech_rate':rate,
            'resume_after_answer':bool(any(part['kind'] == 'answer' for part in plan) and not questions and not blocking)}
