from __future__ import annotations
import re, unicodedata

PREFIX_RE=re.compile(r'^(?:phố|pho|đường|duong|đại lộ|dai lo)\s+',re.I)

def normalize_street(value:str)->str:
    """NFC, punctuation and spacing normalization while preserving accents."""
    text=unicodedata.normalize('NFC',value or '').strip()
    text=re.sub(r'[.,;:]+',' ',text)
    text=PREFIX_RE.sub('',text)
    return re.sub(r'\s+',' ',text).strip().casefold()

def folded_street(value:str)->str:
    text=unicodedata.normalize('NFD',normalize_street(value))
    return ''.join(ch for ch in text if unicodedata.category(ch)!='Mn').replace('đ', 'd')

def canonical_display(value:str)->str:
    text=PREFIX_RE.sub('',unicodedata.normalize('NFC',value or '').strip())
    return re.sub(r'\s+',' ',text)

def extract_provider_street(item:dict)->str|None:
    direct=item.get('street')
    if direct: return canonical_display(str(direct))
    for field in ('name','display'):
        value=str(item.get(field) or '')
        match=re.search(r'(?:^|,\s*)(?:phố|đường)\s+([^,]+)',value,re.I)
        if match:
            candidate=re.sub(r'^(?:số\s*)?\d+[A-Za-z]?\s+','',match.group(1),flags=re.I)
            return canonical_display(candidate)
    return None
