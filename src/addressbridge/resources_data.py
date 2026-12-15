"""Versioned resources live outside the mutable /app/data volume."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

RESOURCE_ROOT = Path(__file__).with_name('resources')
DATA_ROOT = RESOURCE_ROOT if RESOURCE_ROOT.exists() else Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def validated_catalog():
    manifest = json.loads((RESOURCE_ROOT / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['schema_version'] != 1:
        raise ValueError('Unsupported AddressBridge resources')
    required = {'speech_places.v1.json', 'data/processed/hanoi_old_units.csv', 'data/processed/hanoi_new_units.csv',
                'data/processed/hanoi_crosswalk.csv', 'data/processed/hanoi_legal_crosswalk_verified.csv',
                'data/evaluation/legal_evidence_packets.csv', 'data/raw/official/1656-nq.html.txt',
                'data/addressbridge_source_manifest.json'}
    if not required.issubset(manifest['files']):
        raise ValueError('Incomplete AddressBridge manifest')
    for name, checksum in manifest['files'].items():
        path = (RESOURCE_ROOT / name).resolve()
        if not path.is_relative_to(RESOURCE_ROOT.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError('AddressBridge resource checksum mismatch')
    catalog = json.loads((RESOURCE_ROOT / 'speech_places.v1.json').read_text(encoding='utf-8'))
    if catalog['schema_version'] != 1 or catalog['catalog_version'] != manifest['catalog_version']:
        raise ValueError('AddressBridge catalog version mismatch')
    return catalog
