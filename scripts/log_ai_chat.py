#!/usr/bin/env python3
"""Append one redacted chat turn to the local AI-log queue."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / ".ai-log" / "session.jsonl"
SECRET = re.compile(r"(?i)(api[_ -]?key|token|secret|password|authorization)(\s*[:=]\s*)([^\s,;]+)")


def redact(value: str) -> str:
    value = SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", value)
    value = re.sub(r"\b(?:sk|ai20k)_[A-Za-z0-9_-]{8,}\b", "[REDACTED]", value)
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("user", "assistant", "system"), required=True)
    parser.add_argument("--content", required=True)
    parser.add_argument("--source", default="chat")
    args = parser.parse_args()
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "chat_turn",
        "source": redact(args.source),
        "role": args.role,
        "content": redact(args.content),
    }
    with QUEUE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    print(f"[ai-log] appended redacted {args.role} turn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
