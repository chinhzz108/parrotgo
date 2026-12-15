from src.addressbridge.resolver import resolve
from src.addressbridge.resolver import _successors
from src.addressbridge.candidate_retriever import rows,ROOT

def test_bao_khanh_pair_beats_new_hoan_kiem_interpretation():
    result=resolve('22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội')
    assert result['era_detected']=='OLD'
    assert result['parsed']['old_ward']=='Hàng Trống'
    assert result['parsed']['old_district']=='Hoàn Kiếm'
    assert result['clarification_question'] is None
    assert 'Đống Đa' not in str(result)

def test_unaccented_bao_khanh_pair_is_old():
    result=resolve('22 pho bao khanh, hang trong, hoan kiem, ha noi')
    assert result['era_detected']=='OLD'
    assert result['parsed']['old_ward']=='Hàng Trống'
    assert result['parsed']['old_district']=='Hoàn Kiếm'
    assert [item['new_code'] for item in result['successors']]==['00070','00082']
    assert [item['from'][0]['clauses'] for item in result['successors']]==[
        ['Điều 1, khoản 1'], ['Điều 1, khoản 2']
    ]

def test_bao_khanh_builds_two_complete_current_addresses_and_pair_evidence():
    result=resolve('22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội')
    assert [item['display_address'] for item in result['successors']]==[
        '22 phố Báo Khánh, Phường Hoàn Kiếm, Hà Nội',
        '22 phố Báo Khánh, Phường Cửa Nam, Hà Nội',
    ]
    pairs={(old['old_name'],item['new_code']):(old['relationship_label_vi'],old['clauses']) for item in result['successors'] for old in item['from']}
    assert pairs[('Hàng Trống','00070')]==('một phần',['Điều 1, khoản 1'])
    assert pairs[('Hàng Trống','00082')]==('phần còn lại',['Điều 1, khoản 2'])
    assert result['house_level_verified'] is False

def test_full_transfer_inputs_build_one_complete_address():
    truc_bach=resolve('Số 1 Trúc Bạch, Ba Đình, Hà Nội')
    assert truc_bach['successors'][0]['display_address']=='Số 1 Trúc Bạch, Phường Ba Đình, Hà Nội'
    assert truc_bach['successors'][0]['from'][0]['relationship_label_vi']=='toàn bộ'
    assert truc_bach['successors'][0]['from'][0]['clauses']==['Điều 1, khoản 3']
    hang_ma=resolve('10 Hàng Mã, Hoàn Kiếm, Hà Nội')
    assert hang_ma['successors'][0]['display_address']=='10 Hàng Mã, Phường Hoàn Kiếm, Hà Nội'
    assert hang_ma['successors'][0]['from'][0]['relationship_label_vi']=='toàn bộ'
    assert hang_ma['successors'][0]['from'][0]['clauses']==['Điều 1, khoản 1']

def test_results_are_deduplicated_by_current_code_and_sorted():
    result=resolve('22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội')
    codes=[item['new_code'] for item in result['successors']]
    assert codes==sorted(set(codes))==['00070','00082']
    assert all(len(item['from'])==1 for item in result['successors'])
    assert result['display']['result_count']==2
    assert result['display']['title']=='Có 2 địa chỉ mới có thể áp dụng'
    assert 'Phường Hàng Trống trước đây được chia vào 2 phường mới' in result['display']['explanation']

def test_single_result_has_full_address_as_primary_title():
    result=resolve('Số 1 Trúc Bạch, Ba Đình, Hà Nội')
    assert result['display']['result_count']==1
    assert result['display']['title']=='Địa chỉ hiện nay (từ 1/7/2025): Số 1 Trúc Bạch, Phường Ba Đình, Hà Nội'

def test_every_legal_packet_pair_and_clause_is_retrievable_from_crosswalk():
    packets=rows(ROOT/'data/evaluation/legal_evidence_packets.csv')
    cross=rows(ROOT/'data/processed/hanoi_crosswalk.csv')
    legal=rows(ROOT/'data/processed/hanoi_legal_crosswalk_verified.csv')
    pairs={(row['old_unit_code'],row['new_unit_code']) for row in cross}
    generated={(relation['old_code'],successor['new_code']):set(relation['clauses']) for successor in _successors(cross,legal) for relation in successor['from']}
    for packet in packets:
        pair=(packet['historical_unit_code'],packet['current_unit_code'])
        assert pair in pairs
        assert packet['clause_identifier'] in generated[pair]

def test_ambiguous_question_uses_current_request_token():
    class EmptyProvider:
        async def autocomplete(self,*args,**kwargs): return []
    result=resolve('số 1 đặng văn ngữ đống đa hà nội',provider_client=EmptyProvider())
    assert 'Đống Đa' in result['clarification_question']
