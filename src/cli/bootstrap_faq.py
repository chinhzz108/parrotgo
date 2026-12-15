"""Prepare an empty persistent FAQ store before application containers start."""

import argparse
import json
from pathlib import Path

from src.config import settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/seed_data/policy_faqs.json")
    args = parser.parse_args()
    if not settings.RAG_ENABLED:
        print("RAG disabled; FAQ initialization skipped.")
        return

    from src.db.chroma_client import chroma_faq_client

    # Preserve existing operator-managed policies; updates are explicit.
    # Use the strict storage check: count() masks errors for online QA callers.
    # A broken store must block deployment rather than look like an empty one.
    if chroma_faq_client._get_collection().count() > 0:
        print("FAQ store already populated; preserving existing policies.")
        chunks = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
        drift = chroma_faq_client.policy_drift(chunks)
        if drift:
            print("FAQ seed differs from stored policies: " + ", ".join(drift))
            print("Review and back up the store, then explicitly update selected IDs using src.cli.data upsert-faq --only-id.")
        return
    chunks = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
    chroma_faq_client.validate_chunks(chunks)
    if not any(chunk.get("metadata", {}).get("approved") is True for chunk in chunks):
        raise ValueError("Bootstrap FAQ must contain at least one approved policy")
    count = chroma_faq_client.upsert_faq_policies(chunks)
    print(f"Initialized persistent FAQ store with {count} policies.")


if __name__ == "__main__":
    main()
