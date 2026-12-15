"""Execute a disjoint ordinal range of the deterministic offline stress corpus."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from itertools import islice
import json
from pathlib import Path
import sys

# Direct script execution must find the repository package without pip edits.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def worker(args):
    from src.testing.robustness.corpus import variants
    from src.testing.robustness.engine import run_suite
    from src.testing.robustness.models import RunConfig
    config,start,stop,seed=args
    return run_suite(islice(variants(seed,stop),start,stop),RunConfig.model_validate(config))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start',type=int,required=True)
    parser.add_argument('--stop',type=int,required=True)
    parser.add_argument('--seed',type=int,default=20261016)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    if not 0<=args.start<args.stop or not 1<=args.workers<=12: parser.error('Invalid range/workers')
    root=args.output/args.run_id; root.mkdir(parents=True,exist_ok=False)
    (root/'range.json').write_text(json.dumps(vars(args),default=str,indent=2),encoding='utf-8')
    from src.testing.robustness.models import RunConfig
    tasks=[]
    for shard in range(args.workers):
        config=RunConfig(profile='stress',storage='memory',output=root,run_id=f'shard-{shard:02d}',
                         shard=shard,shards=args.workers,max_seconds=86400)
        tasks.append((config.model_dump(),args.start,args.stop,args.seed))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(worker,t) for t in tasks]):
            summary=future.result(); print(json.dumps({'directory':summary['directory'],'counts':summary['counts']}),flush=True)
    # Keep aggregation streaming: do not hold a second copy of all case results.
    with (root/'results.jsonl').open('x',encoding='utf-8') as stream:
        for shard in range(args.workers):
            for line in (root/f'shard-{shard:02d}'/'results.jsonl').open(encoding='utf-8'):
                record=json.loads(line)
                record['evidence']=f'shard-{shard:02d}/cases/{record["id"]}/trace.json.gz'
                stream.write(json.dumps(record,ensure_ascii=False)+'\n')
    from src.testing.robustness.reporting import summarize
    summary=summarize(root)
    print(json.dumps({'total':summary['total'],'counts':summary['counts']}),flush=True)
    return 1 if any(summary['counts'].get(k,0) for k in ('FAIL','ERROR')) else 2 if any(summary['counts'].get(k,0) for k in ('BLOCKED','NOT_RUN')) else 0


if __name__=='__main__':
    raise SystemExit(main())
