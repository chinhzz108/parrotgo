from __future__ import annotations
from .parser import parse_address
from .era import parse_context, classify_era, OLD, NEW
from .candidate_retriever import find_old,retrieve,rows,ROOT
from .clarification import question
import asyncio
import re
import json
from pathlib import Path
from difflib import SequenceMatcher
from functools import lru_cache
from .vietmap import VietMapClient, VietMapError, validate_provider_payload
from .gazetteer import find_project
from .normalization import matching_key
from .rag import augment_with_rag
from .street_search import search_streets
from .street_normalization import folded_street

@lru_cache(maxsize=1)
def _street_gazetteer():
    path=Path(__file__).with_name('street_gazetteer.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []

def _street_inferred_old_units(c):
    street_key=matching_key(c.get('street') or '')
    district_key=matching_key(c.get('old_district')) if c.get('old_district') else ''
    codes={row['old_unit_code'] for row in _street_gazetteer()
           if matching_key(row['street_name']) in street_key
           and (not district_key or district_key==matching_key(row['former_district']))}
    return [row for row in OLD if row['official_code'] in codes]

def _run(coro):
    try: asyncio.get_running_loop()
    except RuntimeError: return asyncio.run(coro)
    # FastAPI endpoint is sync today; tests and callers with an active loop can
    # inject a fake result or use the async provider directly.
    raise VietMapError("provider fallback cannot run inside an active event loop")

def _street_first(raw_text, parsed, district, provider_client=None,query_override=None):
    query=query_override or ", ".join(dict.fromkeys(x for x in [parsed.get("address_detail"), parsed.get("historical_ward"), district, 'Hà Nội'] if x))
    result={"lookup_strategy":"STREET_FIRST_LOOKUP","query":query,"provider_status":"NOT_QUERIED","provider_results":[],"old_candidates":[]}
    if provider_client is None:
        result['provider_status']='UNAVAILABLE'; result['error_category']='provider client not injected'
        return result
    client=provider_client
    try:
        payload=_run(client.autocomplete(query,display_type=5))
        items=validate_provider_payload(payload,endpoint="autocomplete")
        result["provider_status"]="RESPONDED"; result["provider_results"]=items
        refs=[x.get("ref_id") or x.get("refid") for x in items if isinstance(x,dict)]
        if refs:
            result["place_results"]=[]
            for ref in refs[:3]:
                try: result["place_results"].append(validate_provider_payload(_run(client.place(ref,display_type=5)),endpoint="place"))
                except VietMapError: result["place_results"].append({"ref_id":ref,"status":"UNAVAILABLE"})
        combined=" ".join(str(x) for x in items).casefold()
        district_key=matching_key(district) if district else ''
        def provider_mentions_old(row):
            name=row["name"].casefold()
            if name in combined: return True
            # Compound historical names may be rendered by the provider as the
            # component ward only (e.g. "Trung Tự" from "Phương Liên - Trung Tự").
            return any(part.strip() and len(part.strip()) >= 4 and part.strip() in combined for part in name.split('-'))
        result["old_candidates"]=[r for r in rows(ROOT/"data/processed/hanoi_old_units.csv") if (not district_key or district_key in matching_key(r["parent_district_name"])) and provider_mentions_old(r)]
        return result
    except (VietMapError, TimeoutError, RuntimeError) as exc:
        result["provider_status"]="UNAVAILABLE"; result["error_category"]=str(exc); return result

def _provider_ranked_units(fallback,parsed):
    """Classify provider wards against official snapshots; never pass names through."""
    new_by_key={_admin_key(row['name_vi']):row for row in NEW}
    old_by_key={}
    for row in OLD: old_by_key.setdefault(_admin_key(row['name']),[]).append(row)
    ranked=[]
    def names(item):
        values=[]
        if item.get('ward'): values.append(item['ward'])
        values.extend((b.get('name') or b.get('full_name')) for b in item.get('boundaries') or [] if isinstance(b,dict) and b.get('type')==2)
        return [x for x in values if x]
    def score(item):
        explicit=item.get('score',item.get('confidence'))
        if isinstance(explicit,(int,float)): return float(explicit)
        raw_display=' '.join(str(item.get(k,'')) for k in ('name','street','display','address')).strip()
        display=matching_key(raw_display) if raw_display else ''
        street=matching_key(parsed.get('street_name') or parsed.get('street') or '') if (parsed.get('street_name') or parsed.get('street')) else ''
        similarity=SequenceMatcher(None,street,display).ratio() if street else 0.0
        house=str(parsed.get('house_number') or '')
        return similarity+(0.5 if house and house in display.split() else 0.0)
    def inspect(item,is_historical=False):
        if not isinstance(item,dict): return
        for name in names(item):
            key=_admin_key(name)
            if not is_historical and key in new_by_key:
                ranked.append({'era':'NEW','unit':new_by_key[key],'score':score(item),'latitude':item.get('lat'),'longitude':item.get('lng') or item.get('lon'),'display':item.get('display'),'source':'vietmap'})
            elif key in old_by_key:
                for unit in old_by_key[key]: ranked.append({'era':'OLD','unit':unit,'score':score(item),'latitude':item.get('lat'),'longitude':item.get('lng') or item.get('lon'),'display':item.get('display'),'source':'vietmap'})
        if isinstance(item.get('data_old'),dict): inspect(item['data_old'],True)
        if isinstance(item.get('data_new'),dict): inspect(item['data_new'],False)
    for item in fallback.get('provider_results') or []: inspect(item)
    for group in fallback.get('place_results') or []:
        for item in group if isinstance(group,list) else [group]: inspect(item)
    unique={}
    for item in ranked:
        key=(item['era'],item['unit']['official_code'])
        if key not in unique or item['score']>unique[key]['score']: unique[key]=item
    return sorted(unique.values(),key=lambda item:(-item['score'],item['unit']['official_code']))

def _resolve_core(raw_text:str,reference_date="2025-06-30",trusted_geographic_context=None,provider_client=None):
    parsed=parse_address(raw_text)
    context=parse_context(raw_text)
    context['input_type']=parsed.input_type
    context['building_code']=parsed.building_code
    context['project_name']=parsed.project_name
    context['address_detail']=parsed.address_detail
    era=classify_era(parsed,context)
    context['era_detected']=era

    if parsed.input_type=='POI_OR_PROJECT':
        return _resolve_poi(raw_text,parsed,context,provider_client,trusted_geographic_context)

    street_query=context.get('street') or parsed.street_name
    district_query=context.get('old_district') or parsed.historical_district
    if street_query and not context.get('old_ward'):
        street_search=_run(search_streets(street_query,district=district_query,provider_client=provider_client))
        context['street_candidates']=street_search['candidates']
        context['search_evidence']=street_search['evidence']
        context['street_search_coverage']=street_search['coverage_note']
        street_decision=_street_search_decision(context,street_search)
        if street_decision is not None: return street_decision

    baseline=None
    if era in {'OLD','NEW'}:
        baseline=_resolve_snapshot_context(context)
    elif era=='AMBIGUOUS':
        baseline=_resolve_snapshot_context(context)

    baseline_successors=(baseline or {}).get('successors') or []
    unique_full=(len(baseline_successors)==1 and baseline_successors[0].get('from') and
                 all(row.get('relationship_type')=='FULL_AREA_TRANSFER' for row in baseline_successors[0]['from']))
    if baseline is not None and unique_full:
        return baseline

    # A street or POI is sufficient to request provider evidence. Administrative
    # ambiguity and partial legal relations must not suppress this lookup.
    provider_eligible=bool(context.get('street') and (context.get('house_number') or context.get('province') or context.get('old_district')))
    if provider_eligible:
        fallback=_street_first(raw_text,_parsed_address(context),context.get('old_district'),provider_client)
        ranked=_provider_ranked_units(fallback,_parsed_address(context)) if fallback.get('provider_status')=='RESPONDED' else []
        old_units={row['unit']['official_code']:row['unit'] for row in ranked if row['era']=='OLD'}
        for row in fallback.get('old_candidates') or []: old_units[row['official_code']]=row
        street_inferred=_street_inferred_old_units(context)
        if street_inferred:
            street_label=re.sub(r'^(?:ngõ\s+\w+\s+|phố\s+|đường\s+)','',context.get('street') or '',flags=re.I)
            context['administrative_origin_note']=f"Phố {street_label} trước đây thuộc phường {street_inferred[0]['name']} (suy ra từ tên đường)."
        if not old_units:
            for row in street_inferred: old_units[row['official_code']]=row
        legal_successors=baseline_successors or _successors_for_old_units(list(old_units.values()))
        if era=='AMBIGUOUS' and not street_inferred and not any(item['era']=='NEW' for item in ranked) and baseline is not None:
            old_branch=next((branch for branch in baseline.get('branches',[]) if branch.get('interpretation')=='OLD'),None)
            if old_branch is not None and legal_successors:
                old_branch['historical_administrative_candidates']=list(old_units.values())
                old_branch['successors']=legal_successors
                _decorate_successors(old_branch['successors'],context)
            baseline['status']='NEEDS_CLARIFICATION'
            baseline['lookup_strategy']='STREET_FIRST_LOOKUP' if context.get('house_number') else 'PROVIDER_FALLBACK'
            baseline['provider_results']=fallback
            baseline['historical_administrative_candidates']=list(old_units.values())
            baseline['verification_states']['provider']='PROVIDER_UNAVAILABLE' if fallback.get('provider_status')=='UNAVAILABLE' else 'PROVIDER_CANDIDATE_UNVERIFIED'
            ambiguous_token=context.get('new_ward') or context.get('old_district') or 'tên hành chính này'
            baseline['clarification_question']=f'Vui lòng xác nhận {ambiguous_token} là tên đơn vị hiện nay hay quận/huyện trước đây, hoặc cung cấp mốc địa điểm gần nhất.'
            baseline['next_action']={'type':'ASK_FOR_CLARIFICATION','message':baseline['clarification_question']}
            if legal_successors: baseline['notes'].append('Danh sách phường cũ từ provider có thể chưa đầy đủ.')
            return baseline
        if legal_successors:
            return _fuse_provider_with_crosswalk(context,legal_successors,ranked,fallback,list(old_units.values()))

    should_query_provider=bool(context['house_number'] and context['street'] and (context['old_district'] or context['province']))
    provider_needed=era in {'AMBIGUOUS','UNKNOWN'} or (era=='OLD' and not context['old_ward_candidates'])
    if provider_needed and should_query_provider:
        fallback=_street_first(raw_text,_parsed_address(context),context['old_district'],provider_client)
        old_candidates=fallback['old_candidates']
        old_successors=_successors_for_old_units(old_candidates)
        if era=='AMBIGUOUS':
            ambiguous_token=context['new_ward'] or context['old_district'] or 'tên hành chính này'
            new_branch={'interpretation':'NEW','label':f'{ambiguous_token} được hiểu là đơn vị hiện nay','successors':[_direct_successor(n) for n in context['new_ward_candidates']]}
            old_branch={'interpretation':'OLD','label':f'{ambiguous_token} được hiểu là quận/huyện trước đây; phường cũ do provider đề xuất','historical_administrative_candidates':old_candidates,'successors':old_successors}
            notes=['Tên hành chính khớp cả danh mục cũ và mới nên cần xác nhận cách hiểu.','Danh sách phường cũ từ provider có thể chưa đầy đủ.','candidate-only; không xác minh số nhà hoặc tọa độ.']
            return _result(context,status='NEEDS_CLARIFICATION',lookup_strategy='STREET_FIRST_LOOKUP',branches=[new_branch,old_branch],successors=[],old_candidates=old_candidates,provider=fallback,notes=notes,question_text=f'Vui lòng xác nhận {ambiguous_token} là tên đơn vị hiện nay hay quận/huyện trước đây, hoặc cung cấp mốc địa điểm gần nhất.')
        notes=['Danh sách phường cũ từ provider có thể chưa đầy đủ.','Provider chỉ tạo candidate; không xác minh số nhà hoặc tọa độ.']
        status='CANDIDATES_FOUND' if old_successors and era=='OLD' else 'NEEDS_CLARIFICATION'
        return _result(context,status=status,lookup_strategy='STREET_FIRST_LOOKUP',successors=old_successors,old_candidates=old_candidates,provider=fallback,notes=notes,question_text=None if old_successors else 'Vui lòng cung cấp phường cũ hoặc mốc địa điểm gần nhất.')

    if era=='AMBIGUOUS':
        return baseline or _resolve_snapshot_context(context)

    if baseline is not None:
        if context.get('street'):
            baseline['provider_results']=fallback
            baseline['verification_states']['provider']='PROVIDER_UNAVAILABLE' if fallback.get('provider_status')=='UNAVAILABLE' else fallback.get('provider_status','NOT_QUERIED')
        return baseline

    msg='Chưa nhận ra phường/xã trong địa chỉ.'
    return _result(context,status='UNRESOLVED',lookup_strategy='ADMINISTRATIVE_LOOKUP',notes=[msg,'Không tạo địa chỉ mới khi chưa có đơn vị hành chính có nguồn.'],question_text=msg)

def _street_search_decision(c,search):
    candidates=search['candidates']
    if not candidates:
        c['street_resolution_state']='PROVIDER_UNAVAILABLE' if search['provider_status']=='UNAVAILABLE' else 'STREET_NOT_FOUND'
        if search['provider_status']=='UNAVAILABLE' and not (c.get('old_district') or c.get('new_ward')):
            result=_result(c,status='PROVIDER_UNAVAILABLE',lookup_strategy='STREET_SEARCH',notes=['Nhà cung cấp tìm kiếm đường hiện không khả dụng.'],question_text='Bác có thể đọc lại tên phố hoặc cho cháu một địa điểm gần đó không ạ?')
            result['street_resolution_state']='PROVIDER_UNAVAILABLE'
            result['display']['title']='Chưa thể kiểm tra tên đường lúc này'
            return result
        return None
    top=candidates[0]
    tied=len(candidates)>1 and abs(top['ranking_score']-candidates[1]['ranking_score'])<=5 and folded_street(top['official_street_name'])!=folded_street(candidates[1]['official_street_name'])
    exact=top['name_similarity']==100 and top.get('district_agreement') is not False
    if exact and not tied:
        c['street_resolution_state']='EXACT_STREET_MATCH'
        return None
    status='DISTRICT_CONFLICT' if top.get('district_agreement') is False else ('AMBIGUOUS_STREET' if tied else 'FUZZY_STREET_CANDIDATES')
    c['street_resolution_state']=status; c['confirmation_state']='NEEDS_CUSTOMER_CONFIRMATION'
    if status=='DISTRICT_CONFLICT':
        question_text=f"Cháu tìm thấy phố {top['official_street_name']} ở khu vực {top.get('historical_district') or 'khác với quận đã nhập'}. Có phải bác muốn đến phố này không ạ?"
    elif tied:
        question_text='Cháu tìm thấy vài tên phố gần giống. Bác chọn tên đúng giúp cháu nhé.'
    else:
        area=top.get('matched_geographic_context')
        question_text=f"Cháu tìm thấy phố {top['official_street_name']}{f' ở {area}' if area else ''}. Có phải bác muốn đến phố này không ạ?"
    result=_result(c,status=status,lookup_strategy='STREET_SEARCH',notes=['Đề xuất tên đường chưa được khách hàng xác nhận.','Không tạo địa chỉ hành chính từ fuzzy similarity.'],question_text=question_text)
    result['street_resolution_state']=status; result['confirmation_state']='NEEDS_CUSTOMER_CONFIRMATION'
    result['primary_result']=None; result['alternative_results']=[]
    result['street_candidates']=candidates[:3]
    result['search_evidence']=search['evidence']
    result['clarification_options'] = [
        item['official_street_name']
        + (' — ' + item['matched_geographic_context'] if item.get('matched_geographic_context') else '')
        for item in candidates[:3]
    ]
    result['display']['title']='Cần xác nhận tên đường'
    result['display']['explanation']=question_text
    result['verification_states']['street']='CUSTOMER_CONFIRMATION_REQUIRED'
    return result

def _fuse_provider_with_crosswalk(c,successors,ranked,fallback,old_units):
    legal_codes={item['new_code'] for item in successors}
    current=[item for item in ranked if item['era']=='NEW']
    conflict_top=(len(current)>1 and current[0]['unit']['official_code']!=current[1]['unit']['official_code'] and abs(current[0]['score']-current[1]['score'])<=0.05)
    base=_result(c,status='CANDIDATES_PARTIAL',lookup_strategy='STREET_FIRST_LOOKUP',successors=successors,old_candidates=old_units,provider=fallback,notes=['Provider là bằng chứng vị trí hỗ trợ; Nghị quyết vẫn là nguồn quan hệ hành chính.'])
    if c.get('administrative_origin_note'): base['display']['administrative_origin_note']=c['administrative_origin_note']
    base['primary_result']=None; base['alternative_results']=[]
    base['provider_selection']={'status':'NO_RECOGNIZED_CURRENT_UNIT','coordinates':None,'source':'vietmap'}
    if conflict_top:
        base['status']='NEEDS_CONFIRMATION'
        base['display']['explanation']='Hai kết quả vị trí gần tương đương đang chỉ đến các phường khác nhau.'
        base['clarification_question']='Bác muốn dùng vị trí hiện tại hay giấy tờ có ghi phường mới?'
        base['clarification_options']=['Dùng vị trí hiện tại của tôi','Tôi có giấy tờ ghi phường mới']
        base['provider_selection']['status']='CONFLICTING_TOP_RESULTS'
        return base
    if current:
        selected=current[0]; code=selected['unit']['official_code']
        base['provider_selection']={'status':'SELECTED' if code in legal_codes else 'CONFLICT_WITH_CROSSWALK','current_unit_code':code,'score':selected['score'],'coordinates':{'latitude':selected['latitude'],'longitude':selected['longitude']} if selected['latitude'] is not None and selected['longitude'] is not None else None,'source':'vietmap'}
        if code in legal_codes:
            primary=next(item for item in base['successors'] if item['new_code']==code)
            alternatives=[item for item in base['successors'] if item['new_code']!=code]
            primary['provider_badge']='Gợi ý theo vị trí (VietMap)'
            base['primary_result']=primary; base['alternative_results']=alternatives
            base['status']='PROVIDER_LOCATION_SUGGESTED'
            base['display']['title']='Địa chỉ hiện nay (từ 1/7/2025)'
            base['display']['explanation']='VietMap gợi ý vị trí này trong một phường được Nghị quyết cho phép.'
            return base
        provider_unit=_direct_successor(selected['unit'])
        _decorate_successors([provider_unit],c)
        base['provider_conflicts']=[provider_unit]
        base['status']='NEEDS_CONFIRMATION'
        base['display']['title']='Thông tin địa chỉ đang chưa thống nhất'
        base['display']['explanation']='Dữ liệu vị trí và quan hệ hành chính đang chỉ đến các phường khác nhau.'
        base['clarification_question']='Bác muốn dùng vị trí hiện tại hay giấy tờ có ghi phường mới?'
        base['clarification_options']=['Dùng vị trí hiện tại của tôi','Tôi có giấy tờ ghi phường mới']
        return base
    prior=base['display'].get('explanation','')
    base['display']['explanation']=' '.join(x for x in [prior,'Chưa có dữ liệu vị trí để thu hẹp.'] if x)
    return base

def _admin_key(value):
    return re.sub(r'^(phuong|xa|thi tran)\s+','',matching_key(value or ''))

def _provider_administrative_names(fallback):
    current=[]; historical=[]; has_coordinates=False
    def inspect(item,target):
        nonlocal has_coordinates
        if not isinstance(item,dict): return
        if item.get('lat') is not None and (item.get('lng') is not None or item.get('lon') is not None): has_coordinates=True
        ward=item.get('ward')
        if ward: target.append(ward)
        for boundary in item.get('boundaries') or []:
            if isinstance(boundary,dict) and boundary.get('type')==2:
                target.append(boundary.get('name') or boundary.get('full_name'))
        if isinstance(item.get('data_old'),dict): inspect(item['data_old'],historical)
        if isinstance(item.get('data_new'),dict): inspect(item['data_new'],current)
    for item in fallback.get('provider_results') or []: inspect(item,current)
    for group in fallback.get('place_results') or []:
        for item in group if isinstance(group,list) else [group]: inspect(item,current)
    return list(dict.fromkeys(x for x in current if x)),list(dict.fromkeys(x for x in historical if x)),has_coordinates

def _resolve_poi(raw_text,parsed,c,provider_client,trusted_geographic_context=None):
    fallback=_street_first(raw_text,parsed.dict(),c.get('old_district'),provider_client,query_override=raw_text)
    current_names,old_names,has_coordinates=_provider_administrative_names(fallback)
    new_by_key={_admin_key(r['name_vi']):r for r in NEW}
    old_by_key={}
    for row in OLD: old_by_key.setdefault(_admin_key(row['name']),[]).append(row)
    current_units={r['official_code']:r for name in current_names for r in [new_by_key.get(_admin_key(name))] if r}
    old_units={r['official_code']:r for name in old_names for r in old_by_key.get(_admin_key(name),[])}
    old_successors=_successors_for_old_units(list(old_units.values()))
    old_codes={s['new_code'] for s in old_successors}
    current_codes=set(current_units)
    conflict=bool(current_codes and old_codes and current_codes.isdisjoint(old_codes))
    successors=[]; confidence='NEEDS_CONFIRMATION'; evidence='PROVIDER_INSUFFICIENT'
    if len(current_units)==1 and not conflict:
        successors=[_direct_successor(next(iter(current_units.values())))]
        if old_codes-current_codes:
            confidence='SUGGESTED_BY_LOCATION' if has_coordinates else 'NEEDS_CONFIRMATION'
            evidence='PROVIDER_LOCATION_DISAMBIGUATED_PARTIAL_OLD_RELATION' if has_coordinates else 'PARTIAL_OLD_RELATION_WITHOUT_COORDINATE_EVIDENCE'
        else:
            confidence='VERIFIED_ADMIN'; evidence='PROVIDER_CURRENT_NAME_MATCHED_OFFICIAL_2025_SNAPSHOT'
    elif old_successors and not conflict:
        successors=old_successors
        pairs=[f for s in successors for f in s['from']]
        if len(successors)==1 and pairs and all(f['relationship_type']=='FULL_AREA_TRANSFER' for f in pairs): confidence='VERIFIED_ADMIN'
        evidence='PROVIDER_OLD_NAME_MATCHED_CROSSWALK'
    project,_=find_project(raw_text)
    trusted_code=(trusted_geographic_context or {}).get('current_unit_code')
    by_code={r['official_code']:r for r in NEW}
    if not successors and has_coordinates and trusted_code in by_code:
        successors=[_direct_successor(by_code[trusted_code])]
        evidence='TRUSTED_GEOGRAPHIC_CONTEXT_WITH_PROVIDER_COORDINATE'
        confidence='SUGGESTED_BY_LOCATION'
    if not successors and project:
        successors=[_direct_successor(by_code[code]) for code in project.get('fallback_current_unit_codes',[]) if code in by_code]
        evidence='GAZETTEER_FALLBACK_REQUIRES_CONFIRMATION'
        confidence='NEEDS_CONFIRMATION'
    question_text=None
    if confidence=='NEEDS_CONFIRMATION': question_text='Bác muốn dùng vị trí hiện tại, đọc tên xã/phường trên giấy tờ, hay chọn một nơi gần nhà?'
    notes=['Kết quả dành cho POI/dự án; provider luôn được truy vấn.','Không xác minh căn hộ, số nhà hoặc vị trí đón khách.']
    if conflict: notes.append('Thông tin hành chính cũ và mới từ provider đang mâu thuẫn.')
    if fallback.get('provider_status')!='RESPONDED': notes.append('Nhà cung cấp bản đồ không trả được kết quả; đang dùng gợi ý gazetteer nếu có.')
    base=_result(c,status='RESOLVED_CURRENT_ADDRESS' if confidence!='NEEDS_CONFIRMATION' else 'NEEDS_CLARIFICATION',lookup_strategy='POI_PROVIDER_LOOKUP',successors=successors,old_candidates=list(old_units.values()),provider=fallback,notes=notes,question_text=question_text)
    base['input_type']='POI_OR_PROJECT'; base['building_code']=parsed.building_code
    base['resolved_locations']=[{'current_unit_code':s['new_code'],'current_unit_name':s['new_name'],'project_name':parsed.project_name,'building_code':parsed.building_code,'confidence':confidence,'evidence_status':evidence,'previous_names':sorted({f['old_name'] for f in s.get('from',[])} or {row['name'] for row in old_units.values()})} for s in successors]
    base['clarification_options']=['Dùng vị trí hiện tại của tôi','Tôi có giấy tờ (đọc tên xã/phường trên đó)','Chọn nơi gần nhà tôi'] if question_text else []
    base['verification_states']['coordinate_signal']='PRESENT_UNVERIFIED' if has_coordinates else 'NOT_AVAILABLE'
    return base

def _parsed_address(c):
    return {'original_input':c['original_input'],'normalized_input':c['normalized_input'],'input_type':c.get('input_type','STREET_ADDRESS'),'building_code':c.get('building_code'),'project_name':c.get('project_name'),'address_detail':c.get('address_detail'),'house_number':c['house_number'],'alley_number':c['alley'],'sub_alley_number':c['lane'],'street_name':None if c.get('input_type')=='POI_OR_PROJECT' else c['street'],'historical_ward':c['old_ward'],'historical_district':c['old_district'],'municipality':c['province'],'landmark':c.get('project_name')}

def _direct_successor(new_unit):
    return {'new_code':new_unit['official_code'],'new_name':new_unit['name_vi'],'snapshot':'2025-07-01','from':[],'verification_status':new_unit['verification_status'],'source_reference':new_unit['source_reference']}

def _successors_for_old_units(old_units):
    cross=rows(ROOT/'data/processed/hanoi_crosswalk.csv')
    legal=rows(ROOT/'data/processed/hanoi_legal_crosswalk_verified.csv')
    codes={x['official_code'] for x in old_units}
    return _successors([r for r in cross if r['old_unit_code'] in codes],legal)

def _current_units(successors):
    unique={s['new_code']:s for s in successors}
    return [{'current_unit_code':s['new_code'],'current_unit_name':s['new_name'],'snapshot':s['snapshot'],'legal_evidence_status':'PAIR_LEVEL_EVIDENCE_IN_FROM','location_verification_status':'LOCATION_RESOLUTION_UNVERIFIED'} for _,s in sorted(unique.items())]

def _decorate_successors(successors,c):
    new_units={row['official_code']:row for row in rows(ROOT/'data/processed/hanoi_new_units.csv')}
    detail=(c.get('address_detail') or '').strip(' ,')
    for successor in successors:
        unit=new_units.get(successor['new_code'],{})
        prefix=(unit.get('name_prefix') or 'phường').strip().capitalize()
        successor['name_prefix']=prefix
        successor['display_address']=', '.join(part for part in [detail,f"{prefix} {successor['new_name']}",'Hà Nội'] if part)
    return successors

def _merge_successors(successors):
    merged={}
    for successor in successors:
        code=successor['new_code']
        target=merged.setdefault(code,{key:value for key,value in successor.items() if key!='from'}|{'from':[]})
        existing={(row.get('old_code'),row.get('relationship_type'),tuple(row.get('clauses') or [])) for row in target['from']}
        for relation in successor.get('from') or []:
            key=(relation.get('old_code'),relation.get('relationship_type'),tuple(relation.get('clauses') or []))
            if key not in existing: target['from'].append(relation); existing.add(key)
    for successor in merged.values(): successor['from'].sort(key=lambda row:(row.get('old_code',''),row.get('relationship_type','')))
    return [merged[code] for code in sorted(merged)]

def _result(c,status,lookup_strategy,successors=None,branches=None,old_candidates=None,provider=None,notes=None,question_text=None):
    successors=_merge_successors(successors or [])
    _decorate_successors(successors,c)
    branches=branches or []
    for branch in branches:
        branch['successors']=_merge_successors(branch.get('successors',[]))
        _decorate_successors(branch['successors'],c)
    visible_successors=successors or [s for b in branches for s in b.get('successors',[])]
    display_successors=_merge_successors(visible_successors)
    old_names=sorted({relation['old_name'] for successor in display_successors for relation in successor.get('from') or []})
    if len(display_successors)>1:
        display_title=f'Có {len(display_successors)} địa chỉ mới có thể áp dụng'
        display_explanation=f"Phường {', '.join(old_names)} trước đây được chia vào {len(display_successors)} phường mới, nên có {len(display_successors)} địa chỉ có thể áp dụng. Bác chọn theo giấy tờ hoặc theo vị trí nhà." if old_names else ''
    elif display_successors:
        display_title=f"Địa chỉ hiện nay (từ 1/7/2025): {display_successors[0].get('display_address','')}"
        display_explanation=''
    else:
        display_title='Chưa đủ thông tin để xác định địa chỉ hiện nay'; display_explanation=''
    provider_state='NOT_QUERIED'
    if provider:
        provider_state='PROVIDER_CANDIDATE_UNVERIFIED' if provider.get('provider_status')=='RESPONDED' else ('PROVIDER_UNAVAILABLE' if provider.get('provider_status')=='UNAVAILABLE' else provider.get('provider_status','NOT_QUERIED'))
    return {'status':status,'lookup_strategy':lookup_strategy,'era_detected':c['era_detected'],'input_type':c.get('input_type','STREET_ADDRESS'),'building_code':c.get('building_code'),'parsed':{'house_number':c['house_number'],'alley':c['alley'],'lane':c['lane'],'street':None if c.get('input_type')=='POI_OR_PROJECT' else c['street'],'address_detail':c.get('address_detail'),'old_ward':c['old_ward'],'old_district':c['old_district'],'new_ward':c['new_ward'],'province':c['province'],'building_code':c.get('building_code'),'project_name':c.get('project_name')},'parsed_address':_parsed_address(c),'successors':successors,'branches':branches,'display':{'result_count':len(display_successors),'title':display_title,'explanation':display_explanation,'house_note':'Hệ thống chưa xác minh được đến số nhà.'},'street_candidates':c.get('street_candidates',[]),'search_evidence':c.get('search_evidence',[]),'resolved_locations':[],'clarification_options':[],'house_level_verified':False,'notes':notes or ['candidate-only; không xác minh số nhà hoặc tọa độ.'],'historical_administrative_unit':old_candidates[0] if old_candidates and len(old_candidates)==1 else None,'historical_administrative_candidates':old_candidates or [],'current_administrative_candidates':_current_units(display_successors),'source_evidence':[{'source_id':'vn-nso-historical-conversion-2025-07-01','source_version':'hanoi_crosswalk.csv'}] if visible_successors else [],'provider_results':provider or {'provider_status':'NOT_QUERIED'},'verification_states':{'legal_overall':'PAIR_LEVEL_EVIDENCE' if visible_successors else 'NO_SUPPORTED_RESULT','location':'LOCATION_RESOLUTION_UNVERIFIED','provider':provider_state,'house_level':'UNVERIFIED'},'next_action':{'type':'ASK_FOR_CLARIFICATION','message':question_text} if question_text else None,'clarification_question':question_text,'coordinates':None}

def _resolve_snapshot_context(c):
    """Resolve old/new administrative tokens while preserving pair semantics."""
    cross=rows(ROOT/'data/processed/hanoi_crosswalk.csv'); legal=rows(ROOT/'data/processed/hanoi_legal_crosswalk_verified.csv')
    old_candidates=c['old_ward_candidates']; new_candidates=c['new_ward_candidates']
    if c['era_detected']=='NEW' and len(new_candidates)==1:
        return _result(c,status='RESOLVED_INPUT_ALREADY_POST_MERGER',lookup_strategy='ADMINISTRATIVE_LOOKUP',successors=[_direct_successor(new_candidates[0])],notes=['Đơn vị được xác minh trực tiếp trong snapshot 2025-07-01.','candidate-only; không xác minh số nhà hoặc tọa độ.'])
    if c['era_detected']=='AMBIGUOUS' and new_candidates and not old_candidates:
        branches=[{'interpretation':'NEW','label':'Tên được hiểu theo danh mục mới','successors':[_direct_successor(n) for n in new_candidates]},{'interpretation':'OLD','label':'Tên được hiểu theo danh mục cũ nhưng chưa xác định phường cũ','successors':[],'requires_historical_ward':True}]
        msg='Vui lòng xác nhận phường/xã theo thời kỳ hoặc cung cấp mốc địa điểm gần nhất.'
        return _result(c,status='NEEDS_CLARIFICATION',lookup_strategy='ADMINISTRATIVE_LOOKUP',branches=branches,notes=['Tên khớp cả danh mục cũ và mới.','candidate-only; không xác minh số nhà hoặc tọa độ.'],question_text=msg)
    if c['era_detected']=='AMBIGUOUS' and new_candidates and old_candidates:
        relations=[r for r in cross if r['old_unit_code'] in {o['official_code'] for o in old_candidates}]
        branches=[{'interpretation':'NEW','label':'Tên được hiểu theo danh mục mới','successors':[_direct_successor(n) for n in new_candidates]},{'interpretation':'OLD','label':'Tên được hiểu theo danh mục cũ','historical_administrative_candidates':old_candidates,'successors':_successors(relations,legal)}]
        msg='Vui lòng xác nhận phường/xã theo thời kỳ hoặc cung cấp mốc địa điểm gần nhất.'
        return _result(c,status='NEEDS_CLARIFICATION',lookup_strategy='ADMINISTRATIVE_LOOKUP',branches=branches,old_candidates=old_candidates,notes=['Tên khớp cả danh mục cũ và mới.','candidate-only; không xác minh số nhà hoặc tọa độ.'],question_text=msg)
    if old_candidates:
        matches=[]
        for o in old_candidates:
            rs=[r for r in cross if r['old_unit_code']==o['official_code']]
            if c['old_district'] and not c.get('ward_district_mismatch'):
                district_key=matching_key(c['old_district'])
                rs=[r for r in rs if district_key in matching_key(o['parent_district_name'])]
            matches.extend((o,r) for r in rs)
        successors=_successors([r for _,r in matches],legal)
        status='RESOLVED_FULL_TRANSFER' if len(successors)==1 and len(matches)==1 and successors[0]['from'][0]['relationship_type']=='FULL_AREA_TRANSFER' else ('CANDIDATES_PARTIAL' if successors else 'NEEDS_CLARIFICATION')
        notes=['Quan hệ hành chính được trình bày theo từng cặp cũ → mới.','candidate-only; không xác minh số nhà hoặc tọa độ.']
        result=_result(c,status=status,lookup_strategy='ADMINISTRATIVE_LOOKUP',successors=successors,old_candidates=old_candidates,notes=notes)
        if c.get('ward_district_mismatch'):
            actual=', '.join(c.get('actual_old_districts') or [])
            result['status']='WARD_DISTRICT_MISMATCH'
            result['display']['warning']=f"Phường {c['old_ward']} thuộc quận {actual} (cũ), không thuộc {c['old_district']}."
            result['clarification_options']=[
                f"Dùng phường {c['old_ward']} (quận {actual})",
                'Tôi nhập nhầm phường, chọn lại',
            ]
            result['next_action']={'type':'CONFIRM_WARD_DISTRICT_MISMATCH','message':result['display']['warning']}
            result['notes'].append('Phường và quận người dùng nhập không cùng một đơn vị trong snapshot 2025-06-30.')
        return result
    return None

def _successors(relations,legal):
    from .candidate_retriever import ROOT, rows
    repaired=[]
    packet_path=ROOT/'data/evaluation/legal_evidence_packets.csv'
    if packet_path.exists(): repaired=rows(packet_path)
    new_units={r['official_code']:r for r in rows(ROOT/'data/processed/hanoi_new_units.csv')}
    out={}
    for r in relations:
        k=r['new_unit_code']; n=out.setdefault(k,{'new_code':k,'new_name':r['new_unit_name'],'snapshot':'2025-07-01','from':[]})
        clauses=sorted({x['clause_number'] for x in legal if x['old_unit_code']==r['old_unit_code'] and x['new_unit_code']==r['new_unit_code'] and x['clause_number']})
        clauses += sorted({x.get('clause_identifier','').split()[-1] for x in repaired if x.get('historical_unit_code')==r['old_unit_code'] and x.get('current_unit_code')==r['new_unit_code'] and x.get('clause_identifier','').startswith('Điều 1')})
        # Resolution 1656 creates each current ward in its destination clause.
        # Some reconciled pair rows lack a duplicated clause pointer, so use
        # the official current-unit source reference as the deterministic
        # fallback instead of printing a false "missing clause" label.
        if not clauses:
            source_reference=new_units.get(k,{}).get('source_reference','')
            match=re.search(r'khoản\s+(\d+)',source_reference,re.I)
            if match: clauses.append(match.group(1))
        clauses=sorted(set(clauses),key=lambda x:int(x) if str(x).isdigit() else str(x))
        labels=[f'Điều 1, khoản {x}' for x in clauses]
        relation_label=_relationship_label_vi(r,clauses)
        n['from'].append({'old_code':r['old_unit_code'],'old_name':r['old_unit_name'],'relationship_type':r['relationship_type'],'relationship_label_vi':relation_label,'clauses':labels,'legal_citations':[f'{label}, Nghị quyết 1656/NQ-UBTVQH15' for label in labels]})
    for successor in out.values():
        successor['from'].sort(key=lambda x:(x['old_code'],x['relationship_type']))
    return [out[k] for k in sorted(out)]

@lru_cache(maxsize=1)
def _resolution_clause_texts():
    path=ROOT/'data/raw/official/1656-nq.html.txt'
    texts={}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            match=re.match(r'^\s*(\d+)\.\s+(.*)$',line)
            if match: texts.setdefault(match.group(1),match.group(2))
    return texts

def _relationship_label_vi(relation,clauses):
    if relation['relationship_type']=='FULL_AREA_TRANSFER': return 'toàn bộ'
    for clause in clauses:
        text=_resolution_clause_texts().get(str(clause),'')
        remainder=text.casefold().split('phần còn lại',1)[1] if 'phần còn lại' in text.casefold() else ''
        if remainder and matching_key(relation['old_unit_name']) in matching_key(remainder): return 'phần còn lại'
    return 'một phần'

def _flat_candidates(branches):
    out=[]
    successors=[]
    for b in branches:
        successors.extend(b.get('successors',[]))
    for s in successors:
        for f in s.get('from',[]) or [{'relationship_type':'INPUT_ALREADY_POST_MERGER','clauses':[]}]:
            out.append({'current_unit_code':s['new_code'],'current_unit_name':s['new_name'],'relationship_type':f.get('relationship_type','INPUT_ALREADY_POST_MERGER'),'source_provenance':{'source_id':'vn-res-1656-2025-ubtvqh15','legal_document_id':'vn-res-1656-2025-ubtvqh15','clause':','.join(f.get('clauses',[]))},'legal_evidence_status':'LEGAL_RELATION_VERIFIED' if f.get('clauses') else 'CURRENT_UNIT_CODE_VERIFIED','location_verification_status':'LOCATION_RESOLUTION_UNVERIFIED'})
    return out

def resolve(raw_text:str,reference_date="2025-06-30",trusted_geographic_context=None,provider_client=None):
    result=_resolve_core(raw_text,reference_date,trusted_geographic_context,provider_client)
    return augment_with_rag(result,raw_text)
