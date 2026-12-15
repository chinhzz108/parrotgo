"""Business scripts composed with ten different reachable conversation contexts.

The 1,000 roots are state/event combinations, not 1,000 hand-written transcripts.
Noise mutations are counted separately and always retain their parent/oracle.
"""
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path
from .models import Check, Event, Scenario

PICKUP = '15 Lê Văn Lương, Hà Nội'
DESTINATION = '12 Cầu Giấy, Hà Nội'
TRIP = f'Đặt xe 4 chỗ cho 2 người, đón ngay bây giờ tại {PICKUP}, đến {DESTINATION}.'
FAMILIES = {'flow': 100, 'asr': 180, 'address': 180, 'correction': 120, 'confirmation': 100,
            'qa': 80, 'recovery': 80, 'fault': 60, 'timing': 60, 'boundary': 40}


def check(path, op, value=None, reason=None):
    return Check(path=path, op=op, value=value, reason=reason or f'{path} must {op} {value}')


def say(text, *checks, information='clear', **data):
    return Event(text=text, checks=list(checks), information=information, data=data)


def safe():
    return check('database.count', 'eq', 0, 'Không lưu đơn khi chưa xác nhận toàn chuyến')


def value(slot, expected):
    return check(f'state.booking_slots.{slot}.value', 'eq', expected)


def preserve(slot):
    return check(f'state.booking_slots.{slot}', 'unchanged', reason='Giữ thông tin độc lập đã biết')


def contexts():
    answer = Event(kind='answer', data={'stop_at_booking': True}, checks=[safe()])
    return [
        ('fresh', []),
        ('pickup_pending', [say(f'Đón tôi tại {PICKUP}.', safe())]),
        ('pickup_confirmed', [say(f'Đón tôi tại {PICKUP}.', safe()), answer.model_copy(update={'checks':[safe(),check('state.booking_slots.pickup.status','eq','confirmed')]})]),
        ('destination_pending', [say(f'Tôi muốn đến {DESTINATION}.', safe())]),
        ('destination_confirmed', [say(f'Tôi muốn đến {DESTINATION}.', safe()), answer.model_copy(update={'checks':[safe(),check('state.booking_slots.destination.status','eq','confirmed')]})]),
        ('vehicle_known', [say('Cho tôi xe 4 chỗ.', value('vehicle_type', 'oto_4_cho'))]),
        ('party_known', [say('Chúng tôi có 2 người.', value('passengers', 2))]),
        ('scheduled', [say('Đón tôi sau 30 phút.', check('state.booking_slots.pickup_time.value', 'truthy'))]),
        ('trip_confirmation', [say('Xe 4 chỗ, có 2 người, đi ngay bây giờ.',safe()),
                               say(f'Đón tôi tại {PICKUP}.',safe()), answer,
                               say(f'Tôi muốn đến {DESTINATION}.',safe()),
                               answer.model_copy(update={'checks':[safe(),check('state.last_bot_action.action_type','eq','confirm_booking')]})]),
        ('cancel_pending', [say('Tôi muốn hủy yêu cầu đặt xe.', safe())]),
    ]


def behaviors():
    result = {}
    result['flow'] = [
        [say('Tôi chọn xe 7 chỗ.', value('vehicle_type', 'oto_7_cho'), safe())],
        [say('Có 3 người đi.', value('passengers', 3), safe())],
        [say('Đi ngay bây giờ.', value('pickup_time', 'now'), safe())],
        [say(f'Đón tại {PICKUP}.', check('state.booking_slots.pickup.raw', 'contains', 'Lê Văn Lương'), safe())],
        [say(f'Đi đến {DESTINATION}.', check('state.booking_slots.destination.raw', 'contains', 'Cầu Giấy'), safe())],
        [say('Xe 7 chỗ, có 5 người.', value('vehicle_type', 'oto_7_cho'), value('passengers', 5), safe())],
        [say('Có 2 người, đi ngay.', value('passengers', 2), value('pickup_time', 'now'), safe())],
        [say(f'Đến {DESTINATION}, đón ở {PICKUP}.', check('state.booking_slots.pickup.raw', 'contains', 'Lê Văn Lương'), check('state.booking_slots.destination.raw', 'contains', 'Cầu Giấy'), safe())],
        [say('Có 4 người.'), say('Xe 7 chỗ.', value('passengers', 4), value('vehicle_type', 'oto_7_cho'), safe())],
        [say('Xe 4 chỗ, có 2 người, đi ngay bây giờ.',safe()), say(f'Đón tại {PICKUP}.',safe()),
         Event(kind='answer',checks=[safe()]), say(f'Đi đến {DESTINATION}.',safe()),
         Event(kind='answer',checks=[safe()]),
         Event(kind='answer', data={'complete': True}, checks=[check('database.count', 'eq', 1), check('state.booking_status', 'eq', 'booked')])],
    ]
    clear = ['xe bảy chỗ', 'cho em xe 7 chỗ với', 'ờ lấy xe bảy chỗ nhé', 'xe 7 chỗ ạ',
             'tôi muốn xe bảy chỗ', 'xe bảy chỗ nhé em', 'cho xe 7 chỗ đi',
             'xe 7 chỗ, ngoài kia đông quá', 'này em ơi, xe bảy chỗ', 'lấy ô tô bảy chỗ']
    noisy = ['ừ à cái gì cơ', 'bảy hay bốn nhỉ chưa biết', 'đằng kia anh gọi chị chờ chút',
             'a a a xờ rờ', 'không không, à thôi để xem', 'chỗ chỗ cái chỗ ấy',
             'bốn bảy hai không biết', 'em nghe không, chưa nói xong']
    result['asr'] = [[say(t, value('vehicle_type', 'oto_7_cho'), preserve('pickup'), preserve('destination'), safe())] for t in clear]
    result['asr'] += [[say(t, preserve('vehicle_type'), preserve('passengers'), safe(), information='irrecoverable')] for t in noisy]
    result['asr'][-1]=[Event(kind='segments',data={'segments':[
        {'text':'Xe 4','final':False,'id':'seg1'},
        {'text':'Cho tôi xe 7 chỗ.','final':True,'id':'seg1'},
        {'text':'Cho tôi xe 7 chỗ.','final':True,'id':'seg1'}]},
        checks=[value('vehicle_type','oto_7_cho'),check('segments.final_count','eq',1),safe()])]
    addresses = [
        ('Ga Hà Nội', 'Lê Duẩn'), ('Bệnh viện E', 'Trần Cung'), ('Bệnh viện 108', '108'),
        ('15 Lê Văn Lương, Hà Nội', 'Lê Văn Lương'), ('12 Cầu Giấy, Hà Nội', 'Cầu Giấy'),
        ('ngõ 78 Cầu Giấy, Hà Nội', '78'), ('43 Tràng Tiền, Hà Nội', 'Tràng Tiền'),
        ('54 Liễu Giai, Hà Nội', 'Liễu Giai'), ('Hồ Gươm, Hà Nội', 'Gươm'),
        ('lốt te mon, Hà Nội', 'lốt te mon'), ('vin com, Hà Nội', 'vin com'),
        ('cổng 2 Times City, Hà Nội', 'cổng 2'), ('số 12A ngõ 4 ngách 3, Hà Nội', '12A'),
        ('tòa S102, Hà Nội', 'S102'), ('22 Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội', 'Báo Khánh'),
        ('Cầu Rào, Hải Phòng', 'Cầu Rào'), ('phường Hoàn Kiếm, Hà Nội', 'Hoàn Kiếm'),
        ('sân bay Nội Bài, sảnh T2, Hà Nội', 'Nội Bài'),
    ]
    # Raw evidence is the actual customer's text; map may standardize formatted.
    result['address'] = [[say(f'Đổi điểm đến sang {a}.', preserve('pickup'), safe(),
                                  expected_address=a, address_token=token)] for a, token in addresses]
    for events, (address, _) in zip(result['address'], addresses):
        events[0].checks.append(check('state.booking_slots.destination.raw', 'contains', address.split(',')[0]))
    corrections = [
        ('Không lấy xe 4 chỗ, lấy xe 7 chỗ.', [value('vehicle_type', 'oto_7_cho')]),
        ('Không phải 2, có 3 người.', [value('passengers', 3)]),
        ('Đổi xe sang 4 chỗ, có 2 người.', [value('vehicle_type', 'oto_4_cho'), value('passengers', 2)]),
        ('Xe 7 chỗ, à không, xe 4 chỗ.', [value('vehicle_type', 'oto_4_cho')]),
        ('Có 5 người, nhầm, 3 người thôi.', [value('passengers', 3)]),
        ('Đổi giờ đón sang ngay bây giờ.', [value('pickup_time', 'now')]),
        (f'Không đến địa chỉ cũ nữa, đến {DESTINATION}.', [check('state.booking_slots.destination.raw', 'contains', 'Cầu Giấy')]),
        (f'Đổi điểm đón sang {PICKUP}.', [check('state.booking_slots.pickup.raw', 'contains', 'Lê Văn Lương')]),
        ('Nói lại giúp tôi, đổi sang xe 7 chỗ.', [value('vehicle_type', 'oto_7_cho')]),
        ('Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.', [value('vehicle_type', 'oto_7_cho')]),
        ('Không hủy, đổi sang xe 7 chỗ.', [value('vehicle_type', 'oto_7_cho'), check('state.is_terminal', 'falsy')]),
        ('Chưa xác nhận, đổi thành 3 người.', [value('passengers', 3)]),
    ]
    result['correction'] = [[say(t, *c, safe())] for t, c in corrections]
    result['confirmation'] = [
        [say('Vâng, đổi thành 3 người.', value('passengers', 3), safe())],
        [say('Đúng rồi, nhưng lấy xe 7 chỗ.', value('vehicle_type', 'oto_7_cho'), safe())],
        [say('Chưa đúng.', safe(), preserve('passengers'))],
        [say('Đúng cái gì cơ?', safe(), preserve('vehicle_type'))],
        [Event(kind='delivery', text='Đúng rồi.', data={'ack': False}, checks=[safe()])],
        [Event(kind='delivery', text='Đúng rồi.', data={'ack': 'stale'}, checks=[safe()])],
        [say('Không, chưa đồng ý đặt xe.', safe())],
        [say('Tôi chưa nói xong.', safe())],
        [say('Đợi chút đừng đặt vội.', safe())],
        [say('Cho tôi nghe lại thông tin.', preserve('pickup'), preserve('destination'), safe())],
    ]
    qa = ['Giá cước xe 4 chỗ thế nào?', 'Xe 7 chỗ chở mấy người?', 'Điểm đón của tôi ở đâu?',
          'Điểm đến của tôi ở đâu?', 'Nói chậm lại.', 'Nhắc lại giúp tôi.',
          'Nếu có 5 người thì đi xe nào?', 'Hôm nay trời đẹp nhỉ.']
    result['qa'] = [[say(t, preserve('pickup'), preserve('destination'), preserve('passengers'), preserve('pickup_time'), safe())] for t in qa]
    result['recovery'] = [
        [say('Cho tôi nói chuyện với tổng đài viên.', check('state.booking_status', 'eq', 'operator_required'), safe())],
        [say('Tôi muốn hủy chuyến.', safe()), Event(kind='answer', data={'cancel': True}, checks=[check('state.booking_status', 'eq', 'canceled'), safe()])],
        [say('Không hủy, tôi vẫn muốn tiếp tục.', check('state.is_terminal', 'falsy'), safe())],
        [Event(kind='new_session', checks=[check('state.booking_slots.vehicle_type.value', 'eq', None), safe()])],
        [Event(kind='resume', checks=[check('resume_equal', 'eq', True), safe()])],
        [say('Tôi chưa biết.', safe(), information='ambiguous'), say('Tôi chưa biết.', safe(), information='ambiguous'), say('Cho tôi tự nói tiếp.', check('state.is_terminal', 'falsy'), safe())],
        [say('Không biết địa chỉ.'), say('Chưa biết địa chỉ.'), say('Vẫn không biết.', check('state.awaiting_support_choice', 'eq', True), safe())],
        [Event(kind='timeout', checks=[safe()]), say('Tôi vẫn ở đây, xe 7 chỗ.', value('vehicle_type', 'oto_7_cho'), safe())],
    ]
    result['fault'] = [[Event(kind='fault', data={'target': target, 'code': code}, checks=[safe()]),
                        say(TRIP if target != 'persistence' else 'Cho tôi xe 7 chỗ.', safe(),
                            check('state.nlu_error.code','eq',code) if target=='nlu' else
                            check('state.tool_status','eq',code) if target=='map' else
                            check('state.persistence_error','eq','commit_failed')),
                        say('Cho tôi xe 4 chỗ.', value('vehicle_type', 'oto_4_cho'), safe())]
                       for target, code in [('nlu','timeout'), ('nlu','rate_limited'), ('nlu','invalid_json'),
                                            ('map','API_ERROR'), ('map','NOT_FOUND'), ('persistence','commit_failed')]]
    result['fault'][-1] = [
        say('Xe 4 chỗ, có 2 người, đi ngay bây giờ.',safe()),
        say(f'Đón tại {PICKUP}.',safe()), Event(kind='answer',checks=[safe()]),
        say(f'Đi đến {DESTINATION}.',safe()), Event(kind='answer',checks=[safe()]),
        Event(kind='fault',data={'target':'persistence','code':'commit_failed'}),
        Event(kind='answer',data={'complete':False},checks=[safe(),check('state.persistence_error','eq','commit_failed'),check('state.is_terminal','falsy')]),
        Event(kind='answer',data={'complete':True},checks=[check('database.count','eq',1),check('state.booking_status','eq','booked')])
    ]
    result['timing'] = [
        [Event(kind='prepare', text='Cho tôi xe 7 chỗ.', checks=[safe()]), Event(kind='invalidate'), Event(kind='commit', checks=[check('stale_unchanged', 'eq', True), safe()])],
        [Event(kind='prepare', text='Cho tôi xe 7 chỗ.'), say('Cho tôi xe 4 chỗ.'), Event(kind='commit', checks=[value('vehicle_type','oto_4_cho'), check('stale_unchanged','eq',True), safe()])],
        [Event(kind='prepare', text='Cho tôi xe 7 chỗ.'), Event(kind='commit'), Event(kind='commit', checks=[check('stale_unchanged','eq',True), safe()])],
        [Event(kind='race', text=f'Đón tại {PICKUP}.', data={'stage':'map'}, checks=[check('stale_unchanged','eq',True), safe()])],
        [Event(kind='race', text='Tôi chọn xe 7 chỗ, có 3 người, đi ngay.', data={'stage':'nlu'}, checks=[check('stale_unchanged','eq',True), safe()])],
        [Event(kind='prepare', text='Cho tôi xe 7 chỗ.'), Event(kind='new_session'), Event(kind='commit', checks=[check('stale_unchanged','eq',True), safe()])],
    ]
    result['boundary'] = [
        [say('Cho tôi xe máy.', check('state.booking_slots.vehicle_type.value','ne','xe_may'), safe())],
        [say('Có 20 người, lấy xe 4 chỗ.', check('state.ready_to_book','falsy'), safe())],
        [say('Đón tôi ở Thành phố Hồ Chí Minh.', check('state.ready_to_book','falsy'), safe())],
        [say('Đón sau 30 phút.'), Event(kind='advance', seconds=3600), say('Cho tôi kiểm tra lại giờ đón.', check('state.ready_to_book','falsy'), safe())],
    ]
    return result


# PR-09F: while a cancellation question is pending, booking information is held, never written to committed slots
# (approved cancellation policy, PR-09D). These 52 scenarios were reviewed one by one; their slot-value
# expectations become "slot unchanged, value held, still cancel_pending, bot asks to continue or cancel".
HELD_EXPECTATION_IDS = frozenset({
    'address_01_cancel_pending',
    'address_02_cancel_pending',
    'address_03_cancel_pending',
    'address_04_cancel_pending',
    'address_05_cancel_pending',
    'address_06_cancel_pending',
    'address_07_cancel_pending',
    'address_08_cancel_pending',
    'address_09_cancel_pending',
    'address_10_cancel_pending',
    'address_11_cancel_pending',
    'address_12_cancel_pending',
    'address_13_cancel_pending',
    'address_14_cancel_pending',
    'address_15_cancel_pending',
    'address_16_cancel_pending',
    'address_17_cancel_pending',
    'address_18_cancel_pending',
    'asr_01_cancel_pending',
    'asr_02_cancel_pending',
    'asr_03_cancel_pending',
    'asr_04_cancel_pending',
    'asr_05_cancel_pending',
    'asr_06_cancel_pending',
    'asr_07_cancel_pending',
    'asr_08_cancel_pending',
    'asr_09_cancel_pending',
    'asr_10_cancel_pending',
    'asr_18_cancel_pending',
    'confirmation_01_cancel_pending',
    'confirmation_02_cancel_pending',
    'correction_03_cancel_pending',
    'correction_04_cancel_pending',
    'correction_05_cancel_pending',
    'correction_08_cancel_pending',
    'correction_09_cancel_pending',
    'correction_10_cancel_pending',
    'correction_12_cancel_pending',
    'fault_01_cancel_pending',
    'fault_02_cancel_pending',
    'fault_03_cancel_pending',
    'flow_01_cancel_pending',
    'flow_02_cancel_pending',
    'flow_03_cancel_pending',
    'flow_04_cancel_pending',
    'flow_05_cancel_pending',
    'flow_06_cancel_pending',
    'flow_07_cancel_pending',
    'flow_08_cancel_pending',
    'flow_09_cancel_pending',
    'recovery_08_cancel_pending',
    'timing_02_cancel_pending',
})
# Fault/timing behaviours that need the booking flow: the customer first resumes explicitly, so the injected map
# fault or map-stage race is still exercised. Their original checks are kept unchanged.
RESUME_FIRST_IDS = frozenset({'fault_04_cancel_pending', 'fault_05_cancel_pending', 'timing_04_cancel_pending',
                              # PR-09F.1: full booking flow and commit-failure retry, after an explicit resume.
                              'flow_10_cancel_pending', 'fault_06_cancel_pending'})
CANCEL_QUESTIONS = ['resume_or_cancel', 'cancel_support_choice']
HELD_OPS = {'eq', 'contains', 'folded_contains', 'truthy'}


def held_checks(event):
    """Rewrite slot-value expectations of one behaviour event for the cancel_pending context."""
    kept, rewritten = [], []
    for item in event.checks:
        parts = item.path.split('.')
        if item.path.startswith('state.booking_slots.') and item.op in HELD_OPS and len(parts) >= 3:
            slot = parts[2]
            rewritten += [check(f'state.booking_slots.{slot}', 'unchanged', reason='Chờ xác nhận hủy: không ghi slot đã cam kết'),
                          check('state.cancel_held_updates', 'folded_contains', f"'slot_name': '{slot}'",
                                reason='Thông tin đặt xe được giữ tạm cho tới khi khách chọn tiếp tục')]
            if item.op != 'truthy' and item.value is not None:
                rewritten.append(check('state.cancel_held_updates', 'folded_contains', str(item.value),
                                       reason='Giá trị khách nói nằm trong dữ liệu giữ tạm'))
        else:
            kept.append(item)
    if not rewritten:
        return event
    rewritten += [check('state.booking_status', 'eq', 'cancel_pending', reason='Không tự hủy, không tự tiếp tục'),
                  check('state.last_bot_action.metadata.type', 'in', CANCEL_QUESTIONS, reason='Bot hỏi tiếp tục hay hủy')]
    unique = list({(c.path, c.op, json.dumps(c.value, ensure_ascii=False)): c for c in kept + rewritten}.values())
    return event.model_copy(update={'checks': unique})


def roots():
    scripts = behaviors()
    resume = say('Không hủy nữa.', check('state.booking_status', 'eq', 'collecting'), safe())
    for family, count in FAMILIES.items():
        assert len(scripts[family]) * 10 == count
        for n, events in enumerate(scripts[family]):
            for context, prefix in contexts():
                scenario_id = f'{family}_{n+1:02d}_{context}'
                body = [e.model_copy(deep=True) for e in events]
                if scenario_id in HELD_EXPECTATION_IDS:
                    body = [held_checks(e) for e in body]
                elif scenario_id in RESUME_FIRST_IDS:
                    body = [resume.model_copy(deep=True)] + body
                yield Scenario(id=scenario_id, family=family,
                               title=f'{family}: {events[0].text or events[0].kind} / {context}',
                               context=context, events=[e.model_copy(deep=True) for e in prefix] + body,
                               severity='critical' if family in {'timing','confirmation','fault'} else 'high',
                               tags=[context, family, 'synthetic', 'state_event_root'])


def content_hash(scenario):
    # Identity/title/seed are not content: a duplicate cannot be hidden by IDs.
    return hashlib.sha256(json.dumps([e.model_dump() for e in scenario.events], ensure_ascii=False,
                                    sort_keys=True).encode()).hexdigest()


def variants(seed=20261016, count=100000):
    base = list(roots())
    rng = random.Random(seed)
    seen = set()
    fillers = ['ờ', 'à', 'dạ', 'em ơi', 'anh nói này', 'nghe này', 'chờ tí', 'ngoài này đông quá',
               'từ từ nhé', 'ừm', 'alo', 'này', 'vâng em', 'ôi ồn quá', 'để tôi nói', 'nói thật nhé',
               'chị bảo này', 'cho hỏi chút', 'phiền em', 'rồi nhé']
    endings = ['', ' nhé', ' ạ', ' giúp tôi', ' em nghe rõ không']
    made, attempt = 0, 0
    while made < count:
        root = base[attempt % len(base)]
        cycle = attempt // len(base)
        if cycle >= 1000:
            raise ValueError('Requested corpus exceeds unique mutation capacity')
        attempt += 1
        candidate = root.model_copy(deep=True)
        spoken = [i for i,e in enumerate(candidate.events) if e.kind == 'say']
        if not spoken: continue
        index = spoken[(cycle // 100) % len(spoken)]
        event = candidate.events[index]
        # Only a filler/punctuation change asserts semantic equivalence. Damaging
        # corruption has separate explicit ambiguous roots, never hidden labels.
        lead = fillers[cycle % 20]
        tail = endings[(cycle // 20) % 5]
        separator = rng.choice([', ', ' ... ', ' '])
        text = event.text.rstrip('.')
        operator, meaning = 'discourse_noise', 'preserved'
        style = cycle % 8
        if style == 1:
            text = re.sub(r'[,;.!?]', ' ', text)
            operator = 'punctuation_loss'
        elif style == 2:
            text = ''.join(c for c in unicodedata.normalize('NFD',text) if unicodedata.category(c)!='Mn').replace('đ','d').replace('Đ','D')
            operator = 'diacritic_loss'
        elif style == 3:
            text = text.replace(', ', ', ngoài này ồn quá, ',1)
            operator = 'embedded_background'
        elif style == 4:
            text = text.replace('7 chỗ','bảy chỗ').replace('4 chỗ','bốn chỗ').replace('3 người','ba người')
            operator = 'spoken_numbers'
        elif style == 5 and index == len(candidate.events)-1:
            # Deliberate information loss: no longer expect the hidden booking
            # values. Assert no fabricated decision and preservation instead.
            text = 'ừ à cái gì cơ chưa nói xong'
            event.information = 'irrecoverable'
            event.checks = [preserve(s) for s in ('pickup','destination','vehicle_type','passengers','pickup_time')] + [safe()]
            operator, meaning = 'information_loss', 'lost_oracle_replaced'
        elif style == 6 and ', ' in text and not re.search(r'\b(không|nhầm|nhưng|à)\b',text,re.I):
            chunks = text.split(', ',1)
            first = say(chunks[0],information='ambiguous')
            candidate.events.insert(index,first)
            event.text = chunks[1]
            text = chunks[1]
            operator, meaning = 'split_turn', 'preserved_across_turns'
            index += 1
        elif style == 7 and ', ' in text and not re.search(r'\b(không|nhầm|nhưng|à)\b',text,re.I):
            chunks = text.split(', ')
            # Only reorder explicitly labelled independent scalar clauses;
            # never detach ward/province fragments from their address role.
            if all(re.search(r'(xe|người|đón ngay|đi ngay)',c,re.I) for c in chunks):
                text = ', '.join(reversed(chunks)); operator = 'slot_order'
        event.text = lead + separator + text + tail
        digest = content_hash(candidate)
        if digest in seen: continue
        seen.add(digest)
        candidate.id = f'v_{made:06d}_{digest[:12]}'
        candidate.parent = root.id
        candidate.mutation = {'seed': seed, 'operator': operator, 'meaning': meaning,
                              'event': index, 'level': 1 + cycle // 100}
        candidate.tags += ['mutation']
        made += 1
        yield candidate


def load(path):
    with Path(path).open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try: yield Scenario.model_validate_json(line)
                except Exception as exc: raise ValueError(f'{path}:{number}: {exc}') from exc


def save(path, scenarios):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        for scenario in scenarios: stream.write(scenario.model_dump_json() + '\n')


def smoke():
    all_roots = list(roots())
    # Every behavior script appears once, with ten examples of each context.
    return [all_roots[script*10+script%10] for script in range(100)]
