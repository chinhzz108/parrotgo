"""PR-06G final safety gate: the development exploratory live run, simulated fully offline.

No real key and no network: the Vietmap HTTP client is replaced by a fake that records calls.
The key value used here is a placeholder, not a credential.
"""

import hashlib
import json
import os
import subprocess
import uuid
from pathlib import Path

import pytest

from eval.address import evaluate as ev

ROOT = Path(__file__).resolve().parents[1]
LOCKED = ROOT / "reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl"
SHA = "fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b"
DEV = {"cli-regional_word", "cli-generic_chain", "cli-ambiguous_city", "cli-building_floor", "cli-fake", "cli-conflict"}
HOLDOUT = {"cli-old_province", "cli-coffee_chain"}
FAKE_KEY = "placeholder-not-a-key"
# Raw utterances whose first (specific) query is made to miss, forcing the fallback query.
MISS_FIRST = ("hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội", "số 999999 đường Không Tồn Tại XYZ, Hà Nội")


def tmp(prefix="exploratory-gate") -> Path:
    path = ROOT / ".tmp" / "live-gate-tests" / f"{prefix}-{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=True)
    return path


class FakeResponse:
    def __init__(self, body):
        self.status_code, self._body = 200, body

    def json(self):
        return self._body


class FakeHttp:
    """Worst realistic path: first query misses for fallback cases, otherwise one candidate + Place detail."""

    def __init__(self):
        self.calls = []
        self.is_closed = False

    def get(self, url, params=None, **kwargs):
        assert url.startswith("https://maps.vietmap.vn/api/"), url   # only the Vietmap endpoints
        assert params.get("apikey") == FAKE_KEY
        self.calls.append(url.rsplit("/", 2)[-2])
        if "autocomplete" in url:
            if params["text"] in MISS_FIRST:
                return FakeResponse([])
            return FakeResponse([{"ref_id": f"ref-{len(self.calls)}", "name": params["text"].split(",")[0],
                                  "display": params["text"], "city": "Hà Nội", "boundaries": []}])
        return FakeResponse({"lat": 21.03235, "lng": 105.8126, "display": "Hà Nội", "city": "Hà Nội"})


def _live_env(monkeypatch, *, max_requests):
    from src.config import settings
    from src.services.maps.client import vietmap_client
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", FAKE_KEY)
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    monkeypatch.setattr(ev, "APPROVAL_LEDGER", tmp("ledger") / "approvals.jsonl")
    http = FakeHttp()
    monkeypatch.setattr(vietmap_client, "mode", "live")
    monkeypatch.setattr(vietmap_client, "api_key", FAKE_KEY)
    monkeypatch.setattr(vietmap_client, "_get_http_client", lambda: http)
    out = tmp()
    fp = ev.run_fingerprint(LOCKED, stage="resolver", split="development", map_mode="live", evaluation_mode="exploratory")
    approval = {**ev.approval_request(fp, run_id=out.name, max_requests=max_requests),
                "approval_ref": f"fixture-{out.name}", "approved_by": "fixture"}
    return http, out, approval


def test_dataset_sha_and_split_membership():
    assert hashlib.sha256(LOCKED.read_bytes()).hexdigest() == SHA
    cases = [json.loads(l) for l in LOCKED.read_text(encoding="utf-8").splitlines()]
    assert {c["case_id"] for c in cases if c["split"] == "development"} == DEV
    assert {c["case_id"] for c in cases if c["split"] == "holdout"} == HOLDOUT
    pre = ev.evaluate(LOCKED, tmp("exploratory-pre"), split="development", exploratory=True, dry_run=True,
                      plan_live=True, configure=False)["meta"]["preflight"]
    assert set(pre["to_run"]) == DEV and not set(pre["to_run"]) & HOLDOUT


def test_simulated_live_run_stays_within_14_and_touches_only_vietmap(monkeypatch):
    http, out, approval = _live_env(monkeypatch, max_requests=14)
    metrics = ev.evaluate(LOCKED, out, split="development", live=True, max_requests=14, configure=False,
                          exploratory=True, approval=approval)
    guard = metrics["meta"]["live_guard"]
    assert len(http.calls) == guard["actual_requests"] <= 14
    assert {r["case_id"] for r in (json.loads(l) for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines())} == DEV
    assert metrics["evaluation_mode"] == "exploratory" and "NOT real-world" in metrics["disclaimer"]
    assert FAKE_KEY not in (out / "metrics.json").read_text(encoding="utf-8")       # key never written
    assert FAKE_KEY not in (out / "results.jsonl").read_text(encoding="utf-8")
    assert not list(out.glob("*.sqlite3"))                                          # resolver stage: no booking DB


def test_budget_exhaustion_writes_partial_report_and_never_sends_request_15(monkeypatch):
    http, out, approval = _live_env(monkeypatch, max_requests=5)
    metrics = ev.evaluate(LOCKED, out, split="development", live=True, max_requests=5, configure=False,
                          exploratory=True, approval=approval)
    guard = metrics["meta"]["live_guard"]
    assert len(http.calls) == guard["actual_requests"] == 5 and "exhausted" in guard["stop_reason"]
    records = [json.loads(l) for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["case_id"] for r in records} == DEV                                   # every case accounted for
    assert any(r["outcome"] == "NOT_EVALUATED" for r in records)
    assert json.loads((out / "checkpoint.json").read_text(encoding="utf-8"))["status"] == "partial"
    assert metrics["overall"]["with_ground_truth"] == sum(r["outcome"] != "NOT_EVALUATED" for r in records)


@pytest.mark.parametrize("field,value", [("dataset_sha256", "0" * 64), ("provider", "other"), ("address_verification_enabled", False),
                                         ("run_id", "other-run"), ("environment", "local"), ("max_requests", 13)])
def test_mismatched_approval_stops_before_first_request(monkeypatch, field, value):
    http, out, approval = _live_env(monkeypatch, max_requests=14)
    with pytest.raises(ValueError):
        ev.evaluate(LOCKED, out, split="development", live=True, max_requests=14, configure=False,
                    exploratory=True, approval={**approval, field: value})
    assert http.calls == [] and not (out / "results.jsonl").exists()


def test_missing_key_stops_before_any_import_or_request(monkeypatch):
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.delenv("VIETMAP_API_KEY", raising=False)
    with pytest.raises(ValueError, match="VIETMAP_API_KEY"):
        ev.configure_environment(tmp(), live=True, max_requests=14)


def test_configure_keeps_process_key_and_isolates_everything_else(monkeypatch):
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", FAKE_KEY)
    for key in ("PARROTGO_DISABLE_DOTENV", "MAP_MODE", "LLM_MODE", "RAG_ENABLED", "DASHBOARD_ENABLED", "APP_ENV",
                "PERSISTENT_DB_PATH", "ADMISSION_DB_PATH", "GEO_DATA_PATH", "CUSTOMER_AUTH_ENABLED"):
        monkeypatch.setenv(key, os.environ.get(key, ""))   # restored by monkeypatch after the test
    out = tmp()
    ev.configure_environment(out, live=True, max_requests=14)
    assert os.environ["VIETMAP_API_KEY"] == FAKE_KEY and os.environ["PARROTGO_DISABLE_DOTENV"] == "1"
    assert os.environ["MAP_MODE"] == "live" and os.environ["APP_ENV"] == "local" and os.environ["DASHBOARD_ENABLED"] == "false"
    for key in ("PERSISTENT_DB_PATH", "ADMISSION_DB_PATH", "GEO_DATA_PATH"):
        assert Path(os.environ[key]).is_relative_to(ROOT / ".tmp")


def test_wrapper_check_only_validates_without_key_or_network():
    out = tmp()
    approval = out / "approval.json"
    approval.write_text(json.dumps({"approval_ref": "", "dataset_sha256": SHA}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
    run = subprocess.run(["bash", str(ROOT / "scripts/run_exploratory_live.sh"), "--check-only", str(approval)],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode != 0 and "approval_ref" in run.stderr
    approval.write_text(json.dumps({"approval_ref": "fixture", "approved_by": "fixture", "dataset_sha256": SHA,
                                    "run_id": "exploratory-live-01-development", "max_requests": 14,
                                    "provider": "vietmap_v4", "address_verification_enabled": True, "environment": "staging",
                                    "evaluation_mode": "exploratory", "split": "development", "stage": "resolver"}), encoding="utf-8")
    run = subprocess.run(["bash", str(ROOT / "scripts/run_exploratory_live.sh"), "--check-only", str(approval)],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode == 0, run.stderr
    assert "check-only" in run.stdout and FAKE_KEY not in run.stdout + run.stderr


def test_wrapper_never_writes_key_to_temp_file_or_argv():
    text = (ROOT / "scripts/run_exploratory_live.sh").read_text(encoding="utf-8")
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    assert "<<<" not in code                      # bash 3.2 here-strings are backed by a temp file
    assert "printf '%s\\n' \"$key\" | env -u VIETMAP_API_KEY" in code   # builtin -> pipe, no external argv
    assert "set -x" not in code and "echo \"$key\"" not in code and "echo $key" not in code


def test_git_metadata_subprocess_does_not_inherit_the_key(monkeypatch):
    seen = {}
    def fake_run(cmd, **kwargs):
        seen["env"] = kwargs.get("env")
        class R: stdout = "x"
        return R()
    monkeypatch.setenv("VIETMAP_API_KEY", FAKE_KEY)
    monkeypatch.setattr(ev.subprocess, "run", fake_run)
    ev._git()
    assert seen["env"] is not None and "VIETMAP_API_KEY" not in seen["env"]


def test_wrapper_check_only_rejects_flag_off_or_local_approval():
    out = tmp()
    approval = out / "approval.json"
    approval.write_text(json.dumps({"approval_ref": "fixture", "approved_by": "fixture", "dataset_sha256": SHA,
                                    "run_id": "exploratory-live-01-development", "max_requests": 14, "provider": "vietmap_v4",
                                    "address_verification_enabled": False, "environment": "local",
                                    "evaluation_mode": "exploratory", "split": "development", "stage": "resolver"}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
    run = subprocess.run(["bash", str(ROOT / "scripts/run_exploratory_live.sh"), "--check-only", str(approval)],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode != 0
    assert "address_verification_enabled" in run.stderr and "environment" in run.stderr
