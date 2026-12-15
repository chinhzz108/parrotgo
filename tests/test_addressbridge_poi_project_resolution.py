from src.addressbridge.parser import parse_address
from src.addressbridge.resolver import resolve

class FakeProvider:
    def __init__(self,payload): self.payload=payload; self.calls=[]
    async def autocomplete(self,text,**kwargs): self.calls.append((text,kwargs)); return self.payload
    async def place(self,*args,**kwargs): return []

def current_gia_lam():
    return [{'display':'S203 Vinhomes Ocean Park, Xã Gia Lâm, Hà Nội','boundaries':[{'type':2,'name':'Gia Lâm','full_name':'Xã Gia Lâm'}]}]

def old_duong_xa():
    return [{'display':'S203 Ocean Park','data_old':{'boundaries':[{'type':2,'name':'Dương Xá','full_name':'Xã Dương Xá'}]}}]

def conflicting_names():
    return [{'display':'S203 Ocean Park, Xã Gia Lâm','boundaries':[{'type':2,'name':'Gia Lâm'}],'data_old':{'boundaries':[{'type':2,'name':'Dương Quang'}]}}]

def partial_old_but_current_location():
    return [{'display':'S203 Ocean Park, Xã Gia Lâm','boundaries':[{'type':2,'name':'Gia Lâm'}],'lat':20.99,'lng':105.95,'data_old':{'boundaries':[{'type':2,'name':'Đa Tốn'}]}}]

def test_poi_parser_extracts_project_and_building_without_street():
    parsed=parse_address('S203 ocean park gia lâm')
    assert parsed.input_type=='POI_OR_PROJECT'
    assert parsed.building_code=='S203'
    assert parsed.project_name=='Vinhomes Ocean Park'
    assert parsed.street_name is None
    assert parse_address('S2.03 Vinhomes Ocean Park').building_code=='S203'
    assert parse_address('tòa B Times City').building_code=='B'

def test_poi_current_name_always_calls_provider_and_resolves_without_question():
    provider=FakeProvider(current_gia_lam())
    result=resolve('S203 ocean park gia lâm',provider_client=provider)
    assert provider.calls and provider.calls[0][1]['display_type']==5
    assert result['input_type']=='POI_OR_PROJECT' and result['building_code']=='S203'
    assert result['resolved_locations'][0]['current_unit_code']=='00565'
    assert result['resolved_locations'][0]['confidence']=='VERIFIED_ADMIN'
    assert result['clarification_question'] is None
    assert result['house_level_verified'] is False

def test_poi_old_name_uses_crosswalk():
    result=resolve('S203 ocean park gia lâm',provider_client=FakeProvider(old_duong_xa()))
    assert result['resolved_locations'][0]['current_unit_code']=='00565'
    assert result['resolved_locations'][0]['confidence']=='VERIFIED_ADMIN'
    assert result['resolved_locations'][0]['evidence_status']=='PROVIDER_OLD_NAME_MATCHED_CROSSWALK'

def test_poi_conflicting_old_and_new_names_need_confirmation():
    result=resolve('S203 ocean park gia lâm',provider_client=FakeProvider(conflicting_names()))
    assert result['status']=='NEEDS_CLARIFICATION'
    assert all(x['confidence']=='NEEDS_CONFIRMATION' for x in result['resolved_locations'])
    assert len(result['clarification_options'])==3
    assert len([result['clarification_question']])==1

def test_poi_empty_provider_uses_marked_gazetteer_fallback():
    provider=FakeProvider([])
    result=resolve('S203 ocean park gia lâm',provider_client=provider)
    assert provider.calls
    assert result['provider_results']['provider_status']=='UNAVAILABLE'
    assert result['resolved_locations'][0]['confidence']=='NEEDS_CONFIRMATION'
    assert result['resolved_locations'][0]['evidence_status']=='GAZETTEER_FALLBACK_REQUIRES_CONFIRMATION'
    assert result['house_level_verified'] is False

def test_poi_invariants_hold_for_all_provider_outcomes():
    for payload in [current_gia_lam(),old_duong_xa(),conflicting_names(),[]]:
        result=resolve('S203 ocean park gia lâm',provider_client=FakeProvider(payload))
        assert result['house_level_verified'] is False and result['coordinates'] is None

def test_poi_coordinate_plus_trusted_ward_is_only_suggested():
    payload=[{'display':'S203 Ocean Park','lat':20.99,'lng':105.95}]
    result=resolve('S203 ocean park gia lâm',provider_client=FakeProvider(payload),trusted_geographic_context={'current_unit_code':'00565'})
    assert result['resolved_locations'][0]['confidence']=='SUGGESTED_BY_LOCATION'
    assert result['house_level_verified'] is False

def test_poi_current_location_disambiguates_partial_old_relation_without_house_verification():
    result=resolve('S203 ocean park gia lâm',provider_client=FakeProvider(partial_old_but_current_location()))
    assert result['resolved_locations'][0]['current_unit_code']=='00565'
    assert result['resolved_locations'][0]['confidence']=='SUGGESTED_BY_LOCATION'
    assert result['clarification_question'] is None
    assert result['resolved_locations'][0]['previous_names']==['Đa Tốn']
    assert result['house_level_verified'] is False
