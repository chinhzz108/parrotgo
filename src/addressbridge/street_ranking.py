from __future__ import annotations
from rapidfuzz.fuzz import ratio, WRatio
from .street_normalization import normalize_street,folded_street

def rank_features(query:str,candidate:str,*,district_input=None,district_candidate=None,provider_supported=False,location_specificity='STREET'):
    accented=ratio(normalize_street(query),normalize_street(candidate))
    folded=WRatio(folded_street(query),folded_street(candidate))
    district_agreement=None
    if district_input and district_candidate:
        district_agreement=folded_street(district_input)==folded_street(district_candidate)
    score=0.55*accented+0.30*folded
    if provider_supported: score+=8
    if district_agreement is True: score+=7
    elif district_agreement is False: score-=5
    if location_specificity in {'HOUSE','POI'}: score+=3
    return {
        'ranking_score':round(max(0,min(100,score)),2),
        'name_similarity':round(max(accented,folded),2),
        'accented_similarity':round(accented,2),
        'folded_similarity':round(folded,2),
        'district_agreement':district_agreement,
        'score_explanation':['street-name similarity']+(['provider-supported location'] if provider_supported else [])+(['district agreement'] if district_agreement is True else ['district conflict'] if district_agreement is False else []),
    }
