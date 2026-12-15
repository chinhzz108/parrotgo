"""Regression checks for missing smoking data and common fare questions."""

import json

import pytest

from scripts.ingest_rag_policies import build_all_rag_chunks
from src.config import settings
from src.db.chroma_client import ChromaFAQClient
from src.services import qa_dispatcher


@pytest.fixture(scope="module")
def faq_client(tmp_path_factory):
    client = ChromaFAQClient(data_dir=str(tmp_path_factory.mktemp("rag")))
    client.upsert_faq_policies(build_all_rag_chunks())
    return client


def test_explicit_fare_upgrade_restores_scoped_answers_without_overwriting_other_policy(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from src.cli import data
    client = ChromaFAQClient(data_dir=str(tmp_path / 'fare-upgrade'))
    seed = json.loads(__import__('pathlib').Path('data/seed_data/policy_faqs.json').read_text(encoding='utf-8'))
    fare = next(chunk for chunk in seed if chunk['id'] == 'faq_fares_and_pricing')
    legacy = json.loads(json.dumps(fare))
    legacy['metadata']['version'] = 'v2'
    legacy['metadata'].pop('answer_oto_4_cho')
    legacy['metadata'].pop('answer_oto_7_cho')
    unrelated = {'id': 'operator-custom', 'document': 'Operator custom policy', 'metadata': {
        'canonical_answer': 'Keep this operator policy', 'approved': True, 'source': 'operator', 'version': 'custom'}}
    client.upsert_faq_policies([legacy, unrelated])
    monkeypatch.setattr(settings, 'RAG_ENABLED', True)
    assert not client.search_faq_policy('Xe 4 chỗ giá bao nhiêu?', vehicle_type='oto_4_cho', strict_vehicle=True)['success']
    assert client.policy_drift([fare]) == ['faq_fares_and_pricing']
    monkeypatch.setattr(data, 'chroma_faq_client', client)
    data.cmd_upsert_faq(SimpleNamespace(input='data/seed_data/policy_faqs.json', only_id=['faq_fares_and_pricing']))
    assert client.policy_drift([fare]) == []
    for vehicle, query, expected, excluded in [
        ('oto_4_cho', 'Xe 4 chỗ giá bao nhiêu?', '18.000', '24.000'),
        ('oto_7_cho', 'Xe 7 chỗ giá bao nhiêu?', '24.000', '18.000'),
    ]:
        result = client.search_faq_policy(query, vehicle_type=vehicle, strict_vehicle=True)
        assert result['success'], result
        assert expected in result['answer_text'] and excluded not in result['answer_text']
    stored = client._get_collection().get(ids=['operator-custom'], include=['metadatas'])
    assert stored['metadatas'][0]['canonical_answer'] == 'Keep this operator policy'


@pytest.mark.parametrize("query, expected", [
    ("Giá cước", "faq_fares_and_pricing"),
    ("Giá cước bao nhiêu mỗi km?", "faq_fares_and_pricing"),
    ("Giá cước loại xe này thế nào?", "faq_fares_and_pricing"),
    ("Xe 7 chỗ bao nhiêu tiền một km?", "faq_fares_and_pricing"),
    ("Có được hút thuốc không?", "faq_smoking_policy"),
    ("Hút thuốc trên xe được không?", "faq_smoking_policy"),
    ("Có những loại xe nào?", "faq_supported_vehicles"),
])
def test_ingested_questions_retrieve_the_right_policy(faq_client, monkeypatch, query, expected):
    monkeypatch.setattr(settings, "RAG_ENABLED", True)
    monkeypatch.setattr(qa_dispatcher, "chroma_faq_client", faq_client)
    result = qa_dispatcher.dispatch_questions(query, {"vehicle_type": {"value": "oto_4_cho"}})
    assert result["success"], result
    assert result["metadata"]["chunk_id"] == expected
    if expected == "faq_smoking_policy":
        assert "không được hút thuốc" in result["answer_text"]
        assert result["source"] == "rag.md#RULE-04"


def test_vehicle_seats_do_not_match_dog_keyword():
    chunk = next(c for c in build_all_rag_chunks() if c["id"] == "faq_pet_policy")
    metadata = {"keywords": json.dumps(chunk["keywords"]), "excluded_keywords": "[]"}
    assert not ChromaFAQClient._matches_topic("Có xe 16 chỗ không?", metadata)
    assert ChromaFAQClient._matches_topic("Có chở chó không?", metadata)
    assert ChromaFAQClient._matches_topic("Mang thu cung len xe duoc khong?", metadata)


def test_vehicle_state_inspection_still_works():
    result = qa_dispatcher.inspect_session_state("Tôi đang chọn loại xe gì?", {"vehicle_type": {"value": "oto_4_cho"}})
    assert result and result["category"] == "session_state"


@pytest.mark.parametrize("query,vehicle,other,price", [
    ("Xe 4 chỗ giá bao nhiêu mỗi km?", "oto_4_cho", "7 chỗ", "18.000"),
    ("Xe 7 chỗ bao nhiêu tiền một km?", "oto_7_cho", "4 chỗ", "24.000"),
])
def test_single_vehicle_fares_use_approved_scoped_answers(faq_client, monkeypatch, query, vehicle, other, price):
    monkeypatch.setattr(settings, "RAG_ENABLED", True)
    monkeypatch.setattr(qa_dispatcher, "chroma_faq_client", faq_client)
    result = qa_dispatcher.dispatch_questions(query, {"vehicle_type": {"value": "oto_7_cho" if vehicle == "oto_4_cho" else "oto_4_cho"}})
    assert result["success"], result
    assert price in result["answer_text"]
    assert other not in result["answer_text"]
    assert result["metadata"]["answered_vehicles"] == [vehicle]


def test_scoped_luggage_answer_does_not_recommend_another_vehicle(faq_client, monkeypatch):
    monkeypatch.setattr(settings, "RAG_ENABLED", True)
    result = faq_client.search_faq_policy("Mang nhiều hành lý có được không?", vehicle_type="oto_4_cho", strict_vehicle=True)
    assert result["success"], result
    assert "hành lý cá nhân" in result["answer_text"]
    assert "7 chỗ" not in result["answer_text"]


def test_conversation_answers_fares_and_smoking_without_changing_booking(faq_client, tmp_path, monkeypatch):
    from src.cli.runner import SessionRunner

    monkeypatch.setattr(settings, "RAG_ENABLED", True)
    monkeypatch.setattr(settings, "LLM_MODE", "mock")
    monkeypatch.setattr(qa_dispatcher, "chroma_faq_client", faq_client)
    runner = SessionRunner("0900000000", "RAG regression", db_path=str(tmp_path / "booking.db"))
    for query, expected in [
        ("Có những loại xe nào?", "faq_supported_vehicles"),
        ("Giá cước bao nhiêu mỗi km?", "faq_fares_and_pricing"),
        ("Có được hút thuốc không?", "faq_smoking_policy"),
    ]:
        reply = runner.handle_turn(query)
        state = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
        qa = state["qa_response"]
        assert qa["success"], qa
        assert qa["metadata"]["chunk_id"] == expected
        assert qa["answer_text"] in reply
        assert not state["booking_slots"]["vehicle_type"].get("value")
