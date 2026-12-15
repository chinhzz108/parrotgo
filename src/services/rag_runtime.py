"""Single-owner FAQ snapshots with eager warmup and atomic publication."""
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path

from src.config import settings
from src.db.chroma_client import ChromaFAQClient
from src.services.embedding_adapter import EmbeddingAdapter

logger = logging.getLogger(__name__)


def revision_of(content):
    return hashlib.sha256(content).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temp.open('w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
        if os.name != 'nt':
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        temp.unlink(missing_ok=True)


class RagRuntime:
    def __init__(self, source=None, data_dir=None, embedding=None):
        self.source = Path(source or settings.RAG_SOURCE_PATH)
        self.data_dir = Path(data_dir or settings.CHROMA_DATA_DIR)
        self.embedding = embedding or EmbeddingAdapter()
        self.lock = threading.RLock()
        self.build_lock = threading.Lock()
        self.active = None
        self.previous = None
        self.revision = None
        self.candidate = None
        self.failed = None
        self.retry_at = 0
        self.reload_state = 'starting'
        self.error = None
        self.references = {}
        self.retired = []
        self.timings = {}

    @property
    def manifest_path(self):
        return self.data_dir / 'rag-active.json'

    def client(self, name):
        client = ChromaFAQClient(str(self.data_dir), name, self.embedding)
        client._service_owner = True
        return client

    def warm(self, client):
        started = time.perf_counter()
        collection = client._get_collection()
        opened = time.perf_counter()
        if hasattr(self.embedding, 'warmup'):
            self.embedding.warmup()
        initialized = time.perf_counter()
        vectors = self.embedding.embed_texts(['Quy định đặt xe'])
        embedded = time.perf_counter()
        if collection.count():
            collection.query(query_embeddings=vectors, n_results=1, include=['distances'])
        self.timings = dict(open_seconds=opened-started, model_seconds=initialized-opened,
                            embedding_seconds=embedded-initialized,
                            query_seconds=time.perf_counter()-embedded)

    def start(self):
        if not settings.RAG_ENABLED:
            self.reload_state = 'disabled'
            return
        if self.manifest_path.exists():
            manifest = json.loads(self.manifest_path.read_text(encoding='utf-8'))
            if manifest['embedding'] != self.embedding.get_manifest():
                raise ValueError('Active RAG embedding manifest mismatch')
            self.active = self.client(manifest['active'])
            # Never silently create an empty collection for a damaged manifest.
            self.active._get_client().get_collection(manifest['active'])
            self.warm(self.active)
            self.revision = manifest['revision']
            if manifest.get('previous'):
                self.previous = self.client(manifest['previous'])
            self.reload_state = 'ready'
        # A good persisted snapshot remains usable if the source is temporarily invalid.
        self.poll(force=True)
        if self.active is None:
            raise RuntimeError('No valid RAG snapshot: ' + str(self.error))
        # Recover orphan builds left by a process crash, without touching legacy data.
        for collection in self.active._get_client().list_collections():
            if collection.name.startswith('parrotgo_faq_') and collection.name not in {
                self.active.collection_name, self.previous.collection_name if self.previous else None
            }:
                self.retired.append(self.client(collection.name))
        self.cleanup()

    def status(self):
        with self.lock:
            return dict(ready=self.active is not None or not settings.RAG_ENABLED,
                        revision=self.revision, reload_state=self.reload_state,
                        error_type=self.error, failed_revision=self.failed, timings=self.timings)

    def poll(self, force=False):
        if not settings.RAG_ENABLED:
            return
        with self.build_lock:
            self.cleanup()
            try:
                content = self.source.read_bytes()
                revision = revision_of(content)
                if revision == self.revision:
                    self.reload_state, self.error = 'ready', None
                    return
                if revision == self.failed and not force and time.monotonic() < self.retry_at:
                    return
                if not force and revision != self.candidate:
                    self.candidate = revision
                    self.reload_state = 'pending'
                    return
                chunks = json.loads(content.decode('utf-8-sig'))
                candidate = self.client('parrotgo_faq_' + revision[:24] + '_' + uuid.uuid4().hex[:8])
                candidate.validate_chunks(chunks)
                if not chunks:
                    raise ValueError('Empty FAQ source is not publishable')
                self.reload_state = 'building'
                # Eager model loading is measured separately from ingestion.
                self.warm(candidate)
                initial_timings = dict(self.timings)
                built = time.perf_counter()
                candidate.upsert_faq_policies(chunks)
                self.warm(candidate)
                self.timings = {**initial_timings, 'build_seconds': time.perf_counter()-built,
                                'warm_query_seconds': self.timings['query_seconds']}
                if self.source.read_bytes() != content:
                    self.retired.append(candidate)
                    self.candidate = None
                    self.reload_state = 'pending'
                    self.cleanup()
                    return
                with self.lock:
                    old = self.active
                    atomic_json(self.manifest_path, dict(
                        active=candidate.collection_name, revision=revision,
                        previous=old.collection_name if old else None,
                        embedding=self.embedding.get_manifest()))
                    if self.previous:
                        self.retired.append(self.previous)
                    self.previous, self.active, self.revision = old, candidate, revision
                    self.reload_state, self.error, self.failed = 'ready', None, None
                self.cleanup()
                logger.info('RAG revision ready: %s timings=%s', revision, self.timings)
            except Exception as error:
                candidate = locals().get('candidate')
                if candidate is not None and candidate._collection is not None and candidate is not self.active:
                    self.retired.append(candidate)
                self.reload_state, self.error = 'error', type(error).__name__
                self.failed = locals().get('revision')
                self.retry_at = time.monotonic() + 30
                logger.warning('RAG reload rejected: %s', type(error).__name__)

    def cleanup(self):
        with self.lock:
            for client in list(self.retired):
                if client not in (self.active, self.previous) and not self.references.get(client.collection_name):
                    try:
                        client._get_client().delete_collection(client.collection_name)
                        self.retired.remove(client)
                    except Exception as error:
                        logger.warning('RAG retired collection cleanup failed: %s', type(error).__name__)

    def search(self, **kwargs):
        with self.lock:
            client, revision = self.active, self.revision
            if client is None:
                raise RuntimeError('RAG is not ready')
            name = client.collection_name
            self.references[name] = self.references.get(name, 0) + 1
        try:
            result = client.search_faq_policy(**kwargs)
            result['metadata'] = {**result.get('metadata', {}), 'rag_revision': revision}
            return result
        finally:
            with self.lock:
                self.references[name] -= 1
            self.cleanup()
