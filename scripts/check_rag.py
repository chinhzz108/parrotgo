"""Inspect local FAQ ingestion and retrieval without printing credentials."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from src.config import settings
from src.db.chroma_client import chroma_faq_client as client
from src.services.qa_dispatcher import dispatch_questions


def main():
    chunks = json.loads(Path("data/seed_data/policy_faqs.json").read_text(encoding="utf-8"))
    collection = client._get_collection()
    records = collection.get(include=["metadatas", "documents"])
    indexed = {m.get("faq_id", i) for i, m in zip(records["ids"], records["metadatas"])}
    print(json.dumps({
        "rag_enabled": settings.RAG_ENABLED,
        "chroma_dir": client.data_dir,
        "embedding": client.embedding.get_manifest(),
        "json_chunks": len(chunks),
        "vector_records": collection.count(),
        "missing_faq_ids": sorted({c["id"] for c in chunks} - indexed),
        "extra_faq_ids": sorted(indexed - {c["id"] for c in chunks}),
        "metadata_mismatches": sorted({
            chunk["id"] for chunk in chunks
            for meta in records["metadatas"]
            if meta.get("faq_id") == chunk["id"] and meta.get("approved")
            and any(meta.get(k) != v for k, v in chunk["metadata"].items())
        }),
    }, ensure_ascii=False, indent=2))
    for query in [
        "Có những loại xe nào?", "Giá cước thế nào?", "Giá cước bao nhiêu mỗi km?",
        "Giá cước xe 4 chỗ tính thế nào?", "Giá cước là bao nhiêu?", "Giá cước",
        "Một km bao nhiêu tiền?", "Xe 7 chỗ bao nhiêu tiền một km?",
        "Có được hút thuốc không?", "Hút thuốc trên xe được không?",
        "Giá cước loại xe 4 chỗ là bao nhiêu?", "Có xe 16 chỗ không?",
    ]:
        print(json.dumps({"query": query, "result": dispatch_questions(query, {})}, ensure_ascii=False))


if __name__ == "__main__":
    main()
