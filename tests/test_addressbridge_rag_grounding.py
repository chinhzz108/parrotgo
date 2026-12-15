from src.addressbridge.rag import augment_with_rag,evidence_index
from src.addressbridge.resolver import resolve

class CurrentGiaLamProvider:
    async def autocomplete(self,*args,**kwargs):
        return [{'display':'S203 Ocean Park, Xã Gia Lâm','boundaries':[{'type':2,'name':'Gia Lâm'}]}]
    async def place(self,*args,**kwargs): return []

def test_rag_index_contains_official_units_legal_and_nso_chunks():
    types={item['evidence_type'] for item in evidence_index()}
    assert {'OFFICIAL_CURRENT_UNIT','LEGAL_RELATION','NSO_RELATION'} <= types

def test_current_unit_answer_is_grounded_by_2025_snapshot():
    result=resolve('Phường Ba Đình, Hà Nội')
    assert result['rag']['grounding_status']=='GROUNDED'
    claim=result['rag']['grounded_claims'][0]
    assert claim['grounding_status']=='CURRENT_UNIT_GROUNDED'
    assert 'NEW-00004' in claim['supporting_evidence_ids']

def test_old_to_new_claim_retrieves_exact_legal_pair_and_clause():
    result=resolve('Phường Trúc Bạch, Quận Ba Đình, Hà Nội')
    claim=next(x for x in result['rag']['grounded_claims'] if x['claim_id']=='PAIR-00004-00004')
    assert claim['grounding_status']=='LEGALLY_GROUNDED'
    evidence={x['evidence_id']:x for x in result['rag']['retrieved_evidence']}
    assert any(evidence[eid]['clause']=='Điều 1, khoản 3' for eid in claim['supporting_evidence_ids'])

def test_poi_rag_keeps_provider_as_unverified_candidate_evidence():
    result=resolve('S203 ocean park gia lâm',provider_client=CurrentGiaLamProvider())
    assert result['rag']['grounding_status']=='GROUNDED'
    provider=next(x for x in result['rag']['retrieved_evidence'] if x['evidence_type']=='PROVIDER_CANDIDATE')
    assert provider['verification_status']=='PROVIDER_CANDIDATE_UNVERIFIED'
    assert result['house_level_verified'] is False

def test_rag_abstains_when_no_claim_has_retrievable_evidence():
    result=augment_with_rag({'successors':[],'branches':[],'resolved_locations':[]},'không rõ địa chỉ')
    assert result['rag']['abstained'] is True
    assert result['rag']['grounding_status']=='ABSTAIN'
    assert result['rag']['retrieved_evidence']==[]

def test_rag_citations_are_inspectable_source_records():
    result=resolve('Phường Trúc Bạch, Quận Ba Đình, Hà Nội')
    legal=[x for x in result['rag']['retrieved_evidence'] if x['evidence_type']=='LEGAL_RELATION']
    assert legal and all(x['source_path'].startswith('data/processed/') and x['source_id'] for x in legal)
