"""Verify disjoint executed ranges and re-evaluate recorded state assertions.

Original journals and traces are never changed. This is assertion re-evaluation
of recorded real core execution, not a claim that the bot was executed again.
"""
import argparse
import collections
import gzip
import hashlib
import json
import os
import tarfile
from pathlib import PurePosixPath
from pathlib import Path
import sys

# Direct script execution must find the repository package without pip edits.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local',type=Path,required=True)
    parser.add_argument('--remote',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--cutoff',type=int,default=50000)
    parser.add_argument('--count',type=int,default=100000)
    parser.add_argument('--seed',type=int,default=20261016)
    args=parser.parse_args()
    from src.testing.robustness.corpus import variants
    from src.testing.robustness.reassessment import reassess
    records,origins={},{}
    archived={}
    if args.remote.is_file():
        journals={}
        with tarfile.open(args.remote,'r|gz') as archive:
            for member in archive:
                path=PurePosixPath(member.name)
                if path.is_absolute() or '..' in path.parts or member.issym() or member.islnk():
                    raise ValueError('Unsafe archive member')
                if not member.isfile(): continue
                if path.name=='results.jsonl' and len(path.parts)==3 and path.parts[1].startswith('shard-'):
                    for line in archive.extractfile(member):
                        record=json.loads(line)
                        ordinal=int(record['id'].split('_')[1])
                        if args.cutoff<=ordinal<args.count:
                            if ordinal in journals: raise ValueError('Duplicate archived journal ordinal')
                            journals[ordinal]=record
                elif path.name=='trace.json.gz' and 'cases' in path.parts:
                    ordinal=int(path.parts[-2].split('_')[1])
                    if not args.cutoff<=ordinal<args.count: continue
                    if ordinal in archived: raise ValueError('Duplicate archived trace ordinal')
                    document=json.loads(gzip.decompress(archive.extractfile(member).read()))
                    original=document['result']
                    # A trace must describe exactly the input whose hash it claims.
                    from src.testing.robustness.models import Scenario
                    actual_hash=hashlib.sha256(Scenario.model_validate(document['scenario']).model_dump_json().encode()).hexdigest()
                    if actual_hash!=original['scenario_hash']: raise ValueError('Archived trace input hash mismatch')
                    archived[ordinal]=reassess(document)
                    origins[ordinal]=args.remote
                    archived[ordinal]['archive_member']=member.name
        if set(journals)!=set(archived): raise ValueError('Archive journals and traces differ')
        for ordinal,record in journals.items():
            if any(record[k]!=archived[ordinal][k] for k in ('id','scenario_hash')) or record['status']!=archived[ordinal]['original_status']:
                raise ValueError('Archive journal/trace mismatch')
            records[ordinal]=record
        print(f'Verified {len(archived)} archived executions',flush=True)
    for root,lower,upper in [(args.local,0,args.cutoff),(args.remote,args.cutoff,args.count)]:
        if root.is_file(): continue
        for journal in sorted(root.glob('shard-*/results.jsonl')):
            for line in journal.open(encoding='utf-8'):
                record=json.loads(line)
                ordinal=int(record['id'].split('_')[1])
                if not lower<=ordinal<upper: continue
                if ordinal in records: raise ValueError('Duplicate ordinal in selected ranges')
                records[ordinal]=record
                origins[ordinal]=journal.parent/'cases'/record['id']/'trace.json.gz'
    missing=sorted(set(range(args.count))-records.keys())
    if missing: raise ValueError(f'{len(missing)} missing cases; first ordinal {missing[0]}')
    args.output.mkdir(parents=True,exist_ok=False)
    original_counts=collections.Counter(r['status'] for r in records.values())
    corrections=[]
    with (args.output/'results.jsonl').open('x',encoding='utf-8') as stream:
        for ordinal,scenario in enumerate(variants(args.seed,args.count)):
            record=records[ordinal]
            if record['id']!=scenario.id: raise ValueError(f'Corpus ID mismatch at {ordinal}')
            if hashlib.sha256(scenario.model_dump_json().encode()).hexdigest()!=record['scenario_hash']:
                raise ValueError(f'Corpus input hash mismatch at {ordinal}')
            path=origins[ordinal]
            if not path.is_file(): raise ValueError('Missing original trace: '+str(path))
            original_status=record['status']
            if ordinal in archived:
                record=archived[ordinal]
            else:
                with gzip.open(path,'rt',encoding='utf-8') as source: document=json.load(source)
                record=reassess(document)
            if record['status']!=original_status:
                corrections.append({'id':record['id'],'from':original_status,'to':record['status']})
            record['evidence']=os.path.relpath(path,args.output).replace('\\','/')
            if ordinal in archived: record['evidence']+='#'+record['archive_member']
            stream.write(json.dumps(record,ensure_ascii=False)+'\n')
            if (ordinal+1)%10000==0: print(f'Validated {ordinal+1} corpus IDs and hashes',flush=True)
    manifest={'evidence_scope':'actual_core_execution_with_recorded_state_reassessment',
              'original_runs':[str(args.local),str(args.remote)],'original_counts':dict(original_counts),
              'cases':args.count,'cutoff':args.cutoff,'seed':args.seed,
              'correction':'Fold raw/source only for declared diacritic_loss; require two-turn progress and verify the intended prelude context. Original core execution evidence and original failures are retained.',
              'corrections':corrections,
              'oracle_sha256':hashlib.sha256((Path(__file__).resolve().parents[1]/'src/testing/robustness/oracle.py').read_bytes()).hexdigest()}
    (args.output/'reassessment.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    from src.testing.robustness.reporting import summarize
    summary=summarize(args.output)
    print(json.dumps({'total':summary['total'],'counts':summary['counts'],'source_check_corrections':len(corrections)}))


if __name__=='__main__': main()
