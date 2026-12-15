"""Versioned, bounded speech aliases and deterministic cross-query arbitration."""

import copy
import json
import re
from functools import lru_cache
from pathlib import Path

from src.db.in_memory_cache import normalize_geo_key
from src.services.service_area import explicit_province, province_key


@lru_cache(maxsize=1)
def catalog():
    path = Path(__file__).with_name('catalogs') / 'speech_aliases.v1.json'
    body = json.loads(path.read_text(encoding='utf-8'))
    if body['schema_version'] != 1:
        raise ValueError('Unsupported speech alias catalog')
    return body['aliases']


def variants(query):
    """Only whole spoken name prefixes; keep every following qualifier intact."""
    province = explicit_province(query)
    header = re.match(r'^\s*(?:(?:tòa|toà|toa)\s+(?:nhà|nha)|trung\s+tâm\s+thương\s+mại|tttm)\s+',query,re.I)
    prefix = query[:header.end()] if header else ''
    body = query[len(prefix):]
    key = normalize_geo_key(body)
    found = []
    for row in catalog():
        alias = normalize_geo_key(row['spoken'])
        if key != alias and not key.startswith(alias + ' ') and not key.startswith(alias + ','):
            continue
        if province and province_key(province) not in {province_key(p) for p in row['provinces']}:
            continue
        # Prefix consists of whole words, so offsets are found on original text.
        match = re.match(r'^\s*' + r'\s+'.join(r'[^\s,.;]+' for _ in alias.split()), body)
        canonical = prefix + row['canonical'] + body[match.end():]
        if canonical not in found:
            found.append(canonical)
    return found


def _identity(slot):
    if slot.get('place_id'):
        return ('id', slot['place_id'])
    name, address = slot.get('address_name'), slot.get('formatted')
    return ('text', normalize_geo_key(name), normalize_geo_key(address)) if name and address else None


def _exact(query, slot):
    key = normalize_geo_key(query).strip(' ,.')
    name = normalize_geo_key(slot.get('address_name') or '').strip(' ,.')
    address = normalize_geo_key(slot.get('formatted') or '').strip(' ,.')
    if key in {name, address}:
        return True
    from src.services.driver_address import requested_place_name
    components = slot.get('components') or {}
    core = normalize_geo_key(requested_place_name(query, components)).strip(' ,.')
    if core == name and core:
        province = explicit_province(query)
        if not province or province_key(province) == province_key(components.get('province_city')):
            return True
    # An official catalog alias is stronger than an approximate provider name.
    from src.services.map_resolver import geo_cache
    return any(p['place_id'] == slot.get('place_id') for p in geo_cache.lookup_address(query))


def combine(original, branches):
    """branches are (query, result) in original/alias order, never arrival order."""
    from src.core.state import empty_address_slot
    provenance = [{'query': q, 'source': 'original' if i == 0 else 'speech_alias',
                   'tool_status': r['tool_status'], 'place_id': r['slot'].get('place_id'),
                   'name': r['slot'].get('address_name'), 'formatted': r['slot'].get('formatted')}
                  for i, (q, r) in enumerate(branches)]
    base = branches[0][1]
    successes = [r for _, r in branches if r['tool_status'] == 'SUCCESS']
    chosen = None
    if base['tool_status'] == 'SUCCESS' and _exact(original, base['slot']):
        chosen = base
    elif successes and all(_identity(r['slot']) is not None and _identity(r['slot']) == _identity(successes[0]['slot']) for r in successes):
        if base['tool_status'] in {'SUCCESS', 'NOT_FOUND'}:
            chosen = successes[0]
    if chosen:
        chosen = copy.deepcopy(chosen)
        chosen['slot'].update(raw=original, resolution_provenance=provenance, requires_confirmation=True)
        return chosen
    if len(branches) == 1:
        base['slot']['resolution_provenance'] = provenance
        return base
    # Provider failures must remain explicit rather than becoming a false miss.
    if base['tool_status'] == 'API_ERROR':
        base['slot']['resolution_provenance'] = provenance
        return base
    if not successes and all(r['tool_status'] == 'NOT_FOUND' for _, r in branches):
        base['slot']['resolution_provenance'] = provenance
        return base
    slot = empty_address_slot()
    slot.update(raw=original, status='needs_clarification', clarification_kind='alias_ambiguous',
                resolution_provenance=provenance)
    return {'slot': slot, 'tool_status': 'AMBIGUOUS'}
