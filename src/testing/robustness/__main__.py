"""python -m src.testing.robustness --help"""
import argparse
import gzip
import json
import hashlib
from pathlib import Path
from .corpus import roots, variants, smoke, load, save
from .models import RunConfig, Scenario


def main():
    parser = argparse.ArgumentParser(description='ParrotGo synthetic text/state/SQLite evaluation; no real audio')
    commands = parser.add_subparsers(dest='command',required=True)
    listing = commands.add_parser('list')
    listing.add_argument('--family')
    generate = commands.add_parser('generate')
    generate.add_argument('--output',type=Path,required=True)
    generate.add_argument('--count',type=int,default=100000)
    generate.add_argument('--seed',type=int,default=20261016)
    generate.add_argument('--roots',action='store_true')
    run = commands.add_parser('run')
    run.add_argument('--profile',choices=['smoke','regression','stress','live'],default='regression')
    run.add_argument('--input',type=Path)
    run.add_argument('--addressbridge',choices=['off','shadow','on'],default='on')
    run.add_argument('--nlu-engine',choices=['legacy','model_v2'],default='legacy')
    run.add_argument('--model-fixtures',action='store_true')
    run.add_argument('--output',type=Path,default=Path('reports/robustness'))
    run.add_argument('--run-id')
    run.add_argument('--max-cases',type=int)
    run.add_argument('--max-turns',type=int,default=15)
    run.add_argument('--max-requests',type=int,default=1000)
    run.add_argument('--max-seconds',type=float)
    run.add_argument('--count',type=int,default=100000)
    run.add_argument('--seed',type=int,default=20261016)
    run.add_argument('--shard',type=int,default=0)
    run.add_argument('--shards',type=int,default=1)
    run.add_argument('--resume',action='store_true')
    run.add_argument('--judge',action='store_true')
    run.add_argument('--storage',choices=['disk','memory'])
    replay = commands.add_parser('replay')
    replay.add_argument('--run',type=Path,required=True)
    replay.add_argument('--case',required=True)
    replay.add_argument('--output',type=Path,default=Path('reports/robustness'))
    minimize = commands.add_parser('minimize')
    minimize.add_argument('--run',type=Path,required=True)
    minimize.add_argument('--case',required=True)
    minimize.add_argument('--attempts',type=int,default=30)
    minimize.add_argument('--output',type=Path,default=Path('reports/robustness'))
    compare = commands.add_parser('compare')
    compare.add_argument('--baseline',type=Path,required=True)
    compare.add_argument('--current',type=Path,required=True)
    compare.add_argument('--gate-safety',action='store_true')
    args = parser.parse_args()
    if args.command=='list':
        for case in roots():
            if not args.family or case.family==args.family: print(case.id,case.title)
        return 0
    if args.command=='generate':
        save(args.output,roots() if args.roots else variants(args.seed,args.count))
        print(args.output)
        return 0
    if args.command=='compare':
        from .reporting import compare
        result = compare(args.baseline,args.current)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(bool(result['regressions'] or result['missing'] or (args.gate_safety and result['safety_failures'])))
    if args.command in {'replay','minimize'}:
        return replay_or_minimize(args)
    from .engine import run_suite
    corpus_fingerprint='roots-v1:'+args.profile
    if args.input:
        digest=hashlib.sha256()
        with args.input.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
        corpus_fingerprint=digest.hexdigest()
    elif args.profile=='stress': corpus_fingerprint=f'variants-v1:{args.seed}:{args.count}'
    scenarios = load(args.input) if args.input else smoke() if args.profile in {'smoke','live'} else variants(args.seed,args.count) if args.profile=='stress' else roots()
    if args.profile=='live' and not args.input:
        # Real provider assessment: no injected outages or prepared-turn races.
        selected=[s for s in smoke() if s.family not in {'fault','timing'}]
        scenarios=sorted(selected,key=lambda s:(s.context,s.family))
    config = RunConfig(profile=args.profile,mode='live' if args.profile=='live' else 'offline',
                       nlu_engine=args.nlu_engine,model_fixtures=args.model_fixtures,
                       addressbridge=args.addressbridge,output=args.output,run_id=args.run_id,
                       max_cases=args.max_cases,max_turns=args.max_turns,max_requests=args.max_requests,
                       max_seconds=args.max_seconds or (1800 if args.profile=='live' else 86400),
                       shard=args.shard,shards=args.shards,resume=args.resume,judge=args.judge,
                       storage=args.storage or ('memory' if args.profile=='stress' else 'disk'))
    config.corpus_fingerprint=corpus_fingerprint
    result = run_suite(scenarios,config)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if any(result['counts'].get(k,0) for k in ['FAIL','ERROR']) else 2 if any(result['counts'].get(k,0) for k in ['BLOCKED','NOT_RUN']) else 0


def replay_or_minimize(args):
    from .engine import run_suite
    from .oracle import fingerprint
    # Validate IDs before using them as paths.
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',args.case): raise ValueError('Invalid case ID')
    folder = args.run/'cases'/args.case
    with gzip.open(folder/'trace.json.gz','rt',encoding='utf-8') as stream: old = json.load(stream)
    scenario = Scenario.model_validate(old['scenario'])
    source = json.loads((args.run/'manifest.json').read_text(encoding='utf-8'))['config']
    mode = 'offline' if source['mode']=='offline' else 'replay'
    config = RunConfig(output=args.output,mode=mode,addressbridge=source['addressbridge'],
                       nlu_engine=source.get('nlu_engine','legacy'),model_fixtures=source.get('model_fixtures',False),
                       cassette=folder/'cassette.json' if mode=='replay' else None,
                       start_time=source['start_time'],max_seconds=3600)
    if args.command=='replay':
        result = run_suite([scenario],config)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(result['counts'].get('PASS',0)!=1)
    if mode!='offline':
        raise ValueError('Live minimization requires new inputs/API calls; use exact replay or an explicitly budgeted live run')
    expected = set(fingerprint(old['result']))
    if not expected: raise ValueError('No assertion failure to minimize')
    verified=run_suite([scenario],config)
    verified_result=json.loads((Path(verified['directory'])/'results.jsonl').read_text(encoding='utf-8').splitlines()[0])
    expected &= set(fingerprint(verified_result))
    if not expected: raise ValueError('Recorded failure no longer reproduces under the current evaluator')
    attempts, evidence = 0, [verified['directory']]
    changed = True
    while changed and attempts < args.attempts:
        changed = False
        for index in range(len(scenario.events)):
            if attempts>=args.attempts: break
            candidate = scenario.model_copy(deep=True)
            candidate.events.pop(index)
            try: candidate = Scenario.model_validate(candidate.model_dump())
            except ValueError: continue
            attempts += 1
            summary = run_suite([candidate],config)
            result = json.loads((Path(summary['directory'])/'results.jsonl').read_text(encoding='utf-8').splitlines()[0])
            if expected.intersection(fingerprint(result)):
                scenario = candidate
                evidence.append(summary['directory'])
                changed = True
                break
    target = args.output/('minimized-'+args.case+'-'+__import__('uuid').uuid4().hex[:8]+'.jsonl')
    save(target,[scenario])
    print(json.dumps({'scenario':str(target),'attempts':attempts,'verified_runs':evidence},ensure_ascii=False))
    return 0


if __name__=='__main__': raise SystemExit(main())
