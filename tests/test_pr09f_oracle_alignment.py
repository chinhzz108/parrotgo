"""PR-09F: the robustness oracle follows the approved cancellation policy and still detects regressions.

Offline, mock providers. Only the 52 reviewed held-update scenarios and 3 resume-first fault/timing scenarios differ
from the previous corpus; the baselines are not touched here."""

import gzip
import json
from pathlib import Path

import pytest

from src.testing.robustness.corpus import HELD_EXPECTATION_IDS, RESUME_FIRST_IDS, contexts, roots
from src.testing.robustness.models import RunConfig

CANCEL_PRELUDE = len(dict(contexts())["cancel_pending"])
SAMPLE_HELD = ["flow_01_cancel_pending", "address_02_cancel_pending", "correction_04_cancel_pending",
               "confirmation_02_cancel_pending", "timing_02_cancel_pending"]


def _cases(ids):
    found = {c.id: c for c in roots() if c.id in set(ids)}
    assert set(found) == set(ids)
    return [found[i] for i in ids]


def _run(tmp_path, cases, run_id):
    from src.testing.robustness.engine import run_suite
    summary = run_suite(cases, RunConfig(output=tmp_path / "reports", scratch=tmp_path / "scratch", run_id=run_id,
                                         addressbridge="off"))
    results = {}
    with open(Path(summary["directory"]) / "results.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            results[row["id"]] = row
    return summary, results


def _trace(summary, case_id):
    with gzip.open(Path(summary["directory"]) / "cases" / case_id / "trace.json.gz", "rt", encoding="utf-8") as stream:
        return json.load(stream)["trace"]


# ---------------------------------------------------------------- corpus shape


def test_exactly_the_reviewed_scenarios_expect_held_updates():
    held = {c.id for c in roots() if any(k.path == "state.cancel_held_updates" for e in c.events for k in e.checks)}
    assert held == HELD_EXPECTATION_IDS and len(HELD_EXPECTATION_IDS) == 52
    assert all(i.endswith("_cancel_pending") for i in HELD_EXPECTATION_IDS | RESUME_FIRST_IDS)
    assert not HELD_EXPECTATION_IDS & RESUME_FIRST_IDS


def test_held_scenarios_never_expect_a_committed_slot_value():
    for case in _cases(sorted(HELD_EXPECTATION_IDS)):
        for event in case.events[CANCEL_PRELUDE:]:
            for item in event.checks:
                assert not (item.path.startswith("state.booking_slots.") and item.op in {"eq", "contains", "folded_contains", "truthy"}), (case.id, item)


def test_resume_first_scenarios_keep_their_fault_or_race_and_original_checks():
    by_id = {c.id: c for c in roots()}
    for case_id in RESUME_FIRST_IDS:
        events = by_id[case_id].events[CANCEL_PRELUDE:]
        assert events[0].kind == "say" and events[0].text == "Không hủy nữa."
        fresh = by_id[case_id.replace("_cancel_pending", "_fresh")].events
        assert [e.model_dump() for e in events[1:]] == [e.model_dump() for e in fresh]   # unchanged behaviour
    assert any(e.kind == "fault" and e.data["code"] == "API_ERROR" for e in by_id["fault_04_cancel_pending"].events)
    assert any(e.kind == "fault" and e.data["code"] == "NOT_FOUND" for e in by_id["fault_05_cancel_pending"].events)
    assert any(e.kind == "race" and e.data["stage"] == "map" for e in by_id["timing_04_cancel_pending"].events)


# ---------------------------------------------------------------- behaviour through the real engine


def test_resume_first_fault_and_timing_scenarios_pass_and_exercise_the_map(tmp_path):
    fault_timing = ["fault_04_cancel_pending", "fault_05_cancel_pending", "timing_04_cancel_pending"]
    summary, results = _run(tmp_path, _cases(fault_timing), "resume-first")
    assert summary["counts"] == {"PASS": len(fault_timing)}, results
    for case_id, code in (("fault_04_cancel_pending", "API_ERROR"), ("fault_05_cancel_pending", "NOT_FOUND")):
        after = [t["after"]["state"] for t in _trace(summary, case_id)]
        assert any(state.get("tool_status") == code for state in after)


def test_reviewed_held_scenarios_pass(tmp_path):
    summary, results = _run(tmp_path, _cases(SAMPLE_HELD), "held-sample")
    assert summary["counts"] == {"PASS": len(SAMPLE_HELD)}, results


def test_oracle_detects_the_b6_regression_when_the_cancel_gate_is_disabled(tmp_path, monkeypatch):
    # Mutation: without the gate, booking information during cancel_pending is written to slots (B6).
    import src.core.nodes.cancel_gate as gate
    monkeypatch.setattr(gate, "cancel_gate", lambda state, result: (result, {
        "cancel_held_updates": [], "cancel_resume_question": False, "cancel_ambiguity_count": 0,
        "cancel_hold_overflow": False}))
    summary, results = _run(tmp_path, _cases(SAMPLE_HELD), "mutation")
    assert summary["counts"].get("PASS", 0) == 0, results


def test_map_does_not_run_while_updates_are_held(tmp_path, monkeypatch):
    import src.core.graph as graph
    from src.cli.runner import SessionRunner
    calls = []
    original = graph.map_service_node

    def counted(state):
        calls.append(state.get("user_current_input"))
        return original(state)
    monkeypatch.setattr(graph, "map_service_node", counted)
    runner = SessionRunner(phone="0900000906", name="Khách thử", db_path=str(tmp_path / "map.db"))
    runner.start_new_session()
    runner.handle_turn("Hủy yêu cầu đặt xe.")
    calls.clear()
    runner.handle_turn("Đón tại 15 Lê Văn Lương, Hà Nội.")
    assert calls == [] and runner.voice_snapshot()["booking_status"] == "cancel_pending"
    runner.handle_turn("Không hủy nữa.")
    assert calls and runner.voice_snapshot()["booking_status"] == "collecting"


def test_nlu_stage_race_during_cancel_pending_keeps_committed_slots(tmp_path):
    summary, results = _run(tmp_path, _cases(["timing_05_cancel_pending"]), "nlu-race")
    assert summary["counts"] == {"PASS": 1}, results
    trace = _trace(summary, "timing_05_cancel_pending")
    prelude_end = trace[CANCEL_PRELUDE - 1]["after"]["state"]["booking_slots"]
    assert trace[-1]["after"]["state"]["booking_slots"] == prelude_end and trace[-1]["after"]["stale_unchanged"]
