from src.addressbridge.era import parse_context
from src.addressbridge.resolver import resolve
from src.addressbridge.era import OLD

def successors(r): return {x['new_code']:x for x in r.get('successors',[])}

def test_street_district_name_is_not_swallowed_and_era_is_ambiguous():
    class EmptyProvider:
        async def autocomplete(self,*args,**kwargs): return []
    r=resolve('số 1 đặng văn ngữ đống đa hà nội',provider_client=EmptyProvider())
    assert r['parsed']['street']=='đặng văn ngữ'
    assert r['parsed']['house_number']=='1'
    assert r['era_detected']=='AMBIGUOUS'
    assert r['status']=='NEEDS_CLARIFICATION'
    assert 'đống đa' not in r['parsed']['street'].casefold() and 'hà nội' not in r['parsed']['street'].casefold()

def test_old_full_transfer_has_pair_clause():
    r=resolve('Phường Trúc Bạch, Quận Ba Đình, Hà Nội'); s=successors(r)
    assert r['status']=='RESOLVED_FULL_TRANSFER' and s['00004']['from'][0]['relationship_type']=='FULL_AREA_TRANSFER'
    assert 'Điều 1, khoản 3' in s['00004']['from'][0]['clauses']

def test_new_ward_is_resolved_directly_with_snapshot():
    r=resolve('Phường Ba Đình, Hà Nội')
    assert r['status']=='RESOLVED_INPUT_ALREADY_POST_MERGER' and successors(r)['00004']['snapshot']=='2025-07-01'

def test_gt020_hang_ma_full_clause_one():
    r=resolve('Phường Hàng Mã, Quận Hoàn Kiếm'); assert 'Điều 1, khoản 1' in successors(r)['00070']['from'][0]['clauses']

def test_cua_nam_old_has_four_successors_and_ambiguous_bare_name():
    old=resolve('Phường Cửa Nam, Quận Hoàn Kiếm'); assert set(successors(old))=={'00070','00082','00004','00226'}
    bare=resolve('Phường Cửa Nam, Hà Nội'); assert bare['era_detected']=='AMBIGUOUS' and len(bare['branches'])==2

def test_lang_ha_and_ngoc_ha_preserve_all_candidates():
    assert set(successors(resolve('Phường Láng Hạ, Quận Đống Đa'))) == {'00025','00199','00235'}
    assert set(successors(resolve('Phường Ngọc Hà, Quận Ba Đình'))) == {'00004','00008'}

def test_house_level_never_verified():
    for text in ['Phường Ba Đình, Hà Nội','Phường Trúc Bạch, Quận Ba Đình']:
        assert resolve(text)['house_level_verified'] is False

class DangVanNguProvider:
    async def autocomplete(self,*args,**kwargs):
        return [
            {'display':'1 Đặng Văn Ngữ, Phường Kim Liên','data_old':{'display':'Phường Nam Đồng, Quận Đống Đa'}},
            {'display':'Phường Đống Đa','data_old':{'display':'Phường Trung Liệt, Quận Đống Đa'}},
            {'display':'Phường Kim Liên, Quận Đống Đa'},
        ]
    async def place(self,*args,**kwargs): return []

def test_dang_van_ngu_ambiguous_branches_and_complete_pair_clauses():
    r=resolve('số 1 đặng văn ngữ đống đa hà nội',provider_client=DangVanNguProvider())
    assert r['era_detected']=='AMBIGUOUS' and r['status']=='NEEDS_CLARIFICATION'
    assert [b['interpretation'] for b in r['branches']]==['NEW','OLD']
    assert [s['new_code'] for s in r['branches'][0]['successors']]==['00235']
    old_branch=r['branches'][1]
    assert {x['official_code'] for x in old_branch['historical_administrative_candidates']}=={'00217','00208','00229'}
    pairs={(f['old_code'],s['new_code']):(f['relationship_type'],f['clauses']) for s in old_branch['successors'] for f in s['from']}
    assert pairs[('00217','00235')][1]==['Điều 1, khoản 9']
    assert pairs[('00217','00229')][1]==['Điều 1, khoản 10']
    assert pairs[('00217','00190')][1]==['Điều 1, khoản 13']
    assert pairs[('00208','00235')][1]==['Điều 1, khoản 9']
    assert pairs[('00208','00229')][1]==['Điều 1, khoản 10']
    assert pairs[('00208','00226')][1]==['Điều 1, khoản 11']
    assert pairs[('00229','00229')]==('FULL_AREA_TRANSFER',['Điều 1, khoản 10'])
    assert all('relationship_type' not in x for x in r['current_administrative_candidates'])
    assert r['house_level_verified'] is False
    assert any('có thể chưa đầy đủ' in note for note in r['notes'])

def test_dang_van_ngu_old_codes_match_historical_snapshot():
    by_code={x['official_code']:x for x in OLD}
    assert (by_code['00217']['name'],by_code['00217']['parent_district_name'])==('Trung Liệt','Quận Đống Đa')
    assert (by_code['00208']['name'],by_code['00208']['parent_district_name'])==('Nam Đồng','Quận Đống Đa')

def test_successors_are_sorted_by_new_code():
    r=resolve('số 1 đặng văn ngữ đống đa hà nội',provider_client=DangVanNguProvider())
    codes=[s['new_code'] for s in r['branches'][1]['successors']]
    assert codes==sorted(codes)
