"""Rerun the exact 15 audited synthetic scenarios without changing their oracles."""
import argparse
import gzip
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--audit',type=Path,default=Path('reports/live-15-analysis-20261016.json'))
    parser.add_argument('--max-requests',type=int,default=1000)
    parser.add_argument('--max-seconds',type=float,default=1800)
    args=parser.parse_args()
    audit=json.loads(args.audit.read_text(encoding='utf-8'))
    source=Path(audit['source_run'])
    scenarios=[]
    old={r['id']:r for r in map(json.loads,(source/'results.jsonl').read_text(encoding='utf-8').splitlines())}
    for item in audit['audit']:
        with gzip.open(source/'cases'/item['id']/'trace.json.gz','rt',encoding='utf-8') as stream:
            scenarios.append(json.load(stream)['scenario'])
    if len(scenarios)!=15 or len({s['id'] for s in scenarios})!=15:
        raise ValueError('Audit must contain exactly 15 distinct original scenarios')
    if args.live:
        with gzip.open(source/'cases'/scenarios[0]['id']/'trace.json.gz','rt',encoding='utf-8') as stream:
            runtime=json.load(stream)['result']['runtime']
        os.environ.update(LLM_MODE=runtime['llm'],MAP_MODE=runtime['map'],RAG_ENABLED=str(runtime['rag']).lower())
        if runtime.get('model'):
            os.environ[runtime['llm'].upper()+'_MODEL']=runtime['model']
    from src.testing.robustness.engine import run_suite
    from src.testing.robustness.models import RunConfig
    config=RunConfig(nlu_engine='model_v2',model_fixtures=not args.live,
                     mode='live' if args.live else 'offline',profile='live' if args.live else 'regression',
                     addressbridge='on',run_id=args.run_id,max_cases=15,max_turns=15,
                     max_requests=args.max_requests,max_seconds=args.max_seconds,
                     corpus_fingerprint='exact-audited-live-15-v1')
    summary=run_suite(scenarios,config)
    directory=Path(summary['directory'])
    current=[json.loads(line) for line in (directory/'results.jsonl').read_text(encoding='utf-8').splitlines()]
    comparison=[{'id':r['id'],'original_status':old[r['id']]['status'],'status':r['status'],
                 'context_reached':r.get('context_reached'),'setup_status':r.get('setup_status','not_run'),
                 'target_status':r.get('target_status','not_run'),'failure_categories':r.get('failure_categories',[]),
                 'failures':r.get('failures',[])} for r in current]
    (directory/'comparison.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# Chạy lại đúng 15 ca tổng hợp','', 'Run gốc giữ nguyên 35 PASS / 15 FAIL. Bộ này không kiểm tra audio.','',
           '| ID | Gốc | Mới | Setup | Mục tiêu | Context |','|---|---|---|---|---|---|']
    lines += [f"| {r['id']} | {r['original_status']} | {r['status']} | {r['setup_status']} | {r['target_status']} | {r['context_reached']} |" for r in comparison]
    (directory/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return int(any(r['status']!='PASS' or r.get('target_status')!='passed' for r in current))


if __name__=='__main__':
    raise SystemExit(main())
