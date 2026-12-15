"""Run with python -m src.testing.cli; interactive results are persisted each turn."""

import argparse
import json
import sys
from time import perf_counter

from src.testing import store
from src.testing.catalog import CASES, get_case

for _stream in (sys.stdout, sys.stderr, sys.stdin):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="ParrotGo manual test recorder (text, not STT/TTS)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    new = commands.add_parser("new")
    new.add_argument("--tester", required=True)
    run = commands.add_parser("run")
    run.add_argument("--run", required=True)
    run.add_argument("--case", required=True, choices=[c["id"] for c in CASES])
    export = commands.add_parser("export")
    export.add_argument("--run", required=True)
    args = parser.parse_args()
    if args.command == "list":
        for item in CASES:
            print(f"{item['id']}: {item['title']}")
        return
    if args.command == "new":
        data = store.create(args.tester, "cli")
        print(f"Run ID: {data['id']}\nFolder: {store.run_dir(data['id'])}")
        return
    if args.command == "export":
        content = store.bundle(args.run)
        target = store.run_dir(args.run) / "handover.zip"
        target.write_bytes(content)
        print(target)
        return
    if store.load(args.run)["channel"] != "cli":
        parser.error("Use a CLI run for CLI tests")
    item = get_case(args.case)
    print(f"\n{item['id']} — {item['title']}\nMong đợi: {item['expected']}")
    print("\n".join(f"{i+1}. {text}" for i, text in enumerate(item["turns"])))
    print("\nNhập câu khách nói; /note ghi chú; /finish kết luận; /pause lưu để tiếp tục.")
    print("CLI là kiểm tra văn bản. Các thao tác âm thanh [...] phải thực hiện trên web.")
    store.begin(args.run, args.case)
    # Recreate graph from saved user turns when resuming, without remote replay:
    # graph is in-memory, so resuming a nonempty conversation is not safe.
    old = store.load(args.run)["cases"][args.case]["events"]
    if any(e.get("type") == "cli_turn" for e in old):
        print("Ca có hội thoại cũ; nhập /finish để kết luận hoặc /pause. Tạo run mới để gọi lại.")
        runner = None
    else:
        from src.cli.runner import SessionRunner
        try:
            runner = SessionRunner(phone="0900000000", name=f"Test {args.case}", db_path=store.test_db(args.run, args.case))
            runner.start_new_session()
            store.event(args.run, args.case, {"type": "cli_session", "data": {"session_id": runner.session_id, "runtime": store.runtime(), "evidence_scope": "text_only"}})
        except Exception as exc:
            runner = None
            store.event(args.run, args.case, {"type": "startup_error", "data": {"error": str(exc)}})
            print(f"Không khởi tạo được phiên: {exc}. Dùng /finish để ghi BLOCKED.")
    try:
        while True:
            utterance = input("Khách> ").strip()
            if utterance == "/pause":
                print("Đã lưu, trạng thái RUNNING.")
                return
            if utterance == "/finish":
                status = input("PASS / FAIL / BLOCKED: ").strip().upper()
                actual = input("Kết quả thực tế hoặc lý do chưa thể kiểm chứng: ").strip()
                checks = {}
                for i, check in enumerate(item["checks"]):
                    checks[str(i)] = input(f"Đạt? {check} [y/N]: ").strip().lower() == "y"
                try:
                    store.event(args.run, args.case, {"type": "database_snapshot", "data": store.database_summary(args.run, args.case)})
                    store.finish(args.run, args.case, status, actual, checks)
                except ValueError as exc:
                    print(exc)
                    continue
                print(f"Đã lưu {status}: {store.run_dir(args.run) / 'report.md'}")
                return
            if utterance.startswith("/note"):
                store.event(args.run, args.case, {"type": "note", "data": {"text": utterance[5:].strip()}})
                continue
            if not utterance or runner is None:
                continue
            if utterance.startswith("["):
                print("Đây là chỉ dẫn thao tác, không gửi vào bot; dùng /note để ghi nhận.")
                continue
            started = perf_counter()
            try:
                response = runner.handle_turn(utterance)
                values = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
                payload = {"user_message": utterance, "bot_response": response,
                           "elapsed_ms": round((perf_counter() - started) * 1000, 1),
                           "latency_breakdown_ms": runner.last_latency_ms,
                           "booking_state": dict(values)}
                payload["database"] = store.database_summary(args.run, args.case)
                # Normalize TypedDict and graph values to serializable JSON.
                payload = json.loads(json.dumps(payload, ensure_ascii=False, default=str))
                store.event(args.run, args.case, {"type": "cli_turn", "data": payload})
                print(f"Bot> {response}\nTrạng thái: {values.get('booking_status')}; {payload['elapsed_ms']} ms")
            except Exception as exc:
                store.event(args.run, args.case, {"type": "error", "data": {"user_message": utterance, "error": str(exc)}})
                print(f"Lỗi đã được lưu: {exc}")
    except (KeyboardInterrupt, EOFError):
        print("\nĐã lưu bằng chứng, chưa kết luận.")


if __name__ == "__main__":
    main()
