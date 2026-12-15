"""Offline ONNX warmup/first-query evidence in a new isolated .tmp directory."""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import settings
from src.services.rag_runtime import RagRuntime, atomic_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', required=True)
    parser.add_argument('--source', default='data/seed_data/policy_faqs.json')
    args = parser.parse_args()
    work = Path(args.work_dir).resolve()
    if not work.is_relative_to((Path.cwd() / '.tmp').resolve()):
        raise ValueError('Benchmark directory must be inside .tmp')
    if work.exists():
        raise ValueError('Use a new benchmark directory; no old evidence is removed')
    if settings.EMBEDDING_PROVIDER != 'onnx':
        raise ValueError('This offline benchmark requires the configured ONNX provider')
    import os
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
    cache = Path(os.getenv('RAG_ONNX_CACHE_PATH', str(ONNXMiniLM_L6_V2.DOWNLOAD_PATH))) / 'onnx'
    required = ('model.onnx', 'tokenizer.json', 'config.json', 'special_tokens_map.json', 'tokenizer_config.json', 'vocab.txt')
    if not all((cache / name).is_file() for name in required):
        raise RuntimeError('Cached ONNX model missing; benchmark will not download it')
    settings.RAG_ENABLED = True
    source = work / 'source.json'
    atomic_json(source, json.loads(Path(args.source).read_text(encoding='utf-8-sig')))
    runtime = RagRuntime(source, work / 'chroma')
    started = time.perf_counter()
    runtime.start()
    total = time.perf_counter() - started
    searches = []
    for _ in range(3):
        started = time.perf_counter()
        answer = runtime.search(query='Giá cước bao nhiêu mỗi km?')
        searches.append(dict(seconds=time.perf_counter()-started, success=answer['success'],
                             chunk_id=answer.get('metadata', {}).get('chunk_id')))
    result = dict(startup_seconds=total, stages=runtime.timings, queries=searches,
                  first_query_within_one_second=searches[0]['seconds'] <= 1)
    atomic_json(work / 'result.json', result)
    print(json.dumps(result, indent=2))
    if not result['first_query_within_one_second'] or not all(item['success'] for item in searches):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
