from __future__ import annotations
import csv, re
from pathlib import Path
from .normalization import matching_key, normalize_address
from .parser import detect_unprefixed_old_pair, parse_address

from .resources_data import DATA_ROOT as ROOT
def _rows(name):
    with (ROOT/'data/processed'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
OLD=_rows('hanoi_old_units.csv'); NEW=_rows('hanoi_new_units.csv')
OLD_BY_KEY={matching_key(r['name']):[] for r in OLD}
for r in OLD: OLD_BY_KEY.setdefault(matching_key(r['name']),[]).append(r)
NEW_BY_KEY={matching_key(r['name_vi']):[] for r in NEW}
for r in NEW: NEW_BY_KEY.setdefault(matching_key(r['name_vi']),[]).append(r)
DISTRICTS={matching_key(r['parent_district_name']):r for r in OLD}
DISTRICT_SHORT={matching_key(re.sub(r'^(quận|huyện|thị xã)\s+','',r['parent_district_name'],flags=re.I)):r for r in OLD}
DUPLICATE_NAMES=set(OLD_BY_KEY)&set(NEW_BY_KEY)

def _find_trailing(text, names):
    key=matching_key(text); found=[]
    for name, rows in names.items():
        if re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',key): found.extend(rows)
    return found

def parse_context(raw):
    n=normalize_address(raw); lower=n.casefold()
    parsed=parse_address(raw)
    if parsed.historical_ward:
        ward_key=matching_key(parsed.historical_ward)
        old_all=OLD_BY_KEY.get(ward_key,[])
        new_wards=NEW_BY_KEY.get(ward_key,[])
        district=parsed.historical_district
        district_key=matching_key(district) if district else ''
        old_in_district=[row for row in old_all if not district or district_key in matching_key(row['parent_district_name'])]
        mismatch=bool(district and old_all and not old_in_district)
        old_wards=old_all if mismatch else old_in_district
        district_rows=[]
        if district:
            row=DISTRICT_SHORT.get(district_key) or DISTRICTS.get(district_key)
            if row: district_rows=[row]
        if old_wards: era='PRE_MERGER'
        elif new_wards and not district: era='POST_MERGER'
        elif new_wards: era='AMBIGUOUS_ERA'
        else: era='UNKNOWN'
        return {
            'original_input':raw,'normalized_input':n,'house_number':parsed.house_number,
            'alley':parsed.alley_number,'lane':parsed.sub_alley_number,'street':parsed.street_name,
            'old_ward':parsed.historical_ward if old_wards else None,'old_district':district,
            'new_ward':parsed.historical_ward if new_wards else None,'province':parsed.municipality,
            'era_detected':era,'old_ward_candidates':old_wards,'new_ward_candidates':new_wards,
            'district_rows':district_rows,'explicit_district':bool(district),'explicit_ward':True,
            'ward_district_mismatch':mismatch,
            'actual_old_districts':sorted({re.sub(r'^(Quận|Huyện|Thị xã)\s+','',r['parent_district_name'],flags=re.I) for r in old_all}),
        }
    unprefixed_pair=detect_unprefixed_old_pair(n)
    house=None; alley=None; lane=None
    m=re.search(r'(?:^|\s)(?:số\s*)?(\d+[a-zA-Z]?)(?:\s*/\s*(\d+[a-zA-Z]?))?(?:\s*/\s*(\d+[a-zA-Z]?))?',n,re.I)
    if m: house,alley,lane=m.group(1),m.group(2),m.group(3)
    am=re.search(r'\bngõ\s+(\d+[a-zA-Z]?)',n,re.I); lm=re.search(r'\bngách\s+(\d+[a-zA-Z]?)',n,re.I)
    if am: alley=am.group(1)
    if lm: lane=lm.group(1)
    province='Hà Nội' if re.search(r'\bhà\s*nội\b',lower) else None
    district=None; district_rows=[]
    # Explicit district markers have priority and prevent the name entering street.
    dm=re.search(r'\b(?:quận|huyện|thị xã)\s+([^,]+?)(?=\s+cũ\b|,|\s+hà\s*nội\b|$)',n,re.I)
    if dm:
        district=dm.group(1).strip(); district_rows=_find_trailing(district,DISTRICTS)|set() if False else []
    if dm:
        dk=matching_key(district); district_rows=DISTRICTS.get(dk,[]) or DISTRICT_SHORT.get(dk,[])
    elif not re.match(r'^\s*(?:phường|xã)\b', n, flags=re.I):
        # Unmarked trailing old district: longest known name before Hanoi.
        tail=re.sub(r'\s*,?\s*hà\s*nội\s*$','',n,flags=re.I).strip(' ,')
        tail=re.sub(r'^\s*(?:phường|xã)\s+','',tail,flags=re.I)
        for key,row in sorted(DISTRICT_SHORT.items(),key=lambda x:-len(x[0])):
            if matching_key(tail).endswith(key): district=row['parent_district_name'].replace('Quận ','').replace('Huyện ','').replace('Thị Xã ',''); district_rows=[row]; break
    ward=None; old_wards=[]; new_wards=[]; ambiguous_district_name=False
    if district and matching_key(district) in NEW_BY_KEY:
        ward=district; new_wards=NEW_BY_KEY[matching_key(district)]; ambiguous_district_name=True
    wm=re.search(r'\b(?:phường|xã)\s+([^,]+?)(?=\s+quận|\s+huyện|\s+thị xã|,|$)',n,re.I)
    if wm:
        ward=wm.group(1).strip(); wk=matching_key(ward); old_wards=OLD_BY_KEY.get(wk,[]); new_wards=NEW_BY_KEY.get(wk,[])
    # A bare trailing name can be a new or old ward (never put it in street).
    if not ward:
        tail=re.sub(r'\s*,?\s*hà\s*nội\s*$','',n,flags=re.I).strip(' ,')
        bare_key=matching_key(tail)
        if bare_key in OLD_BY_KEY or bare_key in NEW_BY_KEY:
            ward=tail; old_wards=OLD_BY_KEY.get(bare_key,[]); new_wards=NEW_BY_KEY.get(bare_key,[])
        if district and not wm:
            tail=re.sub(r'\s*(?:quận|huyện|thị xã)\s+[^,]+$','',tail,flags=re.I).strip(' ,')
        for key in sorted(set(OLD_BY_KEY)|set(NEW_BY_KEY),key=len,reverse=True):
            if ward: break
            if tail.casefold().endswith(key):
                ward=key; old_wards=OLD_BY_KEY.get(key,[]); new_wards=NEW_BY_KEY.get(key,[]); break
    # Remove administrative suffixes from the street segment.
    street=n
    if province: street=re.sub(r'\s*,?\s*hà\s*nội\s*$','',street,flags=re.I)
    if dm: street=street[:dm.start()].strip(' ,')
    if wm: street=street[:wm.start()].strip(' ,')
    if not dm and district_rows:
        for row in district_rows:
            alias=row['parent_district_name'].replace('Quận ','').replace('Huyện ','').replace('Thị Xã ','')
            street=re.sub(r'\s*,?\s*'+re.escape(alias)+r'\s*$','',street,flags=re.I)
    street=re.sub(r'^\s*(?:số\s*)?\d+[a-zA-Z]?(?:\s*/\s*\d+[a-zA-Z]?){0,2}\s*','',street,flags=re.I)
    street=re.sub(r'^\s*(?:ngõ\s+\d+[a-zA-Z]?\s*)?(?:ngách\s+\d+[a-zA-Z]?\s*)?(?:phố|đường)\s+','',street,flags=re.I).strip(' ,') or None
    # A street and ward can legitimately share a name; do not discard the
    # street merely because their normalized labels are equal.
    if district and not dm and street and matching_key(street)==matching_key(district): street=None
    if district and (district_rows or district):
        has_old=bool(old_wards); has_new=bool(new_wards)
        if has_old: era='PRE_MERGER'
        elif has_old: era='PRE_MERGER'
        elif has_new: era='AMBIGUOUS_ERA' if ambiguous_district_name else 'POST_MERGER'
        else: era='PRE_MERGER'
    elif new_wards and not old_wards: era='POST_MERGER'
    elif old_wards and not new_wards: era='PRE_MERGER'
    elif old_wards and new_wards: era='AMBIGUOUS_ERA'
    else: era='UNKNOWN'
    if district:
        dk=matching_key(district)
        old_wards=[r for r in old_wards if dk in matching_key(r['parent_district_name']) or dk in matching_key(r['parent_district_name'].replace('Quận ','').replace('Huyện ','').replace('Thị Xã ',''))]
    if unprefixed_pair:
        district=unprefixed_pair['district_name']; district_rows=unprefixed_pair['old_units']
        ward=unprefixed_pair['ward_name']; old_wards=unprefixed_pair['old_units']; new_wards=[]
        street=unprefixed_pair['street_text']
        street=re.sub(r'^\s*(?:số\s*)?\d+[a-zA-Z]?(?:\s*/\s*\d+[a-zA-Z]?){0,2}\s*','',street,flags=re.I)
        street=re.sub(r'^\s*(?:ngõ\s+\d+[a-zA-Z]?\s*)?(?:ngách\s+\d+[a-zA-Z]?\s*)?(?:phố|đường)\s+','',street,flags=re.I).strip(' ,') or None
        era='PRE_MERGER'
    return {'original_input':raw,'normalized_input':n,'house_number':house,'alley':alley,'lane':lane,'street':street,'old_ward':ward if old_wards else None,'old_district':district,'new_ward':ward if new_wards else None,'province':province,'era_detected':era,'old_ward_candidates':old_wards,'new_ward_candidates':new_wards,'district_rows':district_rows,'explicit_district':bool(dm),'explicit_ward':bool(wm),'ward_district_mismatch':False,'actual_old_districts':[]}

def classify_era(parsed, context):
    """Classify the administrative namespace without selecting a successor."""
    old_matches=context['old_ward_candidates']
    new_matches=context['new_ward_candidates']
    if parsed.historical_ward and parsed.historical_district and context['old_ward_candidates']:
        return 'OLD'
    if parsed.historical_district and new_matches and not old_matches:
        return 'AMBIGUOUS'
    if context.get('explicit_district') or parsed.historical_district:
        return 'OLD'
    if old_matches and new_matches:
        return 'AMBIGUOUS'
    if new_matches and not old_matches and not context.get('old_district'):
        return 'NEW'
    if old_matches and not new_matches:
        return 'OLD'
    # An unprefixed token such as "Đống Đa" can simultaneously be an old
    # district and a new ward. Both data-derived interpretations must run.
    if context.get('old_district') and new_matches:
        return 'AMBIGUOUS'
    if context.get('old_district'):
        return 'OLD'
    return 'UNKNOWN'
