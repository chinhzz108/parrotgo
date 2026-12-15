"""Candidate-only bridge for booking; uses the existing map client and budget."""
import copy
import logging
import re
import unicodedata
from src.addressbridge.resources_data import validated_catalog
from src.addressbridge.street_normalization import folded_street

logger = logging.getLogger(__name__)


def session_configuration():
    from src.config import settings
    mode, version = settings.ADDRESSBRIDGE_MODE, None
    if mode != 'off':
        try:
            version = validated_catalog()['catalog_version']
        except (OSError, ValueError, KeyError, TypeError):
            logger.warning('AddressBridge unavailable category=resources')
            mode = 'off'
    return {'addressbridge_mode': mode, 'addressbridge_version': version}


def proposals(query):
    """Match whole place phrases; preserve the original span and all qualifiers."""
    from src.services.service_area import explicit_province, province_key
    from src.services.stt_aliases import catalog
    province = explicit_province(query)
    text = unicodedata.normalize('NFC', query)
    # Folding punctuation changes offsets; match words against original spans.
    words = list(re.finditer(r'\w+', text))
    tokens = [folded_street(w.group()) for w in words]
    entries = list(validated_catalog()['entries']) + [
        {'id': 'legacy-' + str(i), 'canonical': r['canonical'], 'aliases': [r['spoken']],
         'provinces': r['provinces'], 'address_hint': '', 'verification_status': 'candidate_only'}
        for i, r in enumerate(catalog())]
    matches = []
    for entry in entries:
        if province and province_key(province) not in {province_key(p) for p in entry['provinces']}:
            continue
        for alias in [entry['canonical'], *entry['aliases']]:
            parts = folded_street(alias).split()
            for start in range(len(tokens) - len(parts) + 1):
                if not parts or tokens[start:start + len(parts)] != parts:
                    continue
                left, right = words[start].start(), words[start + len(parts) - 1].end()
                canonical = text[left:right].casefold() == entry['canonical'].casefold()
                replacement = text[:left] + entry['canonical'] + text[right:]
                matches.append((len(parts), canonical, entry, replacement))
    if not matches:
        return []
    longest = max(x[0] for x in matches)
    matches = [m for m in matches if m[0] == longest]
    if any(m[1] for m in matches):
        matches = [m for m in matches if m[1]]
    result, seen = [], set()
    for _, exact, entry, replacement in matches:
        identity = (entry['canonical'], entry['address_hint'])
        if identity in seen:
            continue
        seen.add(identity)
        result.append({**entry, 'query': replacement, 'exact': exact})
    return result


def local_analysis(query):
    """No provider side effects, including in shadow mode."""
    from src.addressbridge.resolver import resolve
    from src.services.service_area import explicit_province, province_key
    province = explicit_province(query)
    aliases = proposals(query)
    analysis = None
    hanoi_only = aliases and all(p['provinces'] == ['Hà Nội'] for p in aliases)
    if province_key(province) == province_key('Hà Nội') or (not province and hanoi_only):
        analysis = resolve(query, provider_client=None)
    return aliases, analysis


def bridge_result(query, base, resolve_query, *, target, revision, version):
    from src.core.state import empty_address_slot
    from src.services.stt_aliases import _exact
    try:
        body = validated_catalog()
        if version != body['catalog_version']:
            raise ValueError('Catalog changed during session')
        aliases, analysis = local_analysis(query)
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning('AddressBridge unavailable category=resources_or_version')
        return base
    if base['tool_status'] == 'API_ERROR':
        return base
    if analysis and analysis.get('status') == 'WARD_DISTRICT_MISMATCH':
        slot = copy.deepcopy(base['slot'])
        slot.update(status='needs_clarification', clarification_kind='bridge_admin', requires_confirmation=False)
        return {'slot': slot, 'tool_status': 'AMBIGUOUS'}
    if base['tool_status'] == 'SUCCESS' and _exact(query, base['slot']):
        return base
    if len(aliases) > 3:
        slot = empty_address_slot()
        slot.update(raw=query, status='needs_clarification', clarification_kind='alias_ambiguous')
        return {'slot': slot, 'tool_status': 'AMBIGUOUS'}
    candidates = []
    for proposal in aliases[:3]:
        # The hint distinguishes branches but is never a verified booking address.
        search = proposal['query']
        if len(aliases) > 1 and proposal['address_hint']:
            search += ', ' + proposal['address_hint']
        result = resolve_query(search)
        if result['tool_status'] == 'API_ERROR':
            return result
        if result['tool_status'] == 'SUCCESS':
            from rapidfuzz.fuzz import WRatio
            name = result['slot'].get('address_name') or ''
            if WRatio(folded_street(proposal['canonical']), folded_street(name)) < 70:
                continue
            result = copy.deepcopy(result)
            note = result['slot'].get('note')
            result['slot']['note'] = '; '.join(x for x in [note, 'Chi tiết khách cung cấp: ' + query] if x)
            candidates.append({'name': proposal['canonical'], 'formatted': result['slot'].get('formatted'),
                               'slot': result['slot'], 'query': search, 'id': proposal['id'],
                               'source': 'speech_catalog', 'target': target, 'revision': revision,
                               'source_row': proposal.get('source_row'), 'catalog_version': version})
    # Fuzzy street candidates observed through the same shared map transport.
    if not aliases and analysis and base['tool_status'] == 'NOT_FOUND':
        from src.addressbridge.parser import parse_address
        from src.addressbridge.street_ranking import rank_features
        parsed = parse_address(query)
        if parsed.street_name and resolve_query.street_candidates:
            ranked = [(item, rank_features(parsed.street_name, item['name'], district_input=parsed.historical_district,
                       district_candidate=item.get('district'), provider_supported=True))
                       for item in resolve_query.street_candidates(parsed.street_name, parsed.historical_district)]
            ranked.sort(key=lambda pair: (-pair[1]['ranking_score'], pair[0].get('ref_id', '')))
            for item, features in ranked[:3]:
                if features['name_similarity'] < 65:
                    continue
                resolved = resolve_query(item['name'] + ', Hà Nội', selected=item)
                if resolved['tool_status'] == 'API_ERROR':
                    return resolved
                if resolved['tool_status'] == 'SUCCESS':
                    candidate_slot = resolved['slot']
                    candidate_slot['note'] = 'Chi tiết khách cung cấp: ' + query
                    candidates.append({'name': item['name'], 'formatted': candidate_slot.get('formatted'),
                                       'slot': candidate_slot, 'source': 'street_ranking', 'target': target,
                                       'revision': revision, 'catalog_version': version, 'features': features})
    if candidates:
        slot = empty_address_slot()
        # Voice callers must make one decision at a time.  Keep only the
        # highest-ranked result so neither templates nor downstream adapters
        # can expose a numbered list of places.
        slot.update(raw=query, status='needs_clarification', clarification_kind='bridge_candidates', candidates=candidates[:1])
        return {'slot': slot, 'tool_status': 'AMBIGUOUS'}
    if analysis and base['tool_status'] != 'SUCCESS':
        # Legal relationships inform a clarification, never fabricate a pin.
        base = copy.deepcopy(base)
        base['slot']['resolution_provenance'] = [{'source': 'addressbridge', 'status': analysis['status'],
            'catalog_version': version, 'successor_codes': [s['new_code'] for s in analysis.get('successors', [])]}]
    return base
