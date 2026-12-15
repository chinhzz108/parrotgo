"""Reassess a completed run from immutable evidence, without any provider calls."""
import argparse
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

# Direct script execution must find the repository package without pip edits.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    from src.testing.robustness.reassessment import reassess,VERSION
    from src.testing.robustness.reporting import summarize
    args.output.mkdir(parents=True,exist_ok=False)
    counts=collections.Counter()
    changes=[]
    journal=args.run/'results.jsonl'
    with (args.output/'results.jsonl').open('x',encoding='utf-8') as target:
        for line in journal.open(encoding='utf-8'):
            row=json.loads(line); counts[row['status']]+=1
            if row['status']=='NOT_RUN':
                updated=row
            else:
                path=args.run/'cases'/row['id']/'trace.json.gz'
                with gzip.open(path,'rt',encoding='utf-8') as source: document=json.load(source)
                updated=reassess(document)
                updated['evidence']=os.path.relpath(path,args.output).replace('\\','/')
                if updated['status']!=row['status']: changes.append({'id':row['id'],'from':row['status'],'to':updated['status']})
            target.write(json.dumps(updated,ensure_ascii=False)+'\n')
    summary=summarize(args.output)
    manifest={'grading_version':VERSION,'scope':'recorded_state_reassessment_not_new_execution',
              'source_run':str(args.run),'source_journal_sha256':hashlib.sha256(journal.read_bytes()).hexdigest(),
              'original_counts':dict(counts),'reviewed_counts':summary['counts'],'changes':changes}
    (args.output/'reassessment.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'original':dict(counts),'reviewed':summary['counts'],'changes':len(changes)}))


if __name__=='__main__':main()
