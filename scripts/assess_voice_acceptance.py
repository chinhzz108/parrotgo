"""Evaluate captured live evidence only; never starts calls or providers."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

SCENARIOS = {'quiet', 'soft_slow', 'self_correction', 'speakerphone', 'traffic', 'tv', 'bystander'}


def assess(evidence):
    reasons, comparisons = [], []
    if evidence.get('measurement') != 'speaker_capture':
        reasons.append('Requires speaker capture; server/browser processing is not acoustic output.')
    baseline = evidence.get('baseline_setup')
    candidate = evidence.get('candidate_setup')
    keys = {'device', 'provider', 'network', 'capture_method'}
    if not isinstance(baseline, dict) or not keys <= baseline.keys() or baseline != candidate:
        reasons.append('Baseline and candidate must use the same documented device/provider/network/capture.')
    samples = evidence.get('samples') or []
    identities = [(s.get('revision'), s.get('load'), s.get('turn_id')) for s in samples]
    if len(identities) != len(set(identities)):
        reasons.append('Duplicate turn sample.')
    for load in (1, 4):
        groups = {}
        for revision in ('baseline', 'candidate'):
            rows = [s for s in samples if s.get('load') == load and s.get('revision') == revision]
            if not rows or not SCENARIOS <= {s.get('scenario') for s in rows}:
                reasons.append(f'{revision}/{load}: incomplete noise scenarios.')
            values = [s.get('useful_audio_ms') for s in rows]
            if not values or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in values):
                reasons.append(f'{revision}/{load}: missing valid acoustic latency samples.')
                groups[revision] = None
                continue
            values.sort()
            opportunities = sum(s.get('speech_opportunities', 0) for s in rows)
            false_interruptions = sum(s.get('false_interruptions', 0) for s in rows)
            lost = sum(s.get('lost_segments', 0) for s in rows)
            if opportunities <= 0 or false_interruptions < 0 or lost < 0:
                reasons.append(f'{revision}/{load}: invalid speech counters.')
            groups[revision] = dict(median_ms=median(values), p95_ms=values[math.ceil(.95*len(values))-1],
                                    opportunities=opportunities, false_interruptions=false_interruptions, lost=lost)
        old, new = groups.get('baseline'), groups.get('candidate')
        if old and new:
            checks = {'median_reduced_20_percent': new['median_ms'] <= old['median_ms']*.8,
                      'p95_increase_at_most_10_percent':new['p95_ms'] <= old['p95_ms']*1.1,
                      'false_interruptions_below_2_percent':new['opportunities'] > 0 and new['false_interruptions']/new['opportunities'] < .02,
                      'no_increase_in_lost_speech':new['lost'] <= old['lost']}
            comparisons.append(dict(load=load, baseline=old, candidate=new, checks=checks))
            reasons.extend(f'load {load}: {name}' for name, passed in checks.items() if not passed)
    return {'accepted': not reasons, 'reasons':reasons, 'comparisons':comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = assess(json.loads(args.evidence.read_text(encoding='utf-8')))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['accepted'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
