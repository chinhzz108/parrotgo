"""Internal RAG transport; never fall back to a stale local index."""
import httpx

from src.config import settings
from src.db.chroma_client import FALLBACK_NO_MATCH
from src.services.provider_clients import provider_client
from src.services.deadline import remaining


def _request(method, path, **kwargs):
    base = settings.RAG_SERVICE_URL.rstrip('/')
    with provider_client('rag', (base,), httpx.Client) as client:
        return getattr(client, method)(base + path, timeout=remaining(settings.RAG_REQUEST_TIMEOUT_SECONDS), **kwargs)


def require_ready():
    if settings.RAG_ENABLED and settings.RAG_SERVICE_URL:
        response = _request('get', '/ready')
        response.raise_for_status()
        if response.json().get('ready') is not True:
            raise RuntimeError('RAG service is not ready')


def search_remote(query, vehicle_type, high_threshold, low_threshold, strict_vehicle):
    try:
        response = _request('post', '/search',
            json=dict(query=query, vehicle_type=vehicle_type, high_threshold=high_threshold,
                      low_threshold=low_threshold, strict_vehicle=strict_vehicle),
        )
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict) or not isinstance(result.get('success'), bool) or not isinstance(result.get('answer_text'), str):
            raise ValueError('Invalid RAG response')
        return result
    except (httpx.HTTPError, ValueError, TimeoutError) as error:
        return {**FALLBACK_NO_MATCH, 'source': 'rag_service_error',
                'metadata': {'error_type': type(error).__name__}}
