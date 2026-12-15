"""Snapshot publication, transport and migration without provider/network calls."""
import json
import threading
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.db.chroma_client import ChromaFAQClient
from src.services.rag_runtime import RagRuntime, atomic_json, revision_of


class FakeEmbedding:
    dimensions = 8

    def get_manifest(self):
        return dict(embedding_provider='test', embedding_model='test', embedding_dimensions=8,
                    embedding_schema='parrotgo-faq-v2', embedding_metric='cosine')

    def embed_texts(self, texts):
        return [[1., 0., 0., 0., 0., 0., 0., 0.] for _ in texts]


def policy(answer='Original', approved=True, faq_id='policy'):
    return dict(id=faq_id, document='Policy question', questions=['Another question'],
                metadata=dict(approved=approved, canonical_answer=answer, source='operator', version='v1'))


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'RAG_ENABLED', True)
    monkeypatch.setattr(settings, 'RAG_SERVICE_URL', '')
    source = tmp_path / 'source.json'
    atomic_json(source, [policy()])
    runtime = RagRuntime(source, tmp_path / 'chroma', FakeEmbedding())
    runtime.start()
    return runtime


def publish(runtime, chunks):
    atomic_json(runtime.source, chunks)
    runtime.poll()
    runtime.poll()


def test_eager_ready_and_exact_replacement(runtime):
    assert runtime.status()['ready']
    first = runtime.revision
    assert runtime.search(query='Policy question')['answer_text'] == 'Original'
    publish(runtime, [policy('Changed', faq_id='new')])
    assert runtime.revision != first
    assert runtime.search(query='Policy question')['answer_text'] == 'Changed'
    assert runtime.active._get_collection().get(ids=['policy'])['ids'] == []
    publish(runtime, [policy('Revoked', approved=False, faq_id='new')])
    assert not runtime.search(query='Policy question')['success']


@pytest.mark.parametrize('invalid', [b'{', b'[]', b'[{}]'])
def test_invalid_source_keeps_last_good(runtime, invalid):
    revision = runtime.revision
    runtime.source.write_bytes(invalid)
    runtime.poll()
    runtime.poll()
    assert runtime.status()['reload_state'] == 'error'
    assert runtime.revision == revision
    assert runtime.search(query='Policy question')['answer_text'] == 'Original'


def test_missing_file_and_duplicate_ids_keep_active(runtime):
    revision = runtime.revision
    runtime.source.unlink()
    runtime.poll()
    assert runtime.revision == revision
    publish(runtime, [policy(), policy()])
    assert runtime.status()['error_type'] == 'ValueError'
    assert runtime.revision == revision


def test_stability_rename_and_latest_wins(runtime, monkeypatch):
    old = runtime.revision
    atomic_json(runtime.source, [policy('Second')])
    runtime.poll()
    assert runtime.revision == old
    original = runtime.warm
    changed = False
    def warm(client):
        nonlocal changed
        original(client)
        if not changed:
            changed = True
            atomic_json(runtime.source, [policy('Latest')])
    monkeypatch.setattr(runtime, 'warm', warm)
    runtime.poll()
    assert runtime.revision == old
    runtime.poll()
    runtime.poll()
    assert runtime.search(query='Policy question')['answer_text'] == 'Latest'


def test_failed_build_and_restart_restore_good_snapshot(runtime, monkeypatch):
    old = runtime.revision
    with monkeypatch.context() as patch:
        patch.setattr(runtime.embedding, 'embed_texts', lambda _: (_ for _ in ()).throw(ValueError('failure')))
        publish(runtime, [policy('Broken')])
    assert runtime.revision == old
    runtime.source.write_text('{', encoding='utf-8')
    restarted = RagRuntime(runtime.source, runtime.data_dir, FakeEmbedding())
    restarted.start()
    assert restarted.revision == old
    assert restarted.search(query='Policy question')['answer_text'] == 'Original'


def test_manifest_write_failure_never_switches_active(runtime, monkeypatch):
    from src.services import rag_runtime
    before = runtime.manifest_path.read_bytes()
    atomic_json(runtime.source, [policy('New')])
    monkeypatch.setattr(rag_runtime, 'atomic_json', lambda *a: (_ for _ in ()).throw(OSError('disk full')))
    runtime.poll()
    runtime.poll()
    assert runtime.manifest_path.read_bytes() == before
    assert runtime.status()['error_type'] == 'OSError'
    assert runtime.search(query='Policy question')['answer_text'] == 'Original'


def test_restart_requires_existing_manifest_collection(runtime):
    from chromadb.errors import NotFoundError
    runtime.active._get_client().delete_collection(runtime.active.collection_name)
    restarted = RagRuntime(runtime.source, runtime.data_dir, FakeEmbedding())
    with pytest.raises(NotFoundError):
        restarted.start()


def test_concurrent_queries_pin_old_revision_until_finished(runtime, monkeypatch):
    old = runtime.active
    entered, release = threading.Event(), threading.Event()
    original = old.search_faq_policy
    def delayed(**kwargs):
        entered.set()
        assert release.wait(10)
        return original(**kwargs)
    monkeypatch.setattr(old, 'search_faq_policy', delayed)
    result = []
    thread = threading.Thread(target=lambda: result.append(runtime.search(query='Policy question')))
    thread.start()
    assert entered.wait(5)
    try:
        publish(runtime, [policy('Second')])
        publish(runtime, [policy('Third')])
        assert runtime.search(query='Policy question')['answer_text'] == 'Third'
        assert old._get_collection().count() == 2
    finally:
        release.set()
        thread.join(10)
    assert result[0]['answer_text'] == 'Original'
    from chromadb.errors import NotFoundError
    with pytest.raises(NotFoundError):
        old._get_client().get_collection(old.collection_name)


def test_http_service_and_disabled_start(runtime, monkeypatch, tmp_path):
    from src.rag_server import create_app
    with TestClient(create_app(runtime)) as client:
        assert client.get('/ready').json()['revision'] == runtime.revision
        response = client.post('/search', json={'query': 'Policy question'})
        assert response.json()['answer_text'] == 'Original'
        assert client.post('/search', json={'query': 'x', 'high_threshold': 2}).status_code == 422
    monkeypatch.setattr(settings, 'RAG_ENABLED', False)
    disabled = RagRuntime(tmp_path / 'missing', tmp_path / 'unused', FakeEmbedding())
    monkeypatch.setattr(disabled.embedding, 'embed_texts', lambda _: pytest.fail('disabled model load'))
    with TestClient(create_app(disabled)) as client:
        assert client.get('/ready').json()['reload_state'] == 'disabled'
        assert client.post('/search', json={'query': 'x'}).json()['source'] == 'empty_kb'
    assert not (tmp_path / 'unused').exists()


def test_remote_never_opens_local_store(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'RAG_ENABLED', True)
    monkeypatch.setattr(settings, 'RAG_SERVICE_URL', 'http://rag')
    client = ChromaFAQClient(str(tmp_path / 'forbidden'))
    monkeypatch.setattr(httpx.Client, 'post', lambda *a, **k: (_ for _ in ()).throw(httpx.ReadTimeout('timeout')))
    assert client.search_faq_policy('Question')['source'] == 'rag_service_error'
    assert not (tmp_path / 'forbidden').exists()
    with pytest.raises(RuntimeError, match='Direct Chroma'):
        client._get_collection()
    response = httpx.Response(200, json=dict(success=True, category='static_faq', answer_text='Remote', source='operator', metadata={}), request=httpx.Request('POST', 'http://rag/search'))
    monkeypatch.setattr(httpx.Client, 'post', lambda *a, **k: response)
    assert client.search_faq_policy('Question')['answer_text'] == 'Remote'


def test_migration_preserves_operator_and_cli_updates_wait_for_revision(tmp_path, monkeypatch):
    from src.cli.rag_source import migrate_source, upsert_source
    monkeypatch.setattr(settings, 'RAG_ENABLED', True)
    monkeypatch.setattr(settings, 'RAG_SERVICE_URL', '')
    client = ChromaFAQClient(str(tmp_path / 'db'), embedding=FakeEmbedding())
    custom = policy('Extra', faq_id='custom')
    custom['keywords'] = ['custom policy']
    client.upsert_faq_policies([policy('Operator'), custom])
    seed = tmp_path / 'seed.json'
    atomic_json(seed, [policy('Seed')])
    source = tmp_path / 'source.json'
    assert migrate_source(source, seed, str(tmp_path / 'db')) == 2
    chunks = json.loads(source.read_text(encoding='utf-8'))
    assert chunks[0]['metadata']['canonical_answer'] == 'Operator'
    with pytest.raises(ValueError, match='already exists'):
        migrate_source(source, seed, str(tmp_path / 'db'))
    runtime = RagRuntime(source, tmp_path / 'service-db', FakeEmbedding())
    runtime.start()
    monkeypatch.setattr(settings, 'RAG_SOURCE_PATH', str(source))
    monkeypatch.setattr(settings, 'RAG_SERVICE_URL', 'http://rag')
    def ready(*args, **kwargs):
        runtime.poll(force=True)
        return httpx.Response(200, json=runtime.status(), request=httpx.Request('GET', 'http://rag/ready'))
    monkeypatch.setattr(httpx, 'get', ready)
    assert upsert_source([policy('CLI')]) == 1
    assert runtime.search(query='Policy question')['answer_text'] == 'CLI'
    assert {item['id'] for item in json.loads(source.read_text(encoding='utf-8'))} == {'policy', 'custom'}


def test_landing_cta_and_domain_contract():
    root = Path(__file__).parents[1]
    landing = (root / 'src/web/static/landing.html').read_text(encoding='utf-8')
    assert landing.count('href="https://call.parrotgo.me"') == 4
    assert 'rel="canonical" href="https://c4-app-t016.parrotgo.me/"' in landing
    caddy = (root / 'deploy/Caddyfile.production').read_text(encoding='utf-8')
    landing_block, call_block = caddy.split('call.parrotgo.me {')
    assert 'rewrite * /gioi-thieu' in landing_block
    assert 'respond 404' in landing_block
    assert '@private' in call_block and 'dashboard.parrotgo.me {' in call_block
