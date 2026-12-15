"""PR-09F.1: the full booking flow and the commit-failure retry are exercised from cancel_pending after an explicit
"Không hủy nữa.". Offline, mock providers; baselines are not touched here."""

import gzip
import json
import sqlite3
from pathlib import Path

from src.testing.robustness.corpus import RESUME_FIRST_IDS, contexts, roots
from src.testing.robustness.models import RunConfig

IDS = ["flow_10_cancel_pending", "fault_06_cancel_pending"]
PRELUDE = len(dict(contexts())["cancel_pending"])


def _run(tmp_path):
    from src.testing.robustness.engine import run_suite
    cases = [c for c in roots() if c.id in IDS]
    summary = run_suite(cases, RunConfig(output=tmp_path / "reports", scratch=tmp_path / "scratch", run_id="resume-booking",
                                         addressbridge="off"))
    directory = Path(summary["directory"])
    traces = {}
    for case_id in IDS:
        with gzip.open(directory / "cases" / case_id / "trace.json.gz", "rt", encoding="utf-8") as stream:
            traces[case_id] = json.load(stream)["trace"]
    return summary, directory, traces


def _bookings(directory, tmp_path, case_id):
    database = tmp_path / f"{case_id}.sqlite3"
    database.write_bytes(gzip.decompress((directory / "cases" / case_id / "booking.sqlite3.gz").read_bytes()))
    with sqlite3.connect(database) as conn:
        bookings = conn.execute("SELECT COUNT(*), COUNT(DISTINCT session_id) FROM bookings").fetchone()
        turns = conn.execute("SELECT COUNT(*), COUNT(DISTINCT turn_index) FROM session_messages").fetchone()
    return bookings, turns


def test_the_two_scenarios_resume_first_and_keep_their_original_behaviour():
    # Independent of git history (CI checkouts are shallow): the corpus definition itself is checked.
    from src.testing.robustness.corpus import HELD_EXPECTATION_IDS
    assert RESUME_FIRST_IDS == {"fault_04_cancel_pending", "fault_05_cancel_pending", "timing_04_cancel_pending", *IDS}
    assert len(HELD_EXPECTATION_IDS) == 52 and not HELD_EXPECTATION_IDS & set(IDS)
    by_id = {c.id: c for c in roots()}
    for case_id in IDS:
        events = by_id[case_id].events[PRELUDE:]
        assert events[0].text == "Không hủy nữa."
        fresh = by_id[case_id.replace("_cancel_pending", "_fresh")].events
        assert [e.model_dump() for e in events[1:]] == [e.model_dump() for e in fresh]


def test_resumed_booking_flow_books_once_only_after_final_confirmation(tmp_path):
    summary, directory, traces = _run(tmp_path)
    assert summary["counts"] == {"PASS": 2}
    trace = traces["flow_10_cancel_pending"]
    assert trace[PRELUDE]["after"]["state"]["booking_status"] == "collecting"           # explicit resume
    final = next(i for i, t in enumerate(trace) if t["after"]["state"].get("booking_status") == "booked")
    assert trace[final - 1]["after"]["state"]["last_bot_action"]["action_type"] == "confirm_booking"
    assert all(t["after"]["database"]["count"] == 0 for t in trace[:final])           # nothing before confirmation
    slots = trace[final]["after"]["state"]["booking_slots"]
    for role in ("pickup", "destination"):                                              # verified, in service area
        assert slots[role]["status"] == "confirmed" and slots[role]["service_area_allowed"] and slots[role]["formatted"]
    assert _bookings(directory, tmp_path, "flow_10_cancel_pending")[0] == (1, 1)


def test_resumed_commit_failure_is_reached_retried_once_and_books_once(tmp_path):
    summary, directory, traces = _run(tmp_path)
    trace = traces["fault_06_cancel_pending"]
    assert any(t["input"]["kind"] == "fault" and t["input"]["data"]["target"] == "persistence" for t in trace)
    failed = [i for i, t in enumerate(trace) if t["after"]["state"].get("persistence_error") == "commit_failed"]
    assert len(failed) == 1                                                             # the fault was reached once
    after_failure = trace[failed[0]]["after"]
    assert after_failure["state"]["booking_status"] == "confirming" and after_failure["database"]["count"] == 0
    assert not after_failure["state"]["is_terminal"]
    assert trace[-1]["after"]["state"]["booking_status"] == "booked" and trace[-1]["after"]["database"]["count"] == 1
    bookings, turns = _bookings(directory, tmp_path, "fault_06_cancel_pending")
    assert bookings == (1, 1) and turns[0] == turns[1]                                  # no duplicate booking or turn
