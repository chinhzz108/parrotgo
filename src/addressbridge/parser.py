from __future__ import annotations
import re
import csv
from functools import lru_cache
from pathlib import Path
from dataclasses import dataclass,asdict
from .normalization import normalize_address,matching_key
from .gazetteer import find_project

COUNTRY_SUFFIX_RE=re.compile(r'\s*,?\s*(?:việt\s*nam|viet\s*nam|vietnam|vn)\s*$',re.I)
WARD_PREFIX=r'(?:p(?:hường|huong)?\.?|x(?:ã|a)?\.?|tt\.?|phường|phuong|xã|xa|thị\s*trấn|thi\s*tran)'
DISTRICT_PREFIX=r'(?:q(?:uận|uan)?\.?|h(?:uyện|uyen)?\.?|tx\.?|quận|quan|huyện|huyen|thị\s*xã|thi\s*xa)'
CITY_PREFIX=r'(?:tp\.?|thành\s*phố|thanh\s*pho)'

def _admin_value(text,prefix):
    match=re.search(
        rf'(?<!\w){prefix}\s+([^,]+?)(?=\s+(?:{WARD_PREFIX}|{DISTRICT_PREFIX}|{CITY_PREFIX})\s+|,|$)',
        text,re.I,
    )
    return match.group(1).strip() if match else None

def _strip_admin_prefix(value):
    return re.sub(rf'^\s*(?:{WARD_PREFIX}|{DISTRICT_PREFIX}|{CITY_PREFIX})\s+','',value,flags=re.I).strip()

def parse_components(value):
    """Classify user-entered address components without relying on comma order."""
    text=COUNTRY_SUFFIX_RE.sub('',normalize_address(value)).strip(' ,')
    ward=_admin_value(text,WARD_PREFIX)
    district=_admin_value(text,DISTRICT_PREFIX)
    pair=detect_unprefixed_old_pair(text)
    if pair:
        ward=ward or pair['ward_name']; district=district or pair['district_name']

    segments=[part.strip() for part in text.split(',') if part.strip()]
    district_names={matching_key(re.sub(r'^(quận|huyện|thị xã)\s+','',row['parent_district_name'],flags=re.I)):row['parent_district_name'] for row in _historical_units()}
    if not district:
        for segment in reversed(segments):
            if re.match(rf'^(?:{WARD_PREFIX})\s+',segment,re.I): continue
            key=matching_key(_strip_admin_prefix(segment))
            if key in district_names:
                district=re.sub(r'^(Quận|Huyện|Thị xã)\s+','',district_names[key],flags=re.I)
                break
    admin_indexes=set()
    for index,segment in enumerate(segments):
        key=matching_key(segment)
        if re.match(rf'^(?:{WARD_PREFIX}|{DISTRICT_PREFIX}|{CITY_PREFIX})\s+',segment,re.I): admin_indexes.add(index); continue
        if key in {'ha noi','thanh pho ha noi'}: admin_indexes.add(index); continue
        if matching_key(_strip_admin_prefix(segment)) in district_names: admin_indexes.add(index); continue
        if pair and (_strip_admin_prefix(segment)==ward or matching_key(_strip_admin_prefix(segment)) in {
            matching_key(ward or ''),matching_key(district or '')
        }): admin_indexes.add(index)
    if len(segments)>1:
        detail_segments=[part for i,part in enumerate(segments) if i not in admin_indexes]
        address_prefix=', '.join(detail_segments).strip(' ,') or None
    else:
        first_admin=re.search(rf'(?<!\w)(?:{WARD_PREFIX}|{DISTRICT_PREFIX}|{CITY_PREFIX})\s+',text,re.I)
        address_prefix=text[:first_admin.start()].strip(' ,') if first_admin else text
        address_prefix=address_prefix or None
    return {'cleaned_input':text,'ward':ward,'district':district,'address_prefix':address_prefix,'unprefixed_pair':pair}

@lru_cache(maxsize=1)
def _historical_units():
    from .resources_data import DATA_ROOT
    path=DATA_ROOT/'data/processed/hanoi_old_units.csv'
    with path.open(encoding='utf-8-sig',newline='') as handle: return tuple(csv.DictReader(handle))

def detect_unprefixed_old_pair(value):
    """Find an old ward + its old district from comma-delimited/suffix input."""
    normalized=normalize_address(value)
    segments=[part.strip() for part in normalized.split(',') if part.strip()]
    while segments and matching_key(segments[-1]) in {'ha noi','thanh pho ha noi','viet nam','vn'}: segments.pop()
    if len(segments)<2: return None
    district_token=segments[-1]
    district_key=matching_key(district_token)
    units=[row for row in _historical_units() if matching_key(re.sub(r'^(quận|huyện|thị xã)\s+','',row['parent_district_name'],flags=re.I))==district_key]
    if not units: return None
    canonical_district=re.sub(
        r'^(quận|huyện|thị xã)\s+', '', units[0]['parent_district_name'], flags=re.I
    )
    before=segments[-2]
    before_key=matching_key(before)
    exact=[row for row in units if matching_key(row['name'])==before_key]
    if exact:
        street_text=', '.join(segments[:-2]) or before
        return {'ward_name':exact[0]['name'],'district_name':canonical_district,'old_units':exact,'street_text':street_text,'ward_is_separate_segment':bool(segments[:-2])}
    suffix=[]
    for row in units:
        ward_key=matching_key(row['name'])
        if before_key==ward_key or before_key.endswith(' '+ward_key): suffix.append(row)
    if suffix:
        suffix.sort(key=lambda row:len(matching_key(row['name'])),reverse=True)
        selected=[row for row in suffix if matching_key(row['name'])==matching_key(suffix[0]['name'])]
        return {'ward_name':selected[0]['name'],'district_name':canonical_district,'old_units':selected,'street_text':before,'ward_is_separate_segment':False}
    return None

@dataclass
class ParsedAddress:
    original_input:str; normalized_input:str; input_type:str="STREET_ADDRESS"; building_code:str|None=None; project_name:str|None=None; address_detail:str|None=None; house_number:str|None=None; alley_number:str|None=None; sub_alley_number:str|None=None; street_name:str|None=None; historical_ward:str|None=None; historical_district:str|None=None; municipality:str|None=None; landmark:str|None=None
    def dict(self): return asdict(self)

def parse_address(raw:str)->ParsedAddress:
    n=normalize_address(raw); low=n.casefold(); out=ParsedAddress(raw,n)
    components=parse_components(n); unprefixed_pair=components['unprefixed_pair']
    project,_=find_project(n)
    building=re.search(r'\btòa\s+([A-Za-z0-9.]+)\b',n,re.I) or re.search(r'(?<!\w)([A-Za-z]{1,2}\d(?:\.?\d{1,3})?)(?!\w)',n)
    if building: out.building_code=re.sub(r'[.\s]','',building.group(1)).upper()
    if project:
        out.input_type='POI_OR_PROJECT'; out.project_name=project['canonical_name']; out.landmark=project['canonical_name']
    elif building:
        out.input_type='POI_OR_PROJECT'; out.landmark='Tòa '+out.building_code
    # Only a leading number or an explicit 'số' denotes a house. Numbers in
    # street names, alley components and building codes are not house numbers.
    number=r"\d+[a-zA-Z]?(?:-\d+[a-zA-Z]?)?"
    m=re.search(rf"^(?:số\s*)?({number})(?:\s*/\s*({number}))?(?:\s*/\s*({number}))?(?=\s|,|$)",n,re.I)
    if m: out.house_number,out.alley_number,out.sub_alley_number=m.group(1),m.group(2),m.group(3)
    # Spoken/typed Hanoi addresses commonly place alley components before the street.
    alley=re.search(r"\bngõ\s+(\d+[a-zA-Z]?)\b",n,re.I)
    ngach=re.search(r"\bngách\s+(\d+[a-zA-Z]?)\b",n,re.I)
    if alley: out.alley_number=alley.group(1)
    if ngach: out.sub_alley_number=ngach.group(1)
    out.historical_ward=components['ward']
    out.historical_district=components['district']
    if re.search(r"hà nội|ha noi",low): out.municipality="Hà Nội"
    out.address_detail=components['address_prefix']
    # Street is the segment after the numeric address and before admin suffix.
    s=out.address_detail or ''
    s=re.sub(rf"^(?:số\s*)?{number}(?:\s*/\s*{number}){{0,2}}\s*[, ]*","",s,flags=re.I)
    s=re.sub(r"^(?:ngõ\s+\d+[a-zA-Z]?\s*)?(?:ngách\s+\d+[a-zA-Z]?\s*)?", "", s, flags=re.I)
    s=re.sub(r"^(?:phố|đường)\s+", "", s, flags=re.I)
    s=re.split(r",?\s*(?:phường|quận|huyện|thị xã|thành phố)\b",s,flags=re.I)[0].strip(" ,")
    if out.input_type=='POI_OR_PROJECT':
        out.street_name=None
    elif s: out.street_name=s or None
    return out
