"""Authored proposals for EXACT synthetic requests, not a language parser.

Only the isolated assessment sandbox installs this adapter. No scenario checks,
historical bot answers, or customer data are used to generate responses. Unknown
requests fail closed. Passing here proves integration, never model quality.
"""
from copy import deepcopy
from src.services.nlu.errors import ExtractorServiceError


def _update(name, value, source, **metadata):
    return {'slot_name': name, 'value': value, 'source_text': source,
            'metadata': {'operation': 'replace', **metadata}}


def authored():
    fixtures = {}
    def add(text, intents=('provide_info',), updates=(), **fields):
        fixtures[text] = {'intents': list(intents), 'intent_sources': {i: text for i in intents},
                          'extracted_slots': list(updates), **fields}
    pickup, destination = '15 Lê Văn Lương, Hà Nội', '12 Cầu Giấy, Hà Nội'
    for text in ['Tôi chọn xe 7 chỗ.', 'Xe 7 chỗ.', 'xe bảy chỗ', 'cho em xe 7 chỗ với',
                 'ờ lấy xe bảy chỗ nhé', 'xe 7 chỗ ạ', 'tôi muốn xe bảy chỗ', 'xe bảy chỗ nhé em',
                 'cho xe 7 chỗ đi', 'xe 7 chỗ, ngoài kia đông quá', 'này em ơi, xe bảy chỗ',
                 'lấy ô tô bảy chỗ', 'Tôi vẫn ở đây, xe 7 chỗ.', 'Cho tôi xe 7 chỗ.', '7']:
        add(text, updates=[_update('vehicle_type', 'oto_7_cho', text)])
    for text in ['Cho tôi xe 4 chỗ.', '4']:
        add(text, updates=[_update('vehicle_type', 'oto_4_cho', text)])
    for text in ['Chúng tôi có 2 người.', 'Có 2 người đi.']:
        add(text, updates=[_update('passengers', 2, text)])
    for text in ['Có 3 người đi.', 'Không phải 2, có 3 người.', 'Có 5 người, nhầm, 3 người thôi.',
                 'Chưa xác nhận, đổi thành 3 người.', 'Vâng, đổi thành 3 người.']:
        add(text, updates=[_update('passengers', 3, text)])
    add('Có 4 người.', updates=[_update('passengers', 4, 'Có 4 người.')])
    for text in ['Đi ngay bây giờ.', 'Đổi giờ đón sang ngay bây giờ.']:
        add(text, updates=[_update('pickup_time', 'now', text)])
    for text in ['Đón tôi sau 30 phút.', 'Đón sau 30 phút.']:
        add(text, updates=[_update('pickup_time', '+30m', text)])
    for text in [f'Đón tôi tại {pickup}.', f'Đón tại {pickup}.', f'Đổi điểm đón sang {pickup}.']:
        add(text, updates=[_update('pickup', pickup, pickup)])
    for text in [f'Tôi muốn đến {destination}.', f'Đi đến {destination}.',
                 f'Không đến địa chỉ cũ nữa, đến {destination}.']:
        add(text, updates=[_update('destination', destination, destination)])
    addresses = ['Ga Hà Nội', 'Bệnh viện E', 'Bệnh viện 108', pickup, destination,
                 'ngõ 78 Cầu Giấy, Hà Nội', '43 Tràng Tiền, Hà Nội', '54 Liễu Giai, Hà Nội',
                 'Hồ Gươm, Hà Nội', 'lốt te mon, Hà Nội', 'vin com, Hà Nội',
                 'cổng 2 Times City, Hà Nội', 'số 12A ngõ 4 ngách 3, Hà Nội', 'tòa S102, Hà Nội',
                 '22 Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội', 'Cầu Rào, Hải Phòng',
                 'phường Hoàn Kiếm, Hà Nội', 'sân bay Nội Bài, sảnh T2, Hà Nội']
    for address in addresses:
        text = f'Đổi điểm đến sang {address}.'
        add(text, ('change_info','provide_info'), [_update('destination',address,address)])
    text = 'Xe 4 chỗ, có 2 người, đi ngay bây giờ.'
    add(text, updates=[_update('vehicle_type','oto_4_cho','Xe 4 chỗ'),
                       _update('passengers',2,'có 2 người'), _update('pickup_time','now','ngay bây giờ')])
    text = 'Xe 7 chỗ, có 5 người.'
    add(text, updates=[_update('vehicle_type','oto_7_cho','Xe 7 chỗ'), _update('passengers',5,'có 5 người')])
    text = 'Có 2 người, đi ngay.'
    add(text, updates=[_update('passengers',2,'Có 2 người'), _update('pickup_time','now','đi ngay')])
    text = f'Đến {destination}, đón ở {pickup}.'
    add(text, updates=[_update('destination',destination,destination), _update('pickup',pickup,pickup)])
    for text, vehicle in [('Không lấy xe 4 chỗ, lấy xe 7 chỗ.','oto_7_cho'),
                          ('Xe 7 chỗ, à không, xe 4 chỗ.','oto_4_cho'),
                          ('Đúng rồi, nhưng lấy xe 7 chỗ.','oto_7_cho')]:
        add(text, ('change_info','provide_info'), [_update('vehicle_type',vehicle,text)])
    text = 'Đổi xe sang 4 chỗ, có 2 người.'
    add(text, ('change_info','provide_info'), [_update('vehicle_type','oto_4_cho','4 chỗ'), _update('passengers',2,'có 2 người')])
    text = 'Không hủy, đổi sang xe 7 chỗ.'
    add(text, ('deny','change_info','provide_info'), [_update('vehicle_type','oto_7_cho','xe 7 chỗ')])
    text = 'Nói lại giúp tôi, đổi sang xe 7 chỗ.'
    add(text, ('repeat_request','change_info','provide_info'), [_update('vehicle_type','oto_7_cho','xe 7 chỗ')],
        conversation_control={'command':'repeat','source_text':'Nói lại giúp tôi'})
    text = 'Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.'
    add(text, ('ask_question','provide_info'), [_update('vehicle_type','oto_7_cho','xe 7 chỗ')],
        question_tasks=[{'kind':'capacity','source_text':'Xe bốn chỗ chở mấy người','vehicles':['oto_4_cho']}])
    for text in ['Tôi muốn hủy yêu cầu đặt xe.', 'Tôi muốn hủy chuyến.', 'Tôi muốn hủy yêu cầu.']:
        add(text, ('cancel',))
    for text in ['Chưa đúng.', 'Không, chưa đồng ý đặt xe.', 'Không hủy, tôi vẫn muốn tiếp tục.']:
        add(text, ('deny',))
    for text in ['Cho tôi nghe lại thông tin.', 'Nhắc lại giúp tôi.', 'Đúng cái gì cơ?']:
        add(text, ('repeat_request',), conversation_control={'command':'repeat','source_text':text})
    text = 'Nói chậm lại.'
    add(text, ('repeat_request',), conversation_control={'command':'slow','source_text':text})
    for text in ['ừ à cái gì cơ', 'bảy hay bốn nhỉ chưa biết', 'đằng kia anh gọi chị chờ chút',
                 'a a a xờ rờ', 'không không, à thôi để xem', 'chỗ chỗ cái chỗ ấy',
                 'bốn bảy hai không biết', 'Tôi chưa nói xong.', 'Đợi chút đừng đặt vội.']:
        add(text, ('unclear',))
    for text in ['Tôi chưa biết.', 'Không biết địa chỉ.', 'Chưa biết địa chỉ.', 'Vẫn không biết.']:
        add(text, ('unclear',), clarification_response='unknown')
    text = 'Cho tôi tự nói tiếp.'
    add(text, ('chit_chat',), clarification_response='continue')
    text = 'Hôm nay trời đẹp nhỉ.'
    add(text, ('chit_chat',))
    text = 'Cho tôi nói chuyện với tổng đài viên.'
    add(text, ('request_operator',))
    text = 'Giá cước xe 4 chỗ thế nào?'
    add(text, ('ask_question',), question_tasks=[{'kind':'fare','source_text':text,'vehicles':['oto_4_cho']}])
    text = 'Xe 7 chỗ chở mấy người?'
    add(text, ('ask_question',), question_tasks=[{'kind':'capacity','source_text':text,'vehicles':['oto_7_cho']}])
    for text, target in [('Điểm đón của tôi ở đâu?','pickup'),('Điểm đến của tôi ở đâu?','destination'),
                         ('Cho tôi kiểm tra lại giờ đón.','pickup_time')]:
        add(text, ('ask_question',), question_tasks=[{'kind':'state','source_text':text,'target':target}])
    text = 'Nếu có 5 người thì đi xe nào?'
    add(text, ('ask_question',), question_tasks=[{'kind':'capacity','source_text':text,'party_size':5}])
    text = f'Đặt xe 4 chỗ cho 2 người, đón ngay bây giờ tại {pickup}, đến {destination}.'
    add(text, updates=[_update('vehicle_type','oto_4_cho','xe 4 chỗ'),_update('passengers',2,'2 người'),
                       _update('pickup_time','now','ngay bây giờ'),_update('pickup',pickup,pickup),_update('destination',destination,destination)])
    text = 'Cho tôi xe máy.'
    add(text, unsupported_vehicle='xe máy')
    text = 'Có 20 người, lấy xe 4 chỗ.'
    add(text, updates=[_update('passengers',20,'Có 20 người'),_update('vehicle_type','oto_4_cho','xe 4 chỗ')])
    text = 'Đón tôi ở Thành phố Hồ Chí Minh.'
    add(text, updates=[_update('pickup','Thành phố Hồ Chí Minh','Thành phố Hồ Chí Minh')])
    return fixtures


FIXTURES = authored()


def scripted_proposal(context):
    text = context['user_text']
    if text == 'Đúng rồi.':
        question = context.get('presented_question')
        if not question:
            return {'intents':['chit_chat'],'intent_sources':{'chit_chat':text},'extracted_slots':[]}
        return {'intents':['confirm'],'intent_sources':{'confirm':text},'extracted_slots':[],
                'references':[{'kind':'question','response_id':question['response_id'],'revision':question['booking_revision']}],
                'addressed_slots':question['action'].get('target_slots',[])}
    try:
        result = deepcopy(FIXTURES[text])
        question = context.get('presented_question') or {}
        if 'deny' in result['intents'] and question:
            action = question.get('action') or {}
            cancel_only = text in {'Không hủy, đổi sang xe 7 chỗ.','Không hủy, tôi vẫn muốn tiếp tục.'}
            if not cancel_only or action.get('action_type') == 'confirm_cancel':
                result['references'] = [{'kind':'question','response_id':question['response_id'],'revision':question['booking_revision']}]
        return result
    except KeyError:
        raise ExtractorServiceError('fixture','fixture_request_mismatch') from None
