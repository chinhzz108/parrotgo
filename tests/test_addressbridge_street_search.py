import asyncio
from src.addressbridge.resolver import resolve
from src.addressbridge.street_normalization import normalize_street,folded_street
from src.addressbridge.street_search import search_streets
from src.addressbridge.vietmap import VietMapError

def street_item(name='Trần Quốc Hoàn',district='Cầu Giấy',ref='street:1',score=.9,ward='Nghĩa Đô'):
    return {'ref_id':ref,'name':f'Phố {name}','display':f'Phố {name}, Phường {ward}, Hà Nội','score':score,'boundaries':[{'type':1,'name':district},{'type':2,'name':ward}],'lat':21.04,'lng':105.79}

class Provider:
    def __init__(self,items,geocode_items=None): self.items=items; self.geocode_items=geocode_items or []; self.calls=[]
    async def autocomplete(self,*a,**k): self.calls.append('autocomplete'); return self.items
    async def geocode(self,*a,**k): self.calls.append('geocode'); return self.geocode_items
    async def place(self,ref_id,**k): self.calls.append('place'); return []
    async def address_migration(self,*a,**k): self.calls.append('migration'); return []

class Down:
    async def autocomplete(self,*a,**k): raise VietMapError('timeout')

def test_vietnamese_normalization_preserves_and_folds_diacritics_separately():
    assert normalize_street('  Phố Trần Quốc Hoàn. ')=='trần quốc hoàn'
    assert folded_street('Trần Quốc Hoàn')=='tran quoc hoan'

def test_tran_quoc_hoang_suggests_observed_tran_quoc_hoan_with_district_conflict():
    result=resolve('Trần Quốc Hoàng, Hoàn Kiếm, Hà Nội',provider_client=Provider([street_item()]))
    assert result['status']=='DISTRICT_CONFLICT'
    assert result['successors']==[] and result['primary_result'] is None
    assert result['street_candidates'][0]['official_street_name']=='Trần Quốc Hoàn'
    assert result['street_candidates'][0]['district_agreement'] is False
    assert 'Có phải bác muốn đến phố này không' in result['clarification_question']

def test_unpunctuated_district_context_is_used_for_area_ranking():
    items=[street_item(ref='a',ward='Nghĩa Đô'),street_item(ref='b',ward='Cầu Giấy'),street_item(ref='c',ward='Cầu Giấy')]
    result=resolve('trần quốc hoàng cầu giấy',provider_client=Provider(items))
    assert [(x['official_street_name'],x['matched_geographic_context']) for x in result['street_candidates']]==[
        ('Trần Quốc Hoàn','Cầu Giấy'),('Trần Quốc Hoàn','Nghĩa Đô')
    ]
    assert result['street_candidates'][0]['administrative_context_agreement'] is True

def test_accentless_and_typo_queries_retrieve_provider_observation():
    for query in ('tran quoc hoan','Trần Quóc Hoàn','chần quốc hoàn'):
        found=asyncio.run(search_streets(query,district='Cầu Giấy',provider_client=Provider([street_item()])))
        assert found['candidates'][0]['official_street_name']=='Trần Quốc Hoàn'
        assert found['candidates'][0]['source']=='vietmap-autocomplete-v4'

def test_exact_street_wrong_district_is_conflict_not_address_confirmation():
    result=resolve('10 phố Trần Quốc Hoàn, Hoàn Kiếm, Hà Nội',provider_client=Provider([street_item()]))
    assert result['status']=='DISTRICT_CONFLICT'
    assert result['house_level_verified'] is False and result['successors']==[]

def test_street_only_and_house_alley_queries_preserve_parsed_input():
    street=resolve('Trần Quốc Hoàng Hà Nội',provider_client=Provider([street_item()]))
    nested=resolve('Số 12 ngõ 4 ngách 3 Trần Quốc Hoàng, Hà Nội',provider_client=Provider([street_item()]))
    assert street['street_candidates'] and nested['street_candidates']
    assert nested['parsed_address']['house_number']=='12'
    assert nested['parsed_address']['alley_number']=='4'
    assert nested['parsed_address']['sub_alley_number']=='3'

def test_administrative_only_provider_result_is_not_a_street_candidate():
    provider=Provider([{'display':'Phường Cửa Nam, Hà Nội','boundaries':[{'type':2,'name':'Cửa Nam'}]}])
    result=resolve('Đường Không Có Thật, Hà Nội',provider_client=provider)
    assert result['street_candidates']==[]
    assert result.get('primary_result') is None
    assert result['house_level_verified'] is False

def test_provider_unavailable_has_explicit_state_without_fabrication():
    result=resolve('Trần Quốc Hoàng',provider_client=Down())
    assert result['status']=='PROVIDER_UNAVAILABLE'
    assert result['street_candidates']==[] and result['successors']==[]

def test_fuzzy_suggestion_never_confirms_unique_current_address():
    result=resolve('Trần Quốc Hoàng Hà Nội',provider_client=Provider([street_item()]))
    assert result['status']=='FUZZY_STREET_CANDIDATES'
    assert result['clarification_options']==['Trần Quốc Hoàn — Nghĩa Đô']
    assert result['successors']==[] and result['coordinates'] is None

def test_ranking_tie_is_ambiguous_and_limited_to_three_voice_options():
    items=[street_item('Trần Quốc Hoàn','Cầu Giấy','a',.90),street_item('Trần Quốc Hoàng','Nam Từ Liêm','b',.89),street_item('Trần Quốc Toản','Hoàn Kiếm','c',.40),street_item('Trần Quốc Vượng','Cầu Giấy','d',.30)]
    result=resolve('Trần Quốc Hoan Hà Nội',provider_client=Provider(items))
    assert result['status']=='AMBIGUOUS_STREET'
    assert len(result['street_candidates'])<=3 and len(result['clarification_options'])<=3
    assert result['primary_result'] is None

def test_geocode_is_used_when_autocomplete_has_only_admin_area():
    p=Provider([{'display':'Phường Nghĩa Đô, Hà Nội','boundaries':[{'type':2,'name':'Nghĩa Đô'}]}],[street_item()])
    found=asyncio.run(search_streets('Trần Quốc Hoàng',district='Cầu Giấy',provider_client=p))
    assert p.calls[:3]==['autocomplete','autocomplete','geocode']
    assert found['candidates'][0]['official_street_name']=='Trần Quốc Hoàn'

def test_same_street_and_area_are_deduplicated_but_different_wards_remain():
    items=[street_item(ref='a',ward='Cầu Giấy'),street_item(ref='b',ward='Cầu Giấy'),street_item(ref='c',ward='Nghĩa Đô')]
    found=asyncio.run(search_streets('Trần Quốc Hoàng',district='Cầu Giấy',provider_client=Provider(items)))
    assert [(x['official_street_name'],x['matched_geographic_context']) for x in found['candidates']]==[
        ('Trần Quốc Hoàn','Cầu Giấy'),('Trần Quốc Hoàn','Nghĩa Đô')
    ]
    assert found['candidates'][0]['administrative_context_agreement'] is True
