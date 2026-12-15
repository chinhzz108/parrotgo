import json
from src.addressbridge.resolver import resolve
from src.addressbridge.vietmap import VietMapError

RAW='Số 8, ngõ 8B Lê Ngọc Hân, Hai Bà Trưng, Hà Nội'

def item(current='Hai Bà Trưng',score=None,old='Phạm Đình Hổ'):
    value={
        'display':f'Số 8 Ngõ 8b Lê Ngọc Hân, Phường {current}, Thành Phố Hà Nội',
        'name':'Số 8 Ngõ 8b Lê Ngọc Hân','boundaries':[{'type':2,'name':current}],
        'lat':21.0,'lng':105.8,
    }
    if old: value['data_old']={'display':f'Phường {old}, Quận Hai Bà Trưng','boundaries':[{'type':2,'name':old}]}
    if score is not None: value['score']=score
    return value

class Provider:
    def __init__(self,payload): self.payload=payload; self.calls=[]
    async def autocomplete(self,*args,**kwargs): self.calls.append(('autocomplete',args,kwargs)); return self.payload
    async def place(self,*args,**kwargs): self.calls.append(('place',args,kwargs)); return []

class FailureProvider:
    async def autocomplete(self,*args,**kwargs): raise VietMapError('rate limit or timeout')

class MustNotCall:
    async def autocomplete(self,*args,**kwargs): raise AssertionError('FULL relation must not call provider')

def test_provider_hai_ba_trung_selects_primary_and_keeps_cua_nam_alternative():
    provider=Provider([item()])
    result=resolve(RAW,provider_client=provider)
    assert provider.calls[0][0]=='autocomplete'
    assert result['primary_result']['new_code']=='00256'
    assert result['primary_result']['display_address']=='Số 8, ngõ 8B Lê Ngọc Hân, Phường Hai Bà Trưng, Hà Nội'
    assert result['primary_result']['provider_badge']=='Gợi ý theo vị trí (VietMap)'
    assert [x['new_code'] for x in result['alternative_results']]==['00082']
    old=result['alternative_results'][0]['from'][0]
    assert (old['old_name'],old['relationship_label_vi'],old['clauses'])==('Phạm Đình Hổ','một phần',['Điều 1, khoản 2'])
    assert 'Lê Ngọc Hân, Hai Bà Trưng, Phường' not in result['primary_result']['display_address']

def test_provider_cua_nam_selects_opposite_primary():
    result=resolve(RAW,provider_client=Provider([item('Cửa Nam')]))
    assert result['primary_result']['new_code']=='00082'
    assert [x['new_code'] for x in result['alternative_results']]==['00256']

def test_provider_outside_legal_set_requires_confirmation():
    result=resolve(RAW,provider_client=Provider([item('Ba Đình')]))
    assert result['primary_result'] is None
    assert result['status']=='NEEDS_CONFIRMATION'
    assert result['provider_selection']['status']=='CONFLICT_WITH_CROSSWALK'
    assert {x['new_code'] for x in result['successors']}=={'00082','00256'}
    assert result['provider_conflicts'][0]['new_code']=='00004'

def test_provider_failure_falls_back_to_both_legal_options():
    result=resolve(RAW,provider_client=FailureProvider())
    assert result['primary_result'] is None
    assert {x['new_code'] for x in result['successors']}=={'00082','00256'}
    assert 'Chưa có dữ liệu vị trí để thu hẹp.' in result['display']['explanation']
    assert result['provider_results']['provider_status']=='UNAVAILABLE'

def test_old_style_provider_name_is_crosswalked_but_not_selected_as_primary():
    old_only={'display':'Phường Phạm Đình Hổ, Quận Hai Bà Trưng','boundaries':[{'type':2,'name':'Phạm Đình Hổ'}]}
    result=resolve(RAW,provider_client=Provider([old_only]))
    assert result['primary_result'] is None
    assert {x['new_code'] for x in result['successors']}=={'00082','00256'}
    assert all('Phạm Đình Hổ' not in x['display_address'] for x in result['successors'])

def test_close_provider_results_for_different_wards_are_not_forced():
    result=resolve(RAW,provider_client=Provider([item('Hai Bà Trưng',.91),item('Cửa Nam',.89)]))
    assert result['primary_result'] is None
    assert result['status']=='NEEDS_CONFIRMATION'
    assert result['provider_selection']['status']=='CONFLICTING_TOP_RESULTS'

def test_full_transfer_skips_provider():
    result=resolve('Phường Trúc Bạch, Quận Ba Đình, Hà Nội',provider_client=MustNotCall())
    assert result['status']=='RESOLVED_FULL_TRANSFER'
    assert result['successors'][0]['new_code']=='00004'
    assert result['provider_results']['provider_status']=='NOT_QUERIED'

def test_dang_van_ngu_is_not_forced_when_provider_has_no_result():
    result=resolve('Số 1 đặng văn ngữ đống đa hà nội',provider_client=Provider([]))
    assert result.get('primary_result') is None
    assert result['status'] in {'NEEDS_CLARIFICATION','NEEDS_CONFIRMATION'}

def test_safety_invariants_and_no_key_leak():
    result=resolve(RAW,provider_client=Provider([item()]))
    assert result['house_level_verified'] is False
    assert all('Việt Nam' not in x['display_address'] for x in result['successors'])
    serialized=json.dumps(result,ensure_ascii=False)
    assert 'VIETMAP_API_KEY' not in serialized and 'apikey' not in serialized.casefold()

def test_provider_old_boundary_without_display_is_schema_safe():
    payload=[item()]
    payload[0]['data_old']={'boundaries':[{'type':2,'name':'Phạm Đình Hổ'}]}
    result=resolve(RAW,provider_client=Provider(payload))
    assert result['primary_result']['new_code']=='00256'
