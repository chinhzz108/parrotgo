from __future__ import annotations
import csv
from functools import lru_cache
from pathlib import Path
from typing import Any

from .resources_data import DATA_ROOT as ROOT

def _rows(relative_path):
    path=ROOT/relative_path
    with path.open(encoding='utf-8-sig',newline='') as handle:
        return list(csv.DictReader(handle))

@lru_cache(maxsize=1)
def evidence_index():
    """Build immutable evidence chunks from approved local snapshots."""
    chunks=[]
    for row in _rows('data/processed/hanoi_new_units.csv'):
        chunks.append({
            'evidence_id':f"NEW-{row['official_code']}",
            'evidence_type':'OFFICIAL_CURRENT_UNIT',
            'source_path':'data/processed/hanoi_new_units.csv',
            'source_id':row['source_id'],
            'current_unit_code':row['official_code'],
            'current_unit_name':row['name_vi'],
            'snapshot':'2025-07-01',
            'clause':row['source_reference'],
            'verification_status':row['verification_status'],
            'retrieval_score':1.0,
        })
    legal_pairs=set()
    for row in _rows('data/processed/hanoi_legal_crosswalk_verified.csv'):
        pair=(row['old_unit_code'],row['new_unit_code'])
        legal_pairs.add(pair)
        chunks.append({
            'evidence_id':f"LEGAL-{row['mapping_id']}",
            'evidence_type':'LEGAL_RELATION',
            'source_path':'data/processed/hanoi_legal_crosswalk_verified.csv',
            'source_id':row['legal_document_id'],
            'old_unit_code':row['old_unit_code'],
            'old_unit_name':row['old_unit_name'],
            'current_unit_code':row['new_unit_code'],
            'current_unit_name':row['new_unit_name'],
            'relationship_type':row['relationship_type'],
            'clause':f"{row['article_number']}, khoản {row['clause_number']}",
            'source_text_reference':row['source_text_reference'],
            'verification_status':row['verification_status'],
            'retrieval_score':1.0,
        })
    for row in _rows('data/processed/hanoi_crosswalk.csv'):
        pair=(row['old_unit_code'],row['new_unit_code'])
        chunks.append({
            'evidence_id':f"NSO-{row['mapping_id']}",
            'evidence_type':'NSO_RELATION',
            'source_path':'data/processed/hanoi_crosswalk.csv',
            'source_id':row['source_id'],
            'old_unit_code':row['old_unit_code'],
            'old_unit_name':row['old_unit_name'],
            'current_unit_code':row['new_unit_code'],
            'current_unit_name':row['new_unit_name'],
            'relationship_type':row['relationship_type'],
            'effective_from':row['effective_from'],
            'verification_status':row['verification_status'],
            'has_direct_legal_chunk':pair in legal_pairs,
            'retrieval_score':0.85,
        })
    return tuple(chunks)

def _successors(result):
    direct=list(result.get('successors') or [])
    for branch in result.get('branches') or []: direct.extend(branch.get('successors') or [])
    unique={}
    for successor in direct:
        key=(successor.get('new_code'),tuple((item.get('old_code'),item.get('relationship_type')) for item in successor.get('from') or []))
        unique[key]=successor
    return list(unique.values())

def retrieve_evidence(result,raw_text):
    """Exact-code retrieval first; provider evidence remains a separate signal."""
    index=evidence_index(); retrieved=[]; claims=[]
    for successor in _successors(result):
        code=successor.get('new_code')
        sources=successor.get('from') or []
        if not sources:
            matches=[x for x in index if x['evidence_type']=='OFFICIAL_CURRENT_UNIT' and x['current_unit_code']==code]
            retrieved.extend(matches)
            claims.append({'claim_id':f'CURRENT-{code}','claim':f"Đơn vị hiện nay là {successor.get('new_name')} ({code})",'supporting_evidence_ids':[x['evidence_id'] for x in matches],'grounding_status':'CURRENT_UNIT_GROUNDED' if matches else 'UNSUPPORTED'})
            continue
        for source in sources:
            old_code=source.get('old_code')
            legal=[x for x in index if x['evidence_type']=='LEGAL_RELATION' and x['old_unit_code']==old_code and x['current_unit_code']==code]
            nso=[x for x in index if x['evidence_type']=='NSO_RELATION' and x['old_unit_code']==old_code and x['current_unit_code']==code]
            selected=legal or nso
            retrieved.extend(selected)
            claims.append({'claim_id':f'PAIR-{old_code}-{code}','claim':f"{source.get('old_name')} ({old_code}) → {successor.get('new_name')} ({code})",'supporting_evidence_ids':[x['evidence_id'] for x in selected],'grounding_status':'LEGALLY_GROUNDED' if legal else ('NSO_CANDIDATE_GROUNDED' if nso else 'UNSUPPORTED')})
    provider=result.get('provider_results') or {}
    if provider.get('provider_status')=='RESPONDED':
        displays=[x.get('display') for x in provider.get('provider_results') or [] if isinstance(x,dict) and x.get('display')]
        retrieved.append({'evidence_id':'PROVIDER-LIVE-RESPONSE','evidence_type':'PROVIDER_CANDIDATE','source_id':'vietmap-autocomplete-v4','query':provider.get('query') or raw_text,'display_values':displays[:5],'verification_status':'PROVIDER_CANDIDATE_UNVERIFIED','retrieval_score':0.6})
    dedup={item['evidence_id']:item for item in retrieved}
    return sorted(dedup.values(),key=lambda x:(-x['retrieval_score'],x['evidence_id'])),claims

def augment_with_rag(result:dict[str,Any],raw_text:str):
    evidence,claims=retrieve_evidence(result,raw_text)
    states={claim['grounding_status'] for claim in claims}
    if not claims or 'UNSUPPORTED' in states: overall='ABSTAIN'
    elif 'NSO_CANDIDATE_GROUNDED' in states: overall='PARTIALLY_GROUNDED'
    else: overall='GROUNDED'
    locations=result.get('resolved_locations') or []
    if overall=='ABSTAIN': answer='Chưa đủ bằng chứng nguồn để kết luận tên hành chính hiện nay.'
    elif locations:
        names=', '.join(dict.fromkeys(f"{x['current_unit_name']} ({x['current_unit_code']})" for x in locations))
        answer=f"Tên hành chính hiện nay được truy xuất: {names}. Kết quả không xác minh căn hộ hoặc điểm đón."
    else:
        names=', '.join(dict.fromkeys(f"{s.get('new_name')} ({s.get('new_code')})" for s in _successors(result)))
        answer=f"Các đơn vị hiện nay có bằng chứng truy xuất: {names}." if names else 'Chưa có ứng viên hành chính được nguồn hỗ trợ.'
    result['rag']={'retrieval_mode':'EXACT_CODE_AND_RELATION_FIRST','query':raw_text,'retrieved_evidence':evidence,'grounded_claims':claims,'grounding_status':overall,'answer':answer,'abstained':overall=='ABSTAIN'}
    return result
