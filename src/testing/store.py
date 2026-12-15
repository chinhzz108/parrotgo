"""Durable, bounded evidence store shared by CLI and the local web dashboard."""

import base64
import csv
import io
import json
import logging
import re
import sqlite3
import subprocess
import tempfile
import threading
import time
import uuid
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from src.config import settings
from src.testing.catalog import CASES, VERSION, get_case

ROOT = Path(__file__).resolve().parents[2] / "reports" / "acceptance"
LOCK = threading.RLock()
MAX_SCREENSHOT_BYTES = 8 * 1024 * 1024
logger = logging.getLogger(__name__)


def timestamp():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="milliseconds")


def runtime():
    provider = settings.LLM_MODE
    return {"llm_mode": provider,
            "model": getattr(settings, f"{provider.upper()}_MODEL", None),
            "thinking": "disabled: reasoning_effort=none" if provider == "cerebras" else "provider configuration",
            "map_mode": settings.MAP_MODE, "rag_enabled": settings.RAG_ENABLED,
            "timezone": settings.SESSION_TIMEZONE}


def run_dir(run_id):
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid run ID")
    return ROOT / run_id


def load(run_id):
    with LOCK:
        return json.loads((run_dir(run_id) / "run.json").read_text(encoding="utf-8"))


def _atomic(path, content):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    # Windows readers/virus scanners can briefly prevent replacing a file.
    # Retry that transient sharing violation without dropping the saved event.
    for attempt in range(5):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.05 * 2 ** attempt)


def _save(data):
    directory = run_dir(data["id"])
    directory.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = timestamp()
    _atomic(directory / "run.json", json.dumps(data, ensure_ascii=False, indent=2))
    # run.json is authoritative. A report open in Excel must not cause an
    # already committed conversation event to be reported as lost.
    for name, content in (("report.md", markdown(data)), ("results.csv", csv_report(data))):
        try:
            _atomic(directory / name, content)
        except PermissionError:
            logger.warning("Report file locked: %s; evidence is saved in run.json", directory / name)


def create(tester, channel):
    if channel not in {"cli", "web"}:
        raise ValueError("Channel must be cli or web")
    if not tester.strip():
        raise ValueError("Tester is required")
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2], text=True, stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=Path(__file__).resolve().parents[2], text=True, stderr=subprocess.DEVNULL).strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = "unknown", None
    data = {"id": uuid.uuid4().hex, "tester": tester.strip(), "channel": channel,
            "created_at": timestamp(), "catalog_version": VERSION, "commit": commit,
            "working_tree_dirty": dirty, "runtime": runtime(), "cases": {}}
    for item in CASES:
        data["cases"][item["id"]] = {"definition": item, "status": "NOT_RUN", "actual": "",
            "checks": {}, "events": [], "screenshots": [], "started_at": None, "finished_at": None}
    with LOCK:
        _save(data)
    return data


def listing():
    if not ROOT.exists():
        return []
    results = []
    for path in ROOT.glob("*/run.json"):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
            results.append({key: item.get(key) for key in ("id", "tester", "channel", "created_at", "updated_at")})
        except (OSError, ValueError):
            continue
    return sorted(results, key=lambda item: item["created_at"], reverse=True)


def _result(data, case_id, writable=False):
    get_case(case_id)
    result = data["cases"][case_id]
    if writable and result["status"] in {"PASS", "FAIL", "BLOCKED"}:
        raise ValueError("Case already finalized; create a new run to retest")
    return result


def begin(run_id, case_id):
    with LOCK:
        data = load(run_id)
        result = _result(data, case_id, writable=True)
        result["status"] = "RUNNING"
        result["started_at"] = result["started_at"] or timestamp()
        _save(data)
        return data


def event(run_id, case_id, payload):
    if len(json.dumps(payload, ensure_ascii=False)) > 100_000:
        raise ValueError("Event too large")
    with LOCK:
        data = load(run_id)
        result = _result(data, case_id, writable=True)
        if result["status"] != "RUNNING":
            raise ValueError("Start the case first")
        if len(result["events"]) >= 3000:
            raise ValueError("Event limit reached")
        result["events"].append({**payload, "received_at": timestamp()})
        _save(data)
    return {"saved": True}


def screenshot(run_id, case_id, encoded):
    # Real PNG bytes only. File names are generated, never taken from the browser.
    if len(encoded) > (MAX_SCREENSHOT_BYTES * 4 // 3 + 4):
        raise ValueError("Screenshot exceeds 8 MB")
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid base64 screenshot") from exc
    if len(content) > MAX_SCREENSHOT_BYTES or not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Screenshot must be PNG, at most 8 MB")
    with LOCK:
        data = load(run_id)
        result = _result(data, case_id, writable=True)
        if result["status"] != "RUNNING" or data["channel"] != "web":
            raise ValueError("Screenshot requires a running web case")
        if len(result["screenshots"]) >= 100:
            raise ValueError("Screenshot limit reached")
        relative = f"{case_id}/screenshots/{uuid.uuid4().hex}.png"
        path = run_dir(run_id) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        result["screenshots"].append({"file": relative, "timestamp": timestamp()})
        _save(data)
    return {"file": relative}


def finish(run_id, case_id, status, actual, checks):
    if status not in {"PASS", "FAIL", "BLOCKED"} or not actual.strip():
        raise ValueError("Choose PASS/FAIL/BLOCKED and enter actual observations")
    with LOCK:
        data = load(run_id)
        result = _result(data, case_id, writable=True)
        if result["status"] != "RUNNING":
            raise ValueError("Start the case first")
        expected_checks = result["definition"]["checks"]
        if status == "PASS" and any(checks.get(str(index)) is not True for index in range(len(expected_checks))):
            raise ValueError("PASS requires every acceptance check")
        if status in {"PASS", "FAIL"}:
            if not result["events"]:
                raise ValueError("No execution evidence; use BLOCKED with the reason")
            if data["channel"] == "web" and not result["screenshots"]:
                raise ValueError("Capture/upload a web screenshot before finalizing")
        if status == "PASS" and data["channel"] == "web" and result["definition"]["suite"] == "voice":
            types = {e.get("type") for e in result["events"]}
            if not (types & {"user_transcript", "turn_event", "http_turn"}):
                raise ValueError("No conversation evidence for the voice case")
            if not any(e.get("type") == "call_start" for e in result["events"]):
                raise ValueError("Voice PASS requires a browser call, not text replay")
        result.update(status=status, actual=actual.strip(), checks=checks, finished_at=timestamp())
        _save(data)
    return data


def test_db(run_id, case_id):
    data = load(run_id)
    result = _result(data, case_id, writable=True)
    if result["status"] != "RUNNING":
        raise ValueError("Start the case first")
    directory = run_dir(run_id) / case_id
    directory.mkdir(parents=True, exist_ok=True)
    return str(directory / "bookings.sqlite3")


def database_summary(run_id, case_id):
    data = load(run_id)
    _result(data, case_id)
    path = run_dir(run_id) / case_id / "bookings.sqlite3"
    if not path.exists():
        return {"exists": False, "booking_count": 0, "bookings": []}
    # Read-only: viewing evidence must not create or mutate a database.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT booking_id, session_id, vehicle_type, pickup_time, slots_json, status, dispatch_status FROM bookings ORDER BY created_at").fetchall()
        bookings = []
        for row in rows:
            booking = dict(row)
            booking["slots"] = json.loads(booking.pop("slots_json"))
            bookings.append(booking)
        sessions = [dict(row) for row in connection.execute("SELECT session_id, booking_status, started_at, ended_at FROM call_sessions")]
    return {"exists": True, "booking_count": len(bookings), "bookings": bookings, "sessions": sessions}


def _cell(value):
    return str(value).replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def markdown(data):
    lines = ["# Báo cáo nghiệm thu ParrotGo", "", f"Run: `{data['id']}` — Người test: {_cell(data['tester'])}",
             f"Kênh: {data['channel']} — Bắt đầu: {data['created_at']}",
             f"Commit: `{data['commit']}` — Có thay đổi chưa commit: {data['working_tree_dirty']}",
             f"Cấu hình tiến trình tạo run: `{json.dumps(data['runtime'], ensure_ascii=False)}`", "",
             "CLI kiểm tra văn bản; không chứng minh STT/TTS. Web ghi pipeline thực tế trong events; các checklist do người test đánh giá.",
             "NOT_RUN là chưa chạy, RUNNING là chưa kết luận, BLOCKED là chưa thể kiểm chứng. Không tự suy ra Pass từ việc API trả 200.", "",
             "| Ca | Nội dung | Kết quả mong đợi | Trạng thái | Kết quả thực tế | Ảnh |", "|---|---|---|---|---|---|"]
    for case_id, result in data["cases"].items():
        definition = result["definition"]
        images = " ".join(f"[Ảnh {i+1}]({s['file']})" for i, s in enumerate(result["screenshots"]))
        lines.append(f"| {case_id} | {_cell(definition['title'])} | {_cell(definition['expected'])} | {result['status']} | {_cell(result['actual'])} | {images} |")
    for case_id, result in data["cases"].items():
        lines += ["", f"## {case_id}: {result['definition']['title']}", "", "Các câu mẫu có thể điều chỉnh theo câu hỏi bot; thao tác trong [...] không đọc thành lời.", ""]
        lines += [f"{i+1}. {turn}" for i, turn in enumerate(result["definition"]["turns"])]
        lines += ["", "Checklist:", ""]
        lines += [f"- [{'x' if result['checks'].get(str(i)) else ' '}] {check}" for i, check in enumerate(result["definition"]["checks"])]
        lines += ["", "Bằng chứng sự kiện (nguyên văn JSON):", "", "```json", json.dumps(result["events"], ensure_ascii=False, indent=2), "```"]
    return "\n".join(lines) + "\n"


def csv_report(data):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["case_id", "suite", "title", "expected", "status", "actual", "tester", "channel", "started_at", "finished_at", "screenshots"])
    for case_id, result in data["cases"].items():
        item = result["definition"]
        writer.writerow([case_id, item["suite"], item["title"], item["expected"], result["status"], result["actual"], data["tester"], data["channel"], result["started_at"], result["finished_at"], ";".join(s["file"] for s in result["screenshots"])])
    return "\ufeff" + buffer.getvalue()


def bundle(run_id):
    with LOCK:
        data = load(run_id)
        _save(data)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            # Generate directly from authoritative data even when desktop apps
            # hold the on-disk CSV or Markdown open.
            archive.writestr("run.json", json.dumps(data, ensure_ascii=False, indent=2))
            archive.writestr("report.md", markdown(data))
            archive.writestr("results.csv", csv_report(data))
            for path in run_dir(run_id).rglob("*"):
                if path.name in {"run.json", "report.md", "results.csv"}:
                    continue
                if path.is_file() and not path.is_symlink() and ".renderer-profile" not in path.parts and path.suffix in {".json", ".md", ".csv", ".png", ".html", ".sqlite3"}:
                    name = path.relative_to(run_dir(run_id)).as_posix()
                    if path.suffix == ".sqlite3":
                        # A worker may still be alive. SQLite backup creates a consistent
                        # snapshot, including committed WAL data, instead of copying live bytes.
                        with tempfile.TemporaryDirectory(prefix="parrotgo-export-") as temporary:
                            snapshot = Path(temporary) / "snapshot.sqlite3"
                            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source:
                                with closing(sqlite3.connect(snapshot)) as destination:
                                    source.backup(destination)
                            archive.writestr(name, snapshot.read_bytes())
                    else:
                        archive.write(path, name)
        return output.getvalue()
