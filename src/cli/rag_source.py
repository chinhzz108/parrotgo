"""Offline migration and atomic updates of the operator-owned FAQ source."""
import argparse
import json
import time
import os
from contextlib import contextmanager
from pathlib import Path

import httpx

from src.config import settings
from src.db.chroma_client import ChromaFAQClient
from src.services.rag_runtime import atomic_json, revision_of


def export_policies(collection):
    records = collection.get(include=['documents', 'metadatas'])
    groups = {}
    for record_id, document, metadata in zip(records['ids'], records['documents'], records['metadatas']):
        metadata = dict(metadata or {})
        faq_id = metadata.get('faq_id') or record_id.split('::q:')[0]
        groups.setdefault(faq_id, []).append((record_id, document, metadata))
    chunks = []
    for faq_id, variants in groups.items():
        base = next((item for item in variants if item[0] == faq_id), variants[0])
        metadata = dict(base[2])
        keywords = json.loads(str(metadata.pop('keywords', '[]')))
        excluded = json.loads(str(metadata.pop('excluded_keywords', '[]')))
        metadata.pop('faq_id', None)
        metadata.pop('question', None)
        questions = [document for _, document, variant in variants if document != base[1]
                     and variant.get('approved') == metadata.get('approved')
                     and variant.get('canonical_answer') == metadata.get('canonical_answer')]
        chunks.append(dict(id=faq_id, document=base[1], questions=list(dict.fromkeys(questions)),
                           keywords=keywords, excluded_keywords=excluded, metadata=metadata))
    return chunks


def migrate_source(source, seed, data_dir):
    """Run only with all old Chroma readers/writers stopped and a backup taken."""
    source = Path(source)
    if source.exists():
        raise ValueError('Source already exists; refusing to overwrite operator file')
    client = ChromaFAQClient(data_dir)
    # This explicit offline command is the only migration access in service mode.
    client._service_owner = True
    try:
        collection = client._get_client().get_collection('parrotgo_faq')
    except Exception as error:
        from chromadb.errors import NotFoundError
        if not isinstance(error, NotFoundError):
            raise
        stored = []
    else:
        stored = export_policies(collection)
    merged = {chunk['id']: chunk for chunk in json.loads(Path(seed).read_text(encoding='utf-8-sig'))}
    merged.update({chunk['id']: chunk for chunk in stored})
    chunks = list(merged.values())
    client.validate_chunks(chunks)
    if not chunks:
        raise ValueError('Empty source')
    atomic_json(source, chunks)
    return len(chunks)


@contextmanager
def source_lock(path):
    """Serialize CLI writers without locking the file being replaced."""
    with Path(str(path) + '.lock').open('a+b') as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        deadline = time.monotonic() + 10
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('FAQ source writer lock busy')
                time.sleep(.1)
        try:
            yield
        finally:
            if os.name == 'nt':
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def upsert_source(chunks):
    """Merge under a cross-process lock, atomically write, then await publication."""
    path = Path(settings.RAG_SOURCE_PATH)
    ChromaFAQClient().validate_chunks(chunks)
    path.parent.mkdir(parents=True, exist_ok=True)
    with source_lock(path):
        current = json.loads(path.read_text(encoding='utf-8-sig'))
        ChromaFAQClient().validate_chunks(current)
        merged = {chunk['id']: chunk for chunk in current}
        merged.update({chunk['id']: chunk for chunk in chunks})
        atomic_json(path, list(merged.values()))
        revision = revision_of(path.read_bytes())
    deadline = time.monotonic() + max(60, settings.RAG_REQUEST_TIMEOUT_SECONDS)
    while time.monotonic() < deadline:
        response = httpx.get(settings.RAG_SERVICE_URL.rstrip('/') + '/ready',
                            timeout=settings.RAG_REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        status = response.json()
        if status.get('revision') == revision and status.get('ready'):
            return len(chunks)
        if revision_of(path.read_bytes()) != revision:
            raise RuntimeError('FAQ source superseded before publication confirmation')
        if status.get('reload_state') == 'error' and status.get('failed_revision') == revision:
            raise RuntimeError('RAG rejected source: ' + str(status.get('error_type')))
        time.sleep(settings.RAG_RELOAD_INTERVAL_SECONDS)
    raise TimeoutError('Source saved; RAG revision not confirmed ready within 60 seconds')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default=settings.RAG_SOURCE_PATH)
    parser.add_argument('--seed', default='/opt/parrotgo/policy_faqs.json')
    parser.add_argument('--data-dir', default=settings.CHROMA_DATA_DIR)
    args = parser.parse_args()
    print('Migrated FAQ source:', migrate_source(args.source, args.seed, args.data_dir))


if __name__ == '__main__':
    main()
