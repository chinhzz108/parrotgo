from scripts.assess_voice_acceptance import SCENARIOS, assess


def evidence():
    setup = dict(device='synthetic', provider='synthetic', network='synthetic', capture_method='synthetic')
    samples = [dict(revision=revision, load=load, turn_id=str(i), scenario=scenario,
                    useful_audio_ms=latency, speech_opportunities=100, false_interruptions=1, lost_segments=0)
               for load in (1, 4) for revision, latency in [('baseline',1000),('candidate',800)]
               for i, scenario in enumerate(sorted(SCENARIOS))]
    return dict(measurement='speaker_capture', baseline_setup=setup, candidate_setup=setup, samples=samples)


def test_acceptance_requires_acoustic_evidence_and_all_scenarios():
    assert not assess({})['accepted']
    data = evidence()
    assert assess(data)['accepted']
    data['measurement'] = 'server'
    assert not assess(data)['accepted']


def test_acceptance_rejects_slow_p95_false_interruptions_and_duplicate_turns():
    data = evidence()
    row = next(s for s in data['samples'] if s['revision'] == 'candidate')
    row.update(useful_audio_ms=1200, false_interruptions=20)
    result = assess(data)
    assert not result['accepted']
    assert any('p95' in reason for reason in result['reasons'])
    assert any('false_interruptions' in reason for reason in result['reasons'])
    data['samples'].append(row)
    assert any('Duplicate' in reason for reason in assess(data)['reasons'])
