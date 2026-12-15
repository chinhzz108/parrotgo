"""Bounded process shards for a large offline corpus (not agent delegation)."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
from .models import RunConfig


def worker(arguments):
    from .corpus import variants
    from .engine import run_suite
    config,count,seed=arguments
    return run_suite(variants(seed,count),RunConfig.model_validate(config))


def main():
    parser=argparse.ArgumentParser(description='Run offline stress shards in separate processes')
    parser.add_argument('--count',type=int,default=100000)
    parser.add_argument('--seed',type=int,default=20261016)
    parser.add_argument('--workers',type=int,default=min(8,os.cpu_count() or 1))
    parser.add_argument('--output',type=Path,default=Path('reports/robustness'))
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if not 1<=args.workers<=32: parser.error('workers must be between 1 and 32')
    root=args.output/args.run_id
    root.mkdir(parents=True,exist_ok=args.resume)
    metadata=root/'matrix.json'
    if args.resume:
        previous=json.loads(metadata.read_text(encoding='utf-8'))
        if any(previous[k]!=getattr(args,k) for k in ('count','seed','workers')): raise ValueError('Matrix resume input changed')
    else: metadata.write_text(json.dumps(vars(args),default=str,indent=2),encoding='utf-8')
    tasks=[]
    for shard in range(args.workers):
        config=RunConfig(profile='stress',storage='memory',output=root,run_id=f'shard-{shard:02d}',
                         shard=shard,shards=args.workers,max_seconds=86400,resume=args.resume,
                         corpus_fingerprint=f'variants-v1:{args.seed}:{args.count}')
        tasks.append((config.model_dump(),args.count,args.seed))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(worker,task) for task in tasks]
        for future in as_completed(futures):
            result=future.result()
            print(json.dumps({'shard':result['directory'],'counts':result['counts']},ensure_ascii=False),flush=True)
    results=[]
    for shard in range(args.workers):
        folder=root/f'shard-{shard:02d}'
        for line in (folder/'results.jsonl').read_text(encoding='utf-8').splitlines():
            record=json.loads(line)
            record['evidence']=f'shard-{shard:02d}/cases/{record["id"]}/trace.json.gz'
            results.append(record)
    results.sort(key=lambda r:r['id'])
    with (root/'results.jsonl').open('x',encoding='utf-8') as stream:
        for record in results: stream.write(json.dumps(record,ensure_ascii=False)+'\n')
    from .reporting import summarize
    summary=summarize(root)
    print(json.dumps({'total':summary['total'],'counts':summary['counts'],'directory':str(root)},ensure_ascii=False))
    if summary['counts'].get('FAIL') or summary['counts'].get('ERROR'): return 1
    return 2 if summary['counts'].get('BLOCKED') or summary['counts'].get('NOT_RUN') else 0


if __name__=='__main__': raise SystemExit(main())
