from __future__ import annotations
import json
from pathlib import Path
from .normalization import matching_key

GAZETTEER_PATH=Path(__file__).resolve().parent/'config/poi_gazetteer.json'

def load_gazetteer():
    with GAZETTEER_PATH.open(encoding='utf-8') as handle:
        return json.load(handle)

def find_project(value):
    key=matching_key(value)
    for project in load_gazetteer():
        aliases=sorted(project['aliases'],key=len,reverse=True)
        for alias in aliases:
            alias_key=matching_key(alias)
            if alias_key and (' ' + alias_key + ' ') in (' ' + key + ' '):
                return project,alias
    return None,None
