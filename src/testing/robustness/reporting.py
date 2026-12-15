"""Append-only execution records and escaped standalone summaries."""
import collections
import html
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from .oracle import fingerprint


def summarize(directory):
    directory = Path(directory)
    results = [json.loads(line) for line in (directory/'results.jsonl').read_text(encoding='utf-8').splitlines() if line]
    counts = collections.Counter(r['status'] for r in results)
    failures, coverage, states = collections.defaultdict(list), collections.Counter(), collections.Counter()
    context_counts=collections.Counter()
    for r in results:
        coverage[f"{r['family']}/{r['context']}"] += 1
        states.update(r.get('observed_states',[]))
        if r.get('context_reached') is not None: context_counts['reached' if r['context_reached'] else 'not_reached']+=1
        for code in fingerprint(r): failures[code].append(r['id'])
    latencies=sorted(t for r in results for t in r.get('turn_latency_ms',[]))
    turn_counts=sorted(r.get('turns',0) for r in results if r['status']!='NOT_RUN')
    def percentile(values,p): return values[max(0,(len(values)*p+99)//100-1)] if values else None
    summary = {'counts': dict(counts), 'executed': sum(counts[s] for s in ['PASS','FAIL','ERROR','BLOCKED']),
               'total': len(results), 'failures': dict(failures), 'coverage': dict(coverage),
               'observed_states':dict(states),
               'prelude_contexts':dict(context_counts),
               'setup_statuses':dict(collections.Counter(r.get('setup_status','not_run') for r in results)),
               'target_statuses':dict(collections.Counter(r.get('target_status','not_run') for r in results)),
               'backend_turn_latency_ms':{'samples':len(latencies),'p50':percentile(latencies,50),'p95':percentile(latencies,95)},
               'turns_per_case':{'p50':percentile(turn_counts,50),'p95':percentile(turn_counts,95)},
               'evidence_scope': 'synthetic_text_not_audio',
               'coverage_limits': ['No exhaustive infinite dialogue coverage', 'Observed state coverage is in each trace',
                                   'Root combinations are declarative, not independently human reviewed transcripts']}
    (directory/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    suite = ET.Element('testsuite', name='text_robustness', tests=str(len(results)),
                       failures=str(counts['FAIL']), errors=str(counts['ERROR']),
                       skipped=str(counts['NOT_RUN']+counts['BLOCKED']))
    for r in results:
        case = ET.SubElement(suite,'testcase', name=r['id'], classname=r['family'], time=str(r.get('elapsed_ms',0)/1000))
        if r['status'] != 'PASS':
            kind = 'failure' if r['status']=='FAIL' else 'error' if r['status']=='ERROR' else 'skipped'
            ET.SubElement(case,kind,message=r.get('reason',r['status'])).text = json.dumps(r.get('failures',[]),ensure_ascii=False)
    ET.ElementTree(suite).write(directory/'junit.xml',encoding='utf-8',xml_declaration=True)
    esc = lambda v: html.escape(str(v),quote=True)
    rows = ''.join(f'<tr><td>{esc(r["id"])}</td><td>{esc(r["family"])}</td><td>{esc(r["status"])}</td>'
                   f'<td>{esc(r.get("setup_status","not_run"))}</td><td>{esc(r.get("target_status","not_run"))}</td>'
                   f'<td>{esc(", ".join(fingerprint(r)))}</td><td><a href="{esc(r.get("evidence", "cases/"+r["id"]+"/trace.json.gz"))}">trace</a></td></tr>' for r in results)
    page = '<!doctype html><meta charset="utf-8"><title>ParrotGo text robustness</title><style>body{font:14px system-ui;margin:2rem}td,th{padding:8px;border-bottom:1px solid #ddd;text-align:left}table{border-collapse:collapse}</style>'
    page += f'<h1>Text robustness</h1><p>Văn bản tổng hợp; không chứng minh STT/TTS/audio.</p><pre>{esc(json.dumps(dict(counts),ensure_ascii=False))}</pre>'
    page += '<table><tr><th>Case</th><th>Family</th><th>Status</th><th>Setup</th><th>Target</th><th>Failed checks</th><th>Evidence</th></tr>'+rows+'</table>'
    (directory/'index.html').write_text(page,encoding='utf-8')
    lines = ['# Lỗi hội thoại phát hiện', '', 'Các ca FAIL vẫn là FAIL; không tự sửa bot hoặc oracle.', '']
    for code, cases in sorted(failures.items()):
        lines += [f'## {code}', '', f'{len(cases)} ca. Ví dụ: '+', '.join(cases[:8]), '']
    (directory/'failures.md').write_text('\n'.join(lines),encoding='utf-8')
    return summary


def case_html(document):
    esc=lambda v:html.escape(str(v),quote=True)
    rows=[]
    for turn in document['trace']:
        actual=turn.get('actual_turns') or [{'input':turn['input']['text'],'response':turn['after'].get('response','')}]
        dialogue=''.join(f'<p><b>Khách:</b> {esc(t["input"])}</p><p><b>Bot:</b> {esc(t["response"])}</p>' for t in actual)
        details=json.dumps({'failures':turn.get('failures',[]),'slot_diff':turn.get('slot_diff',{}),
                            'state':turn['after']['state'],'database':turn['after']['database']},ensure_ascii=False,indent=2)
        rows.append(f'<article><h2>{turn["event"]+1}. {esc(turn["input"]["kind"])}</h2>{dialogue}<details><summary>State / SQLite / assertion</summary><pre>{esc(details)}</pre></details></article>')
    return '<!doctype html><meta charset="utf-8"><title>Case evidence</title><style>body{font:15px system-ui;max-width:1050px;margin:2rem auto}article{border-bottom:1px solid #ccc;padding:1rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'+f'<h1>{esc(document["scenario"]["id"])}</h1><p>{esc(document["result"]["status"])} · synthetic text, no audio</p>'+''.join(rows)


def compare(baseline, current):
    def read(path):
        path=Path(path)
        if path.is_file():
            data=json.loads(path.read_text(encoding='utf-8'))
            return {r['id']:r for r in data['cases']}
        return {r['id']:r for r in (json.loads(l) for l in (path/'results.jsonl').read_text(encoding='utf-8').splitlines())}
    old, new = read(baseline), read(current)
    regressions, improved, missing = [], [], []
    for key, result in old.items():
        if key not in new or new[key]['status'] in {'NOT_RUN','BLOCKED'}:
            missing.append(key); continue
        if result.get('scenario_hash') and new[key].get('scenario_hash') != result['scenario_hash']:
            regressions.append({'id':key,'added':['scenario_changed_requires_review']})
        added = set(fingerprint(new[key])) - set(fingerprint(result))
        if added or (new[key]['status']=='ERROR' and result['status']!='ERROR'):
            regressions.append({'id':key,'added':sorted(added)})
        if set(fingerprint(result))-set(fingerprint(new[key])): improved.append(key)
    safety=[{'id':key,'codes':[c for c in fingerprint(r) if c.startswith('safety:')]} for key,r in new.items() if any(c.startswith('safety:') for c in fingerprint(r))]
    return {'regressions':regressions,'improved':improved,'missing':missing,'safety_failures':safety,
            'new_cases':sorted(set(new)-set(old))}
