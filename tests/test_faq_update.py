"""Explicit policy refresh must not overwrite unrelated operator policies."""
from types import SimpleNamespace
from unittest.mock import Mock

from src.cli import data
from src.db.chroma_client import ChromaFAQClient


def chunk(identifier='fare'):
    return {'id': identifier, 'document': 'Price', 'questions': [], 'metadata': {
        'canonical_answer': 'Fare', 'version': 'v3', 'approved': True,
        'source': 'seed', 'answer_oto_4_cho': 'Four seats'}}


def test_policy_drift_detects_missing_vehicle_answer_and_version():
    client = ChromaFAQClient(embedding=Mock())
    client._collection = Mock()
    client._collection.get.return_value = {'ids': ['fare'], 'metadatas': [
        {'canonical_answer': 'Fare', 'version': 'v2', 'approved': True}]}
    assert client.policy_drift([chunk()]) == ['fare']
    client._collection.get.return_value['metadatas'] = [chunk()['metadata']]
    assert client.policy_drift([chunk()]) == []


def test_selected_faq_refresh_preserves_unrelated_policies(monkeypatch):
    monkeypatch.setattr(data, 'load_json_file', lambda path: [chunk(), chunk('operator-policy')])
    client = Mock()
    monkeypatch.setattr(data, 'chroma_faq_client', client)
    data.cmd_upsert_faq(SimpleNamespace(input='fixture', only_id=['fare']))
    client.upsert_faq_policies.assert_called_once_with([chunk()])


def test_unknown_selected_id_cannot_update_all_policies(monkeypatch):
    import pytest
    monkeypatch.setattr(data, 'load_json_file', lambda path: [chunk()])
    client = Mock()
    monkeypatch.setattr(data, 'chroma_faq_client', client)
    with pytest.raises(SystemExit):
        data.cmd_upsert_faq(SimpleNamespace(input='fixture', only_id=['missing']))
    client.upsert_faq_policies.assert_not_called()


def test_bootstrap_reports_drift_without_overwriting_existing_store(tmp_path, monkeypatch, capsys):
    import json
    import sys
    from src.cli import bootstrap_faq
    from src.config import settings
    from src.db import chroma_client
    path = tmp_path / 'seed.json'
    path.write_text(json.dumps([chunk()]), encoding='utf-8')
    client = Mock()
    client._get_collection.return_value.count.return_value = 1
    client.policy_drift.return_value = ['fare']
    monkeypatch.setattr(settings, 'RAG_ENABLED', True)
    monkeypatch.setattr(chroma_client, 'chroma_faq_client', client)
    monkeypatch.setattr(sys, 'argv', ['bootstrap_faq', '--input', str(path)])
    bootstrap_faq.main()
    assert 'fare' in capsys.readouterr().out
    client.upsert_faq_policies.assert_not_called()
