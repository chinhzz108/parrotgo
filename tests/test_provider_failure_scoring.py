"""PR-06I: provider failures (401/403/429/5xx, timeout, resolver API_ERROR) are never business outcomes.

The PR-06G locked exploratory dataset (4 CLARIFY, 1 NOT_FOUND, 1 CONFIRM in development) is run through the
simulated live path with a fake HTTP client; no network, placeholder key.
"""

import json

import httpx
import pytest

from eval.address import evaluate as ev
from tests.test_live_safety_gate import FAKE_KEY, LOCKED, tmp

FORBIDDEN = {"correct_clarification", "correct_rejection", "skipped_required_clarification", "false_confident_match"}


class FailingHttp:
    def __init__(self, status=None, exc=None):
        self.status, self.exc, self.calls, self.is_closed = status, exc, 0, False

    def get(self, url, params=None, **kwargs):
        self.calls += 1
        if self.exc:
            raise self.exc
        class R:
            status_code = self.status
            text = "{}"
            def json(self_inner):
                return {"code": self.status, "message": "fixture"}
        return R()


def _setup(monkeypatch, http):
    from src.config import settings
    from src.services.maps.client import vietmap_client
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", FAKE_KEY)
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    monkeypatch.setattr(ev, "APPROVAL_LEDGER", tmp("ledger") / "approvals.jsonl")
    monkeypatch.setattr(vietmap_client, "mode", "live")
    monkeypatch.setattr(vietmap_client, "api_key", FAKE_KEY)
    monkeypatch.setattr(vietmap_client, "_get_http_client", lambda: http)
    out = tmp()
    fp = ev.run_fingerprint(LOCKED, stage="resolver", split="development", map_mode="live", evaluation_mode="exploratory")
    approval = {**ev.approval_request(fp, run_id=out.name, max_requests=14), "approval_ref": f"fx-{out.name}", "approved_by": "fx"}
    return out, approval


def _records(out):
    return [json.loads(l) for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("http,category", [
    (FailingHttp(401), "PROVIDER_AUTH_ERROR"), (FailingHttp(403), "PROVIDER_AUTH_ERROR"),
    (FailingHttp(429), "PROVIDER_RATE_LIMIT"), (FailingHttp(500), "PROVIDER_SERVER_ERROR"),
    (FailingHttp(503), "PROVIDER_SERVER_ERROR"), (FailingHttp(exc=httpx.ReadTimeout("fixture")), "PROVIDER_TIMEOUT"),
])
def test_http_failures_never_become_correct_outcomes(monkeypatch, http, category):
    out, approval = _setup(monkeypatch, http)
    metrics = ev.evaluate(LOCKED, out, split="development", live=True, max_requests=14, configure=False,
                          exploratory=True, approval=approval)
    records = _records(out)
    called = [r for r in records if r.get("provider_requests")]
    assert called, "fixture must reach the provider"
    assert all(r["outcome"] == category and r["evaluation_status"] == "failed" for r in called)
    assert not any(r["outcome"] in FORBIDDEN for r in called)
    assert metrics["overall"]["infrastructure_failures"][category] == len(called)
    scored_ids = {r["case_id"] for r in records if r["outcome"] not in ev.NOT_SCORED}
    assert metrics["overall"]["with_ground_truth"] == len(scored_ids)
    assert metrics["clarify"]["bot_asked"] == len([r for r in records if r["outcome"] not in ev.NOT_SCORED
                                                  and r.get("bot_status") not in {"extracted", "confirmed"}])
    assert metrics["exploratory_scope"]["expected_action_cases"] == len(scored_ids)
    assert not set(metrics["exploratory_scope"]["expected_action_outcomes"]) & ev.PROVIDER_FAILURES


def test_resolver_api_error_without_http_events_is_a_provider_error(monkeypatch):
    monkeypatch.setattr(ev, "observe_resolver", lambda case: {"stage": "resolver", "extracted_query": case.utterance,
                        "slot": {"status": "needs_clarification"}, "tool_status": "API_ERROR", "retrieved": [], "provider_queries": []})
    out = tmp()
    metrics = ev.evaluate(LOCKED, out, split="development", configure=False, exploratory=True)
    assert {r["outcome"] for r in _records(out)} == {"PROVIDER_ERROR"}
    assert metrics["overall"]["with_ground_truth"] == 0 and metrics["clarify"]["bot_asked"] == 0


def test_admission_timeout_is_recorded_and_the_run_continues(monkeypatch):
    calls = {"n": 0}
    def observe(case):
        calls["n"] += 1
        if case.case_id == "cli-generic_chain":
            raise TimeoutError("Map admission deadline")
        return {"stage": "resolver", "extracted_query": case.utterance, "slot": {"status": "needs_clarification"},
                "tool_status": "AMBIGUOUS", "retrieved": [], "provider_queries": []}
    monkeypatch.setattr(ev, "observe_resolver", observe)
    out = tmp()
    ev.evaluate(LOCKED, out, split="development", configure=False, exploratory=True)
    by_id = {r["case_id"]: r for r in _records(out)}
    assert calls["n"] == 6 and by_id["cli-generic_chain"]["outcome"] == "PROVIDER_TIMEOUT"
    assert by_id["cli-generic_chain"]["evaluation_status"] == "failed"


def test_resume_reruns_provider_failures_instead_of_skipping_them(monkeypatch):
    state = {"fail": True, "seen": []}
    def observe(case):
        state["seen"].append(case.case_id)
        status = "API_ERROR" if state["fail"] else "AMBIGUOUS"
        return {"stage": "resolver", "extracted_query": case.utterance, "slot": {"status": "needs_clarification"},
                "tool_status": status, "retrieved": [], "provider_queries": []}
    monkeypatch.setattr(ev, "observe_resolver", observe)
    out = tmp()
    ev.evaluate(LOCKED, out, split="development", configure=False, exploratory=True)
    state.update(fail=False, seen=[])
    ev.evaluate(LOCKED, out, split="development", configure=False, exploratory=True, resume=True)
    assert len(state["seen"]) == 6        # failed cases are re-observed, none silently reused
    assert not any(r["outcome"] in ev.PROVIDER_FAILURES for r in _records(out))
