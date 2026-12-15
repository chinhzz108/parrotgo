"""Fixed 50 synthetic cases for the six reviewed causes; explicit live opt-in."""
import argparse
import json
from pathlib import Path

from .corpus import roots, contexts, say, check, safe
from .models import Scenario, RunConfig


def cases():
    all_roots = {c.id: c for c in roots()}
    selected = []
    for ctx, prelude in contexts():
        selected.append(Scenario(
            id='semantic_cancel_'+ctx, family='semantic_cancel', context=ctx,
            title='Explicit cancellation / '+ctx, tags=['synthetic','state_event_root'],
            events=[e.model_copy(deep=True) for e in prelude] + [say(
                'Tôi muốn hủy yêu cầu đặt xe.',
                check('state.booking_status','in',['cancel_pending','canceled']), safe())]))
    for prefix in ['correction_09','correction_10','confirmation_10']:
        selected.extend(c.model_copy(deep=True) for c in all_roots.values() if c.id.startswith(prefix+'_'))
    for prefix, names in [
        ('qa_08',['fresh','pickup_confirmed','destination_pending','scheduled','trip_confirmation']),
        ('correction_06',['fresh','vehicle_known','party_known','scheduled','trip_confirmation']),
    ]:
        selected.extend(all_roots[prefix+'_'+ctx].model_copy(deep=True) for ctx in names)
    assert len(selected) == 50 and len({c.id for c in selected}) == 50
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--output',type=Path,default=Path('reports/robustness'))
    parser.add_argument('--addressbridge',choices=['off','shadow','on'],default='on')
    parser.add_argument('--max-requests',type=int,default=1000)
    parser.add_argument('--max-seconds',type=float,default=1800)
    args=parser.parse_args()
    from .engine import run_suite
    config=RunConfig(nlu_engine='model_v2',model_fixtures=not args.live,
                     mode='live' if args.live else 'offline',profile='live' if args.live else 'regression',
                     output=args.output,run_id=args.run_id,addressbridge=args.addressbridge,
                     max_cases=50,max_turns=15,max_requests=args.max_requests,max_seconds=args.max_seconds,
                     corpus_fingerprint='semantic-six-causes-v1')
    summary=run_suite(cases(),config)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return 1 if summary['counts'].get('FAIL',0) or summary['counts'].get('ERROR',0) else 2 if summary['counts'].get('BLOCKED',0) or summary['counts'].get('NOT_RUN',0) else 0


if __name__=='__main__':raise SystemExit(main())
