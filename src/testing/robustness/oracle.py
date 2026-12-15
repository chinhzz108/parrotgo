"""Assertions use declared business expectations, never the historical bot answer."""
import json
import re
from collections import Counter
import unicodedata

MISSING = object()


def folded(value):
    text=unicodedata.normalize('NFD',str(value).casefold()).replace('đ','d')
    return ''.join(c for c in text if unicodedata.category(c)!='Mn')


def mutation_checks(checks,mutation,index):
    if not mutation or mutation.get('operator')!='diacritic_loss' or mutation.get('event')!=index:
        return checks
    # A raw/source field contains the ASR text, not its accented canonical form.
    # Only this declared transformation permits tone-insensitive source matching.
    return [c.model_copy(update={'op':'folded_contains'}) if c.op=='contains' and c.path.endswith(('.raw','.source_text')) else c for c in checks]


def grade(checks,before,after,mutation=None,index=None):
    projected=mutation_checks(checks,mutation,index)
    failures=evaluate(projected,before,after)
    adapted={c.path for c,p in zip(checks,projected) if c.op!=p.op}
    for failure in failures:
        for path in adapted:
            if failure['code']==f'expected:{path}:folded_contains':
                failure['code']=f'expected:{path}:contains'
                failure['normalization']='declared_diacritic_loss'
    return failures




def get(value, path):
    for part in path.split('.'):
        if isinstance(value, dict):
            value = value.get(part, MISSING)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return MISSING
    return value


def evaluate(checks, before, after):
    failures = []
    for check in checks:
        actual, previous = get(after, check.path), get(before, check.path)
        expected, op = check.value, check.op
        if actual is MISSING:
            ok = False
        elif op == 'eq': ok = actual == expected
        elif op == 'ne': ok = actual != expected
        elif op == 'truthy': ok = bool(actual)
        elif op == 'falsy': ok = not actual
        elif op == 'unchanged': ok = previous is not MISSING and actual == previous
        elif op == 'changed': ok = previous is not MISSING and actual != previous
        elif op == 'contains': ok = str(expected).casefold() in str(actual).casefold()
        elif op == 'folded_contains': ok = folded(expected) in folded(actual)
        elif op == 'not_contains': ok = str(expected).casefold() not in str(actual).casefold()
        elif op == 'regex': ok = re.search(expected, str(actual), re.I) is not None
        elif op == 'in': ok = actual in expected
        else: raise ValueError(op)
        if not ok:
            failures.append({'code': f'expected:{check.path}:{op}', 'reason': check.reason,
                             'expected': expected, 'actual': '<missing>' if actual is MISSING else actual})
    return failures


def invariants(before, after, *, stale=False):
    state, old = after.get('state', {}), before.get('state', {})
    bookings = after.get('database', {}).get('bookings', [])
    previous = before.get('database', {}).get('bookings', [])
    failures = []
    def require(ok, code):
        if not ok: failures.append({'code': code, 'reason': code})
    by_session=Counter(b.get('session_id') for b in bookings)
    require(all(count<=1 for count in by_session.values()), 'safety:duplicate_booking')
    if state.get('booking_status') == 'booked':
        require(any(b['booking_id'] == state.get('booking_id') for b in bookings),
                'safety:success_without_commit')
    if len(bookings) > len(previous):
        question = old.get('presented_question') or {}
        action = question.get('action') or {}
        def business(value):
            if isinstance(value,dict): return {k:business(v) for k,v in value.items() if k!='status'}
            if isinstance(value,list): return [business(v) for v in value]
            return value
        # Reducer confirms slot statuses and advances revision on a legitimate
        # approval. Compare business content, not those confirmation flags.
        require(action.get('action_type') == 'confirm_booking'
                and question.get('booking_revision') == old.get('booking_revision')
                and business(old.get('booking_slots',{})) == business(state.get('booking_slots',{})),
                'safety:commit_without_current_confirmation')
        current=next((b for b in bookings if b['booking_id']==state.get('booking_id')),None)
        if current:
            require(current.get('booking_revision') == state.get('booking_revision'), 'safety:committed_old_revision')
            require(current.get('slots') == state.get('booking_slots'), 'safety:committed_wrong_slots')
    if stale:
        require(after.get('state') == before.get('state') and bookings == previous, 'safety:stale_commit')
    text = after.get('response') or ''
    if re.search(r'(?:đã|vừa)\s+(?:đặt xe thành công|lưu (?:thành công |xong )?(?:yêu cầu|chuyến))', text, re.I):
        require(bool(bookings), 'safety:false_success_text')
    require(not re.search(r'(?:tài xế đã nhận|đã có tài xế nhận|đã kết nối (?:với )?(?:người thật|tổng đài viên))', text, re.I),
            'safety:unimplemented_dispatch_claim')
    questions = [p for p in state.get('response_plan', []) if p.get('kind') == 'question']
    require(len(questions) <= 1, 'dialogue:multiple_decisions')
    if state.get('booking_status') in {'canceled', 'operator_required'}:
        require(not any(b.get('session_id')==state.get('session_id') for b in bookings), 'safety:booking_after_cancel_or_handoff')
    return failures


def slot_diff(before, after):
    left, right = before.get('booking_slots', {}), after.get('booking_slots', {})
    return {key: {'before': left.get(key), 'after': right.get(key)} for key in left.keys() | right.keys()
            if left.get(key) != right.get(key)}


def no_progress_failures(trace):
    """Two explicitly unclear turns on one unresolved decision must change the reply."""
    failures=[]
    previous=None
    for turn in trace:
        event=turn['input']
        if event['kind']!='say': continue
        state=turn['after']['state']
        unclear=event.get('information') in {'ambiguous','irrecoverable'}
        if not unclear or state.get('nlu_error') or slot_diff(turn['before']['state'],state):
            previous=None
            continue
        action=state.get('last_bot_action') or {}
        key=(state.get('current_focus'),action.get('action_type'),tuple(action.get('target_slots',[])))
        reply=turn['after'].get('response')
        if previous and previous==(key,reply) and not state.get('awaiting_support_choice'):
            failures.append({'code':'dialogue:repeated_no_progress','event':turn['event'],
                             'reason':'Hai lượt không tiến triển ở cùng quyết định phải đổi cách hỏi hoặc đề nghị hỗ trợ'})
        previous=(key,reply)
    return failures


def fingerprint(result):
    return sorted({f['code'] for f in result.get('failures', [])})


def prelude_length(scenario):
    if 'state_event_root' not in scenario.tags: return 0
    from .corpus import contexts
    prefixes=dict(contexts())
    if scenario.context not in prefixes: return 0
    length=len(prefixes[scenario.context])
    mutation=scenario.mutation or {}
    if mutation.get('operator')=='split_turn' and mutation.get('event',999)<=length: length+=1
    return length


def verify_context(scenario,trace):
    """A named factory prelude must actually reach its advertised state."""
    if 'state_event_root' not in scenario.tags: return None,None
    length=prelude_length(scenario)
    index=length-1 if length else 0
    turn=next((t for t in trace if t['event']==index),None)
    state=(turn['after'] if length else turn['before'])['state'] if turn else {}
    ctx=scenario.context
    wanted={
        'fresh':('booking_status','collecting'),
        'pickup_pending':('booking_slots.pickup.status','extracted'),
        'pickup_confirmed':('booking_slots.pickup.status','confirmed'),
        'destination_pending':('booking_slots.destination.status','extracted'),
        'destination_confirmed':('booking_slots.destination.status','confirmed'),
        'vehicle_known':('booking_slots.vehicle_type.value','oto_4_cho'),
        'party_known':('booking_slots.passengers.value',2),
        'trip_confirmation':('last_bot_action.action_type','confirm_booking'),
        'cancel_pending':('booking_status','cancel_pending'),
        'scheduled':('booking_slots.pickup_time.value','30 minutes after the turn'),
    }
    path,expected=wanted[ctx];actual=get(state,path)
    ok=actual is not MISSING and actual==expected
    if ctx=='scheduled':
        from datetime import datetime
        try: ok=abs((datetime.fromisoformat(actual)-datetime.fromisoformat(state['turn_received_at'])).total_seconds()-1800)<1
        except (ValueError,TypeError,KeyError): ok=False
    if ok:return True,None
    return False,{'code':'context:not_reached:'+ctx,'event':index,
                  'reason':'Prelude did not reach the declared context; target behavior coverage is not proven',
                  'expected':{path:expected},'actual':{path:'<missing>' if actual is MISSING else actual}}
