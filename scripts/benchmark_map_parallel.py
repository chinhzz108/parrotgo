"""Offline scheduling benchmark; simulated I/O, never evidence of provider latency."""

import argparse
import json
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import settings
from src.services.map_execution import ordered_map


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=12)
    args = parser.parse_args()
    slots = threading.BoundedSemaphore(3)
    def provider(item):
        with slots:
            time.sleep(.03)
        return item
    results = {'kind':'offline_simulated_io', 'delay_ms':30, 'provider_request_limit':3, 'measurements':[]}
    for load in (1, 4):
        for parallel in (False, True):
            settings.MAP_PARALLEL_ENABLED = parallel
            def session(_):
                start = time.perf_counter()
                assert ordered_map(provider, range(3)) == [0,1,2]
                return (time.perf_counter() - start) * 1000
            durations=[]
            with ThreadPoolExecutor(max_workers=load) as pool:
                for _ in range(args.samples):
                    durations.extend(pool.map(session,range(load)))
            durations.sort()
            results['measurements'].append({'load':load,'parallel':parallel,'n':len(durations),
                                           'p50_ms':round(statistics.median(durations),2),
                                           'p95_ms':round(durations[max(0,(95*len(durations)+99)//100-1)],2)})
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(results))


if __name__ == '__main__':
    main()
