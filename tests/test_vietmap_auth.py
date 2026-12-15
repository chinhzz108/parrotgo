"""PR-06H: Vietmap authentication path, verified offline (fake HTTP, placeholder keys, no network).

None of these tests can reach the live branch of scripts/run_exploratory_live.sh: wrapper tests
either use --check-only or stop on key-format validation before the evaluator starts.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from eval.address import evaluate as ev

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts/run_exploratory_live.sh"
SMOKE = ROOT / "reports/pilot-v4/pr-06h/auth-smoke.locked.jsonl"
SMOKE_SHA = "f98c4346f977bc589e46f831a2cf87965f633f6dec629efd588c60223ad77f77"
PLACEHOLDER = "placeholderKEY0123456789abcdef"   # not a credential


def tmp(prefix="auth") -> Path:
    path = ROOT / ".tmp" / "auth-tests" / f"{prefix}-{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=True)
    return path


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class RecordingHttp:
    def __init__(self, status=200):
        self.status, self.calls, self.is_closed = status, [], False

    def get(self, url, params=None, headers=None, **kwargs):
        self.calls.append({"url": url, "params": dict(params or {}), "headers": headers})
        if self.status != 200:
            return Resp(self.status, {"code": "UNAUTHORIZED", "message": f"invalid apikey {params.get('apikey')}"})
        if "autocomplete" in url:
            return Resp(200, [{"ref_id": "r1", "name": "Lotte Center Hà Nội", "display": "54 Liễu Giai, Hà Nội", "city": "Hà Nội"}])
        return Resp(200, {"lat": 21.03235, "lng": 105.8126, "display": "54 Liễu Giai, Hà Nội", "city": "Hà Nội"})


def _client(monkeypatch, key, status=200):
    from src.config import settings
    from src.services.maps.client import VietmapClient
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    client = VietmapClient(mode="live", api_key=key)
    http = RecordingHttp(status)
    monkeypatch.setattr(client, "_get_http_client", lambda: http)
    return client, http


def test_key_is_sent_only_as_apikey_query_parameter_exactly(monkeypatch):
    client, http = _client(monkeypatch, PLACEHOLDER)
    client.resolve_address("Lotte Center Hà Nội")
    assert [c["url"] for c in http.calls] == ["https://maps.vietmap.vn/api/autocomplete/v4", "https://maps.vietmap.vn/api/place/v4"]
    for call in http.calls:
        assert call["params"]["apikey"] == PLACEHOLDER          # byte-exact, no stripping or quoting
        assert call["headers"] is None                           # no Authorization header is used
        assert sum(PLACEHOLDER in str(v) for v in call["params"].values()) == 1


def test_client_does_not_sanitize_so_a_quoted_or_padded_key_reaches_vietmap_as_is(monkeypatch):
    # Documents why the wrapper validates format: a key with quotes/whitespace would be sent verbatim -> 401.
    client, http = _client(monkeypatch, f'"{PLACEHOLDER}" ')
    client.resolve_address("Lotte Center Hà Nội")
    assert http.calls[0]["params"]["apikey"] == f'"{PLACEHOLDER}" '


def test_401_is_one_request_no_retry_and_error_is_recorded_redacted(monkeypatch):
    from src.services import vietmap_v4
    client, http = _client(monkeypatch, PLACEHOLDER, status=401)
    budget = ev.RequestBudget(5)
    monkeypatch.setattr(vietmap_v4, "_EVAL_REQUEST_BUDGET", budget)
    result = client.resolve_address("Lotte Center Hà Nội")
    assert result["tool_status"] == "API_ERROR" and len(http.calls) == 1 and budget.actual == 1
    event = budget.events[0]
    assert event["status_code"] == 401 and "UNAUTHORIZED" in event["error"]
    assert PLACEHOLDER not in json.dumps(budget.events) and "apikey=" not in json.dumps(budget.events)


def test_error_summary_redacts_key_and_long_tokens():
    from src.services.vietmap_v4 import _eval_error_summary
    resp = Resp(401, {"code": 401, "message": f"key {PLACEHOLDER} rejected; token abcdefghijklmnopqrstuvwxyz0123"})
    text = _eval_error_summary(resp, PLACEHOLDER)
    assert PLACEHOLDER not in text and "abcdefghijklmnopqrstuvwxyz0123" not in text and "code=401" in text


def test_disable_dotenv_keeps_process_key_and_ignores_dotenv_file():
    code = ("import os; from src.config import settings; "
            "print(json.dumps({'key_ok': settings.VIETMAP_API_KEY == os.environ['VIETMAP_API_KEY'], "
            "'gemini_from_dotenv': bool(settings.__dict__.get('GEMINI_API_KEY'))}))")
    env = {k: v for k, v in os.environ.items() if not re.search(r"(KEY|TOKEN|SECRET)", k)}
    env.update({"PARROTGO_DISABLE_DOTENV": "1", "VIETMAP_API_KEY": PLACEHOLDER, "MAP_MODE": "mock", "LLM_MODE": "mock",
                "RAG_ENABLED": "false"})
    out = subprocess.run([sys.executable, "-c", "import json; " + code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result == {"key_ok": True, "gemini_from_dotenv": False}


def test_wrapper_launcher_passes_exact_key_via_stdin_not_argv(tmp_path):
    # Run the wrapper's own -c launcher against a stub evaluator: proves the bytes that arrive, without network.
    text = WRAPPER.read_text(encoding="utf-8")
    launcher = re.search(r"\"\$PY\" -c '\n(.*?)\n' --cases", text, re.S).group(1)
    stub = tmp_path / "eval" / "address"
    stub.mkdir(parents=True)
    (tmp_path / "eval" / "__init__.py").write_text("")
    (stub / "__init__.py").write_text("")
    (stub / "evaluate.py").write_text(
        "import hashlib, json, os, sys\n"
        "def main(argv):\n"
        "    k = os.environ.get('VIETMAP_API_KEY', '')\n"
        "    print(json.dumps({'sha': hashlib.sha256(k.encode()).hexdigest(), 'in_argv': any(k in a for a in sys.argv)}))\n")
    env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
    run = subprocess.run(["bash", "-c", f"printf '%s\\n' \"$K\" | env -u K {sys.executable} -c \"$L\" --cases x"],
                         cwd=tmp_path, env={**env, "K": PLACEHOLDER, "L": launcher}, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    got = json.loads(run.stdout.strip())
    assert got == {"sha": hashlib.sha256(PLACEHOLDER.encode()).hexdigest(), "in_argv": False}


def _signed_smoke_approval(path: Path, **over):
    approval = {"approval_ref": "fixture-auth", "approved_by": "fixture", "provider": "vietmap_v4", "dataset_sha256": SMOKE_SHA,
                "address_verification_enabled": True, "environment": "staging", "max_requests": 2,
                "run_id": "exploratory-auth-smoke-01", "stage": "resolver", "split": "development",
                "evaluation_mode": "exploratory", **over}
    path.write_text(json.dumps(approval), encoding="utf-8")
    return path


def test_auth_smoke_profile_dataset_and_check_only():
    assert hashlib.sha256(SMOKE.read_bytes()).hexdigest() == SMOKE_SHA
    assert [json.loads(l)["case_id"] for l in SMOKE.read_text(encoding="utf-8").splitlines()] == ["cli-building_floor"]
    approval = _signed_smoke_approval(tmp() / "a.json")
    env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
    run = subprocess.run(["bash", str(WRAPPER), "--profile", "auth-smoke", "--check-only", str(approval)],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode == 0, run.stderr
    assert "auth-smoke" in run.stdout and "ceiling 2" in run.stdout


@pytest.mark.parametrize("bad", [f'"{PLACEHOLDER}"', f"{PLACEHOLDER} ", f"{PLACEHOLDER}\r", "short", f"{PLACEHOLDER}#x"])
def test_wrapper_refuses_malformed_key_before_starting_the_evaluator(bad):
    approval = _signed_smoke_approval(tmp() / "a.json")
    metrics = ROOT / ".tmp/exploratory-auth-smoke-01/metrics.json"
    before = hashlib.sha256(metrics.read_bytes()).hexdigest() if metrics.exists() else None
    env = {**os.environ, "VIETMAP_API_KEY": bad}
    run = subprocess.run(["bash", str(WRAPPER), "--profile", "auth-smoke", "--key-source", "shell", str(approval)], stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode != 0 and "unexpected format" in run.stderr and "from shell" in run.stderr
    assert bad.strip() not in run.stdout + run.stderr or bad == "short" and "short" not in run.stdout
    after = hashlib.sha256(metrics.read_bytes()).hexdigest() if metrics.exists() else None
    assert after == before   # the wrapper neither created nor changed run metrics


def test_wrapper_never_reports_an_older_runs_metrics_as_new():
    text = WRAPPER.read_text(encoding="utf-8")
    assert 'before="$(shasum -a 256 "$metrics"' in text and 'after="$(shasum -a 256 "$metrics"' in text
    assert "No new metrics" in text and "from an EARLIER run" in text


def test_wrapper_reports_key_source_name_only():
    text = WRAPPER.read_text(encoding="utf-8")
    assert 'echo "key source: $key_source (value not shown)" >&2' in text
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    assert "<<<" not in code and not re.search(r"echo [^\n]*\$key\b", code)


def test_old_development_approval_is_refused_for_the_smoke_run():
    old = {"approval_ref": "PARROTGO-VIETMAP-DEV-20261016-02", "approved_by": "fixture", "provider": "vietmap_v4",
           "dataset_sha256": "fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b",
           "address_verification_enabled": True, "environment": "staging", "max_requests": 14,
           "run_id": "exploratory-live-01-development", "stage": "resolver", "split": "development", "evaluation_mode": "exploratory"}
    path = tmp() / "old.json"
    path.write_text(json.dumps(old), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
    run = subprocess.run(["bash", str(WRAPPER), "--profile", "auth-smoke", "--check-only", str(path)],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    assert run.returncode != 0 and "dataset_sha256" in run.stderr and "run_id" in run.stderr and "max_requests" in run.stderr


def test_simulated_smoke_run_calls_autocomplete_then_place_within_2(monkeypatch):
    from src.config import settings
    from src.services.maps.client import vietmap_client
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", PLACEHOLDER)
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    monkeypatch.setattr(ev, "APPROVAL_LEDGER", tmp("ledger") / "approvals.jsonl")
    http = RecordingHttp()
    monkeypatch.setattr(vietmap_client, "mode", "live")
    monkeypatch.setattr(vietmap_client, "api_key", PLACEHOLDER)
    monkeypatch.setattr(vietmap_client, "_get_http_client", lambda: http)
    out = tmp("exploratory-auth-smoke")
    fp = ev.run_fingerprint(SMOKE, stage="resolver", split="development", map_mode="live", evaluation_mode="exploratory")
    approval = {**ev.approval_request(fp, run_id=out.name, max_requests=2), "approval_ref": "fx", "approved_by": "fx"}
    metrics = ev.evaluate(SMOKE, out, split="development", live=True, max_requests=2, configure=False,
                          exploratory=True, approval=approval)
    assert [c["url"] for c in http.calls] == ["https://maps.vietmap.vn/api/autocomplete/v4", "https://maps.vietmap.vn/api/place/v4"]
    assert metrics["meta"]["live_guard"]["actual_requests"] == 2 <= metrics["meta"]["live_guard"]["max_requests"]
