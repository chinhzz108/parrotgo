#!/usr/bin/env python3
"""Best-effort delivery of the local AI-log queue to the configured collector."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / ".ai-log" / "session.jsonl"
ARCHIVE = ROOT / ".ai-log" / "archive"
load_dotenv(ROOT / ".env")


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def main() -> int:
    if not QUEUE.exists() or QUEUE.stat().st_size == 0:
        print("[ai-log] queue empty; Phoenix not called")
        return 0

    endpoint = _env("AI_LOG_SERVER") or _env("PHOENIX_ENDPOINT") or _env("PHOENIX_API_ENDPOINT")
    api_key = _env("AI_LOG_API_KEY") or _env("PHOENIX_API_KEY")
    if not endpoint or not api_key:
        print("[ai-log] skipped: AI_LOG_SERVER/PHOENIX_ENDPOINT and API key are required", file=sys.stderr)
        return 0

    try:
        batch_size = max(1, int(_env("AI_LOG_BATCH_SIZE") or "100"))
    except ValueError:
        batch_size = 100

    lines = QUEUE.read_text(encoding="utf-8").splitlines()
    records = []
    for line in lines:
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            print("[ai-log] skipped: invalid JSON remains in local queue", file=sys.stderr)
            return 0

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    for offset in range(0, len(records), batch_size):
        batch = records[offset : offset + batch_size]
        body = json.dumps({"events": batch}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "parrotgo-ai-log-hook/1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                if not 200 <= response.status < 300:
                    raise urllib.error.HTTPError(endpoint, response.status, "non-2xx", response.headers, None)
        except urllib.error.HTTPError as exc:
            print(f"[ai-log] delivery failed with HTTP {exc.code}; queue preserved", file=sys.stderr)
            return 0
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"[ai-log] delivery failed; queue preserved ({exc.__class__.__name__})", file=sys.stderr)
            return 0

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=ARCHIVE, delete=False, suffix=".jsonl") as out:
        out.write("\n".join(lines) + "\n")
        archived = Path(out.name)
    archived.rename(ARCHIVE / f"session-{stamp}.jsonl")
    QUEUE.unlink()
    print(f"[ai-log] submitted {len(records)} event(s) and archived local queue")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
