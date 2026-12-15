from __future__ import annotations
import hashlib,json
from functools import lru_cache
from pathlib import Path
from .street_normalization import normalize_street,folded_street,canonical_display,extract_provider_street
from .street_ranking import rank_features
from .vietmap import VietMapError,validate_provider_payload

ROOT=Path(__file__).resolve().parents[2]

@lru_cache(maxsize=1)
def local_index():
    path=Path(__file__).with_name('street_index.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []

def _district(item):
    if item.get('district'): return str(item['district']).removeprefix('Quận ').removeprefix('Huyện ')
    for boundary in item.get('boundaries') or []:
        if isinstance(boundary,dict) and boundary.get('type')==1:
            return str(boundary.get('name') or boundary.get('full_name') or '').replace('Quận ','').replace('Huyện ','') or None
    return None

def _candidate(name,query,*,source,street_id=None,aliases=None,district=None,current_context=None,ref_id=None,item=None,verification='PROVIDER_OBSERVED'):
    item=item or {}; features=rank_features(query,name,district_input=None,district_candidate=district,provider_supported=source.startswith('vietmap'),location_specificity='HOUSE' if item.get('hs_num') else 'STREET')
    contexts=current_context or []
    matched_context=', '.join(contexts) or (f'Quận/Huyện {district}' if district else None)
    stable=street_id or ref_id or 'observed-'+hashlib.sha256(f'{source}|{name}|{district}'.encode()).hexdigest()[:16]
    return {'street_id':stable,'official_street_name':canonical_display(name),'aliases':aliases or [],'normalized_name':normalize_street(name),'historical_district':district,'current_administrative_context':contexts,'matched_geographic_context':matched_context,'provider_ref_id':ref_id,'source':source,'source_version':'vietmap-v4-live-observation' if source.startswith('vietmap') else 'addressbridge-local-index-v1','verification_status':verification,'latitude':item.get('lat'),'longitude':item.get('lng') or item.get('lon'),**features}

async def search_streets(query:str,*,district=None,provider_client=None,limit=3):
    candidates=[]; qn=normalize_street(query); qf=folded_street(query)
    for row in local_index():
        names=[row['official_street_name'],*(row.get('aliases') or [])]
        exact=any(normalize_street(x)==qn for x in names)
        folded=any(folded_street(x)==qf for x in names)
        if exact or folded:
            candidate=_candidate(row['official_street_name'],query,source=row['source'],street_id=row['street_id'],aliases=row.get('aliases'),district=row.get('historical_district'),current_context=row.get('current_administrative_context'),ref_id=row.get('provider_ref_id'),verification=row['verification_status'])
            candidate['match_type']='EXACT' if exact else 'NORMALIZED_ALIAS'; candidates.append(candidate)
    provider_status='NOT_QUERIED'; evidence=[]
    if provider_client:
        provider_status='RESPONDED'
        try:
            payload=await provider_client.autocomplete(', '.join(x for x in [query,district,'Hà Nội'] if x),display_type=5)
            items=validate_provider_payload(payload,endpoint='autocomplete')
            has_ref=any(x.get('ref_id') or x.get('refid') for x in items)
            if district and not has_ref and not any(extract_provider_street(x) for x in items):
                widened=validate_provider_payload(await provider_client.autocomplete(f'{query}, Hà Nội',display_type=5),endpoint='autocomplete')
                items+=widened; evidence.append({'endpoint':'autocomplete-v4','scope':'hanoi-wide'})
            if not any(extract_provider_street(x) for x in items) and hasattr(provider_client,'geocode'):
                items+=validate_provider_payload(await provider_client.geocode(', '.join(x for x in [query,district,'Hà Nội'] if x),display_type=5),endpoint='geocode')
            for item in items:
                ref=item.get('ref_id') or item.get('refid'); detail=item
                if ref and hasattr(provider_client,'place'):
                    try:
                        place=validate_provider_payload(await provider_client.place(ref,display_type=5),endpoint='place')
                        if place: detail={**item,**place[0]}; evidence.append({'endpoint':'place-v4','ref_id':ref})
                    except (VietMapError,RuntimeError): pass
                name=extract_provider_street(detail) or extract_provider_street(item)
                if not name: continue
                current=[b.get('full_name') or b.get('name') for b in detail.get('boundaries') or [] if isinstance(b,dict) and b.get('type')==2]
                c=_candidate(name,query,source='vietmap-autocomplete-v4',district=_district(detail) or _district(item),current_context=current,ref_id=ref,item=detail)
                c['match_type']='PROVIDER_OBSERVED'; c.update(rank_features(query,name,district_input=district,district_candidate=c['historical_district'],provider_supported=True,location_specificity='HOUSE' if detail.get('hs_num') else 'STREET'))
                candidates.append(c); evidence.append({'endpoint':'autocomplete-v4','ref_id':ref,'display':item.get('display')})
        except (VietMapError,TimeoutError,RuntimeError): provider_status='UNAVAILABLE'
    dedup={}
    for candidate in candidates:
        geographic_identity=candidate.get('matched_geographic_context') or candidate.get('historical_district') or candidate.get('provider_ref_id') or ''
        key=(folded_street(candidate['official_street_name']),folded_street(geographic_identity))
        if key not in dedup or candidate['ranking_score']>dedup[key]['ranking_score']: dedup[key]=candidate
    for candidate in dedup.values():
        context=candidate.get('matched_geographic_context')
        if district and context:
            context_match=folded_street(district) in folded_street(context)
            candidate['administrative_context_agreement']=context_match
            if context_match:
                candidate['ranking_score']=round(min(100,candidate['ranking_score']+7),2)
                candidate['score_explanation'].append('current administrative context agreement')
    ranked=sorted(dedup.values(),key=lambda x:(-x['ranking_score'],x['street_id']))[:limit]
    if ranked and provider_client and hasattr(provider_client,'address_migration'):
        try:
            migration=await provider_client.address_migration(f"{ranked[0]['official_street_name']}, Hà Nội",migrate_type=1)
            evidence.append({'endpoint':'migration-v3','candidate_count':len(migration) if isinstance(migration,list) else 1})
        except (VietMapError,RuntimeError): pass
    return {'query':query,'district_input':district,'provider_status':provider_status,'candidates':ranked,'evidence':evidence,'coverage_note':'Local index is intentionally limited; provider observations are candidates, not verified street ground truth.'}
