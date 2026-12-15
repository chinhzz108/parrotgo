"""Replay scripted utterances through SessionRunner; render results without a web server."""

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from time import perf_counter

from src.testing import store
from src.testing.catalog import CASES

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f7fa;color:#101e34;font-family:Arial,sans-serif}
.card{width:550px;margin:24px auto;padding:32px;border:1px solid #dfe7f0;border-radius:40px;background:white;box-shadow:0 18px 40px #172d4710;text-align:center}
.badge{display:inline-block;border:1px solid #b5ebca;border-radius:30px;padding:8px 16px;background:#effcf3;color:#087a3d;font-size:15px;font-weight:bold}
h1{font-size:28px;margin:24px 0 10px}.meta{font-size:16px;line-height:1.5;color:#345577}.icon{width:104px;height:104px;margin:24px auto;border:2px solid #0ca753;border-radius:50%;display:grid;place-items:center;background:#f0fdf5;color:#0ca753}
.dialog{background:#f7f9fb;border:1px solid #e0e7f1;border-radius:24px;padding:24px;text-align:left;margin-top:26px}.label{font-size:13px;font-weight:bold;color:#68798f;margin-bottom:9px}.speech{font-size:20px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}.divider{height:1px;background:#c6cdd4;margin:18px 0}.controls{display:flex;justify-content:center;gap:44px;margin-top:28px}.control{width:64px;height:64px;border-radius:50%;border:1px solid #bfd7ff;background:#eff6ff;display:grid;place-items:center;color:#2459ee;font-size:26px}.end{background:#ec3037;border-color:#ec3037;color:white}
.provenance{font-size:12px;line-height:1.55;color:#6b7c90;margin-top:24px}.state{font:12px/1.6 monospace;color:#577287;margin:14px 0;overflow-wrap:anywhere}.error{color:#b13e27}.index{max-width:1080px;margin:30px auto;padding:24px;background:white;border-radius:20px}.index h1{margin-top:0}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:12px;border-bottom:1px solid #dbe5ee;text-align:left;vertical-align:top}a{color:#176952}img{max-width:200px}h2{font-size:18px}.thumbs{display:flex;gap:12px;flex-wrap:wrap}
"""
WEB_STATIC = Path(__file__).resolve().parents[1] / "web" / "static"


def esc(text):
    return html.escape(str(text if text is not None else ""), quote=True)


def turn_html(case_id, title, number, payload, runtime):
    state = payload.get("booking_state", {})
    # Use the product's actual DOM, SVG icons and stylesheet. Only substitute
    # recorded content and the visible screen; never run its live call scripts.
    page = (WEB_STATIC / "index.html").read_text(encoding="utf-8")
    css = (WEB_STATIC / "css" / "style.css").read_text(encoding="utf-8")
    page = re.sub(r"<script\b[^>]*>.*?</script>", "", page, flags=re.DOTALL)
    page = re.sub(r"<link\b[^>]*>", "", page)
    page = re.sub(r"<title>.*?</title>", f"<title>{esc(case_id)} · lượt {number} · CLI replay</title>", page)
    page = page.replace('</head>', f'<style>{css}</style></head>')
    page = page.replace('class="screen setup-screen" id="screen-setup"', 'class="screen setup-screen" id="screen-setup" style="display:none"')
    page = page.replace('class="screen active-call-screen" id="screen-active-call" style="display: none;"',
                        'class="screen active-call-screen speaking" id="screen-active-call" style="display:flex"')

    def fill(element_id, text):
        nonlocal page
        pattern = rf'(<[^>]+\bid="{re.escape(element_id)}"[^>]*>).*?(</[^>]+>)'
        page, count = re.subn(pattern, lambda match: match[1] + esc(text) + match[2], page, count=1, flags=re.DOTALL)
        if count != 1:
            raise ValueError(f"Web template element missing: {element_id}")

    fill("user-subtitle-text", payload["user_message"])
    fill("subtitle-text", payload.get("bot_response") or "[Không có phản hồi]")
    fill("subtitle-speaker", "ParrotGo:")
    fill("call-status-badge", "ParrotGo đang nói…")
    name = state.get("customer_name") or f"Auto {case_id}"
    phone = state.get("customer_phone") or "0900000000"
    fill("caller-display-id", f"{name} ({phone}) • Tổng đài toàn quốc • CLI replay")
    elapsed = max(0, round(payload.get("elapsed_ms", 0) / 1000))
    fill("call-duration", f"{elapsed // 60:02d}:{elapsed % 60:02d}")
    metadata = {"source": "cli_transcript_html_replay", "case_id": case_id, "title": title,
                "turn": number, "runtime": runtime, "recorded_at": payload.get("recorded_at"),
                "note": "CLI text replay; not live web or STT/TTS evidence", "booking_state": state}
    # Hidden provenance preserves evidence identity without redesigning the call UI.
    encoded = json.dumps(metadata, ensure_ascii=False, default=str).replace('<', '\\u003c')
    page = page.replace('</body>', f'<script type="application/json" id="replay-metadata">{encoded}</script></body>')
    return page


def browser_path(explicit=None):
    candidates = [explicit, shutil.which("msedge"), shutil.which("chrome"), shutil.which("chromium"),
        str(Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"),
        str(Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe")]
    return next((Path(p) for p in candidates if p and Path(p).is_file()), None)


def render_png(page, target, browser, profile, height=1100):
    if not browser:
        return "Không tìm thấy Chrome/Edge; HTML vẫn được lưu."
    command = [str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--hide-scrollbars", f"--window-size=760,{height}", "--force-device-scale-factor=1",
               f"--user-data-dir={profile.resolve()}", f"--screenshot={target.resolve()}", page.resolve().as_uri()]
    try:
        process = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if process.returncode != 0 or not target.exists() or target.stat().st_size < 100:
            return f"Renderer không tạo PNG (exit={process.returncode})."
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Không render được PNG: {type(exc).__name__}"
    return None


def render_run(run_id, images=True, browser=None):
    data = store.load(run_id)
    directory = store.run_dir(run_id)
    renderer = browser_path(browser) if images else None
    rows, manifest = [], []
    for case_id, result in data["cases"].items():
        turns = [{**e["data"], "recorded_at": e["data"].get("recorded_at") or e.get("received_at", "")}
                 for e in result["events"] if e.get("type") == "cli_turn"]
        links = []
        for i, payload in enumerate(turns, 1):
            folder = directory / case_id / "renders"
            folder.mkdir(parents=True, exist_ok=True)
            page, png = folder / f"turn-{i:02d}.html", folder / f"turn-{i:02d}.png"
            page.write_text(turn_html(case_id, result["definition"]["title"], i, payload, data["runtime"]), encoding="utf-8")
            content = str(payload.get("user_message", "")) + str(payload.get("bot_response", ""))
            height = max(1100, 750 + (math.ceil(len(content) / 32) + content.count("\n")) * 30)
            error = render_png(page, png, renderer, directory / ".renderer-profile", height) if images else None
            item = {"case_id": case_id, "turn": i, "html": page.relative_to(directory).as_posix(),
                    "png": png.relative_to(directory).as_posix() if images and not error else None,
                    "render_error": error, "source": "cli_transcript_html_replay"}
            manifest.append(item)
            links.append(f'<a href="{esc(item["html"])}">Lượt {i} HTML</a>' +
                         (f' · <a href="{esc(item["png"])}">PNG</a>' if item["png"] else f' · {esc(error or "không render ảnh")}'))
        final_state = turns[-1].get("booking_state", {}) if turns else {}
        database = next((e["data"] for e in reversed(result["events"])
                         if e.get("type") == "database_snapshot"), {})
        outcome = f'{esc(final_state.get("booking_status", "chưa chạy"))} · {database.get("booking_count", "?")} đơn'
        rows.append(f'<tr><td>{case_id}</td><td>{esc(result["definition"]["title"])}</td><td>{result["status"]}</td><td>{outcome}</td><td>{len(turns)}</td><td>{"<br>".join(links) or "Chưa có lượt nói"}</td></tr>')
    (directory / "render-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (directory / "index.html").write_text(f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>ParrotGo · CLI replay</title><style>{CSS}</style>
<body><main class="index"><h1>ParrotGo — kết quả CLI tự động</h1><p>Run: {esc(run_id)} · {esc(data['tester'])}</p>
<p>Đẩy câu mẫu qua SessionRunner của CLI. HTML/PNG thể hiện câu khách và phản hồi thật; chưa kiểm thử âm thanh hoặc web thật.</p>
<p>RUNNING: đã có kết quả để đánh giá, chưa tự kết luận PASS. BLOCKED: lỗi dịch vụ hoặc cần thao tác âm thanh. Xem report.md và run.json để đối chiếu.</p>
<table><tr><th>Ca</th><th>Nội dung</th><th>Kết luận nghiệm thu</th><th>Trạng thái đặt xe / SQLite</th><th>Lượt</th><th>Ảnh / HTML</th></tr>{''.join(rows)}</table></main></body></html>''', encoding="utf-8")
    return manifest


def selected_cases(selection):
    if selection == "happy":
        return [case for case in CASES if case["id"] in {"M01", "V02", "V03"}]
    if selection == "all":
        return CASES
    if selection in {"manual", "voice"}:
        return [case for case in CASES if case["suite"] == selection]
    ids = [x.strip().upper() for x in selection.split(",") if x.strip()]
    known = {case["id"]: case for case in CASES}
    if not ids or any(id not in known for id in ids):
        raise ValueError("Cases must be all/manual/voice or comma-separated IDs, e.g. M01,M04,V13")
    return [known[id] for id in dict.fromkeys(ids)]


def execute(selection, tester):
    from src.cli.runner import SessionRunner
    data = store.create(tester, "cli")
    run_id = data["id"]
    print(f"Run ID: {run_id}", flush=True)
    unavailable = None
    for item in selected_cases(selection):
        case_id = item["id"]
        store.begin(run_id, case_id)
        print(f"\n{case_id}: {item['title']}", flush=True)
        if unavailable:
            store.finish(run_id, case_id, "BLOCKED", f"Dừng gọi dịch vụ sau lỗi trước đó: {unavailable}", {})
            continue
        interactions = [t for t in item["turns"] if t.startswith("[")]
        try:
            runner = SessionRunner(phone="0900000000", name=f"Auto {case_id}", db_path=store.test_db(run_id, case_id))
            runner.start_new_session()
            store.event(run_id, case_id, {"type": "cli_session", "data": {"session_id": runner.session_id,
                "runtime": store.runtime(), "evidence_scope": "automated_scripted_text"}})
            for utterance in item["turns"]:
                if utterance.startswith("["):
                    store.event(run_id, case_id, {"type": "skipped_interaction", "data": {"instruction": utterance, "reason": "Requires live audio/UI"}})
                    continue
                if runner.is_session_terminal():
                    store.event(run_id, case_id, {"type": "script_stopped", "data": {"reason": "Session terminal", "unused_utterance": utterance}})
                    break
                print(f"Khách: {utterance}", flush=True)
                started = perf_counter()
                response = runner.handle_turn(utterance)
                values = dict(runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values)
                payload = {"user_message": utterance, "bot_response": response, "booking_state": values,
                           "elapsed_ms": round((perf_counter() - started) * 1000, 1),
                           "recorded_at": store.timestamp(), "latency_breakdown_ms": runner.last_latency_ms}
                payload = json.loads(json.dumps(payload, ensure_ascii=False, default=str))
                store.event(run_id, case_id, {"type": "cli_turn", "data": payload})
                print(f"Bot: {response}", flush=True)
                if values.get("nlu_error"):
                    unavailable = json.dumps(values["nlu_error"], ensure_ascii=False)
                    store.finish(run_id, case_id, "BLOCKED", f"Lỗi dịch vụ NLU: {unavailable}. Có lưu phản hồi thật của lượt lỗi.", {})
                    break
            store.event(run_id, case_id, {"type": "database_snapshot", "data": store.database_summary(run_id, case_id)}) if not unavailable else None
            if not unavailable and interactions:
                store.finish(run_id, case_id, "BLOCKED", "Đã chạy phần văn bản; các bước im lặng/micro/loa cần test âm thanh thật.", {})
            elif not unavailable:
                store.event(run_id, case_id, {"type": "execution_summary", "data": {
                    "status": "EXECUTED_REVIEW_REQUIRED", "note": "Fixed-script replay; evaluate actual results against expected checks. No automatic PASS."}})
        except Exception as exc:
            if store.load(run_id)["cases"][case_id]["status"] == "RUNNING":
                store.event(run_id, case_id, {"type": "error", "data": {"error": str(exc)}})
                store.finish(run_id, case_id, "BLOCKED", f"Không chạy được ca: {type(exc).__name__}: {exc}", {})
    return run_id


def verify_bookings(run_id):
    """Verify committed bookings independently of the bot's success message."""
    data = store.load(run_id)
    results = []
    for case_id, case in data["cases"].items():
        expected = case["definition"].get("booking_assertions")
        if not expected:
            continue
        turns = [e["data"] for e in case["events"] if e["type"] == "cli_turn"]
        if not turns:
            continue
        database = store.database_summary(run_id, case_id)
        bookings = database.get("bookings", [])
        last = turns[-1].get("booking_state", {})
        slots = bookings[0].get("slots", {}) if len(bookings) == 1 else {}
        checks = {
            "terminal_booked": last.get("booking_status") == "booked",
            "one_committed_booking": len(bookings) == 1,
            "matching_booking_id": bool(last.get("booking_id")) and len(bookings) == 1
                and last.get("booking_id") == bookings[0].get("booking_id"),
            "vehicle": slots.get("vehicle_type", {}).get("value") == expected["vehicle_type"],
            "passengers": slots.get("passengers", {}).get("value") == expected["passengers"],
            "not_booked_before_final_confirmation": all(
                not t.get("booking_state", {}).get("booking_id") for t in turns[:-1]),
        }
        question_turns = []
        for index, turn in enumerate(turns):
            if "?" not in turn.get("user_message", ""):
                continue
            current = turn.get("booking_state", {})
            qa = current.get("qa_response") or {}
            previous_slots = turns[index - 1].get("booking_state", {}).get("booking_slots", {}) if index else {}
            current_slots = current.get("booking_slots", {})
            unchanged = True
            for field in ("pickup", "destination", "vehicle_type", "passengers", "pickup_time"):
                before, after = previous_slots.get(field, {}), current_slots.get(field, {})
                for key in ("value", "raw", "formatted"):
                    if before.get(key) != after.get(key):
                        unchanged = False
            question_turns.append({"turn": index + 1, "question": turn["user_message"],
                                   "answer": qa.get("answer_text"), "source": qa.get("source"),
                                   "answered": qa.get("success") is True and bool(qa.get("source")),
                                   "booking_slots_preserved": unchanged})
        checks["questions_answered"] = all(q["answered"] for q in question_turns)
        checks["questions_preserve_booking_slots"] = all(q["booking_slots_preserved"] for q in question_turns)
        for role in ("pickup", "destination"):
            wanted = expected[role].split(",")[0].casefold()
            ward = expected[role].split(",")[1].strip().casefold()
            actual = str(slots.get(role, {}).get("formatted", "")).casefold()
            checks[role] = wanted in actual and ward in actual and "hà nội" in actual
        time = slots.get("pickup_time", {})
        if expected["when"] == "ngay bây giờ":
            checks["pickup_time"] = time.get("value") == "now"
        else:
            from datetime import datetime
            try:
                minutes = (datetime.fromisoformat(time["value"]) - datetime.fromisoformat(time["anchored_at"])).total_seconds() / 60
                checks["pickup_time"] = 29 <= minutes <= 31
            except (KeyError, TypeError, ValueError):
                checks["pickup_time"] = False
        results.append({"case_id": case_id, "title": case["definition"]["title"], "suite": case["definition"]["suite"],
                        "booking_verified": all(checks.values()), "checks": checks,
                        "booking_id": last.get("booking_id"), "booking_count": len(bookings),
                        "turn_count": len(turns), "questions": question_turns})
    voice_count = sum(r["booking_verified"] and r["suite"] == "voice" for r in results)
    report = {"scope": "Kiểm chứng hội thoại văn bản CLI và đơn đã lưu trong SQLite; chưa nghiệm thu STT/TTS.",
              "voice_bookings_verified": voice_count, "goal_at_least_12": voice_count >= 12,
              "results": results}
    (store.run_dir(run_id) / "booking-verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Kiểm chứng đặt xe từ database", "", report["scope"], "",
             f"Kịch bản thoại đặt đúng xe: {voice_count}/12.", "",
             "| Ca | Kịch bản | Đặt đúng xe và hỏi đáp | Lượt | Câu hỏi | Số đơn | Booking ID |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['case_id']} | {r['title']} | {'Thành công' if r['booking_verified'] else 'Chưa đạt'} | {r['turn_count']} | {len(r['questions'])} | {r['booking_count']} | {r['booking_id']} |" for r in results]
    for result in results:
        if result["questions"]:
            lines += ["", f"## {result['case_id']}: hỏi đáp thực tế", ""]
            for question in result["questions"]:
                lines += [f"- Lượt {question['turn']}, khách: {question['question']}",
                          f"  Bot: {question['answer']}", f"  Nguồn: `{question['source']}`; giữ slot: {question['booking_slots_preserved']}."]
    (store.run_dir(run_id) / "BOOKING_VERIFICATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    script_lines = ["# Bộ 5 ca manual và 16 kịch bản", "", f"Run: {run_id}", "", report["scope"], ""]
    for case_id, case in data["cases"].items():
        definition = case["definition"]
        script_lines += [f"## {case_id}: {definition['title']}", "", definition["setup"], "",
                         "Mong đợi: " + definition["expected"], ""]
        script_lines += [f"{i}. {text}" for i, text in enumerate(definition["turns"], 1)]
        script_lines += ["", "Hội thoại đã chạy:", ""]
        turn_number = 0
        for event in case["events"]:
            if event["type"] != "cli_turn":
                continue
            turn_number += 1
            payload = event["data"]
            script_lines += [f"- Lượt {turn_number}, khách: {payload.get('user_message', '')}",
                             f"  Bot: {payload.get('bot_response', '')}",
                             f"  [HTML](./{case_id}/renders/turn-{turn_number:02d}.html) · [PNG](./{case_id}/renders/turn-{turn_number:02d}.png)"]
        script_lines += ["", f"Kết luận nghiệm thu: {case['status']}. {case['actual']}", ""]
    (store.run_dir(run_id) / "SCENARIOS.md").write_text("\n".join(script_lines) + "\n", encoding="utf-8")
    return report


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Automated CLI transcript → offline HTML and PNG")
    parser.add_argument("--cases", default="all")
    parser.add_argument("--tester", default="CLI automation")
    parser.add_argument("--render-only", metavar="RUN_ID", help="Render saved CLI results without calling services again")
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument("--browser", help="Path to installed Chrome/Edge executable")
    args = parser.parse_args()
    try:
        selected_cases(args.cases)
        run_id = args.render_only or execute(args.cases, args.tester)
        if store.load(run_id)["channel"] != "cli":
            raise ValueError("Render-only expects a CLI run")
        manifest = render_run(run_id, not args.no_images, args.browser)
        verification = verify_bookings(run_id)
        print(f"Kịch bản thoại đặt xe được kiểm chứng trong SQLite: {verification['voice_bookings_verified']}")
        directory = store.run_dir(run_id)
        (directory / "handover.zip").write_bytes(store.bundle(run_id))
        print(f"\nHTML: {directory / 'index.html'}\nZIP: {directory / 'handover.zip'}")
        print(f"Lượt đã render: {len(manifest)}; PNG: {sum(bool(item['png']) for item in manifest)}")
        if any(item["render_error"] for item in manifest):
            print("Có lỗi render PNG; xem render-manifest.json. HTML và transcript vẫn được giữ.")
            return 2
        if not args.render_only and args.cases in {"all", "voice"} and not verification["goal_at_least_12"]:
            print("Chưa đạt mục tiêu ít nhất 12 kịch bản thoại đặt đúng xe; xem booking-verification.json.")
            return 3
        return 0
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
