"""Offline comparison; simulated provider/connection delays, no network calls."""

import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import settings
from src.services.llm_extractor import run_llm_extractor
from src.services.provider_clients import close_clients


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', default='c24e994')
    parser.add_argument('--samples', type=int, default=12)
    parser.add_argument('--provider-delay-ms', type=float, default=80)
    parser.add_argument('--connection-delay-ms', type=float, default=20)
    args = parser.parse_args()
    if args.samples < 1 or min(args.provider_delay_ms, args.connection_delay_ms) < 0:
        parser.error('samples must be positive and delays nonnegative')
    source = subprocess.run(['git', 'show', f'{args.baseline}:src/services/llm_extractor.py'], check=True, capture_output=True, encoding='utf-8').stdout
    baseline = {'__name__': 'baseline_extractor'}
    exec(compile(source, 'baseline_extractor', 'exec'), baseline)
    phrases = ['4 chỗ', '7 chỗ', 'đi ngay', 'hai người', '2 người', 'xe máy']
    output = {'kind': 'offline_simulation', 'baseline_commit': args.baseline,
              'provider_delay_ms': args.provider_delay_ms, 'connection_delay_ms': args.connection_delay_ms}

    for name, extractor in [('baseline', baseline['run_llm_extractor']), ('optimized', run_llm_extractor)]:
        counts = {'requests': 0, 'clients': 0}
        class Client:
            def __init__(self, **kwargs):
                counts['clients'] += 1
                time.sleep(args.connection_delay_ms / 1000)
                self.chat = SimpleNamespace(completions=self)
            def create(self, **kwargs):
                counts['requests'] += 1
                time.sleep(args.provider_delay_ms / 1000)
                from src.services.llm_extractor import mock_extract
                result = mock_extract({'user_text': kwargs['messages'][-1]['content']})
                return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(result)))])
            def close(self):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.close()

        times = []
        close_clients()
        with patch.object(settings, 'LLM_MODE', 'groq'), patch.object(settings, 'GROQ_API_KEY', 'benchmark-key'), patch.object(settings, 'LLM_FAST_PATH_ENABLED', True), patch('openai.OpenAI', Client):
            for index in range(args.samples):
                start = time.perf_counter()
                result = extractor({'user_text': phrases[index % len(phrases)]})
                times.append((time.perf_counter() - start) * 1000)
                assert result['extracted_slots'], 'simple booking data was lost'
        ordered = sorted(times)
        output[name] = {**counts, 'samples': len(times), 'p50_ms': round(statistics.median(times), 2),
                        'p95_ms': round(ordered[max(0, (95 * len(times) + 99) // 100 - 1)], 2)}
        close_clients()
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
