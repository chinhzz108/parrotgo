#!/usr/bin/env bash
# Approved Vietmap evaluation runs behind the evaluator's approval gate.
#
#   scripts/run_exploratory_live.sh [--profile NAME] [--run-id ID] --check-only APPROVAL_FILE
#   scripts/run_exploratory_live.sh --key-source SOURCE --verify-key-only     (format check only; no approval, no request)
#   scripts/run_exploratory_live.sh [--profile NAME] [--run-id ID] --key-source SOURCE APPROVAL_FILE
#
# Profiles (dataset, locked SHA, split, ceiling are fixed per profile):
#   exploratory-dev  PR-06G 6 development cases, 14 requests (default; run ID exploratory-live-01-development)
#   auth-smoke       PR-06H 1 development case, 2 requests (authentication smoke test; run ID exploratory-auth-smoke-01)
# --run-id picks a NEW output directory .tmp/<ID> (must contain "exploratory"); a run ID that already had a live run is refused.
#
# Calls the paid Vietmap API only without --check-only, and only after the owner has signed the approval.
# The key is never printed, never put on a command line and never written to disk; .env is not read.
# Key source must be given explicitly with --key-source (no automatic fallback; unknown source -> stop):
#   shell         VIETMAP_API_KEY already exported in this shell
#   env-file      the single VIETMAP_API_KEY line of the local .env (read with bash builtins, never sourced)
#   keychain      macOS Keychain item "parrotgo-vietmap-eval" (account $USER)
#   hidden-input  typed at a hidden prompt
# Only the source NAME is reported. Missing, duplicated or malformed key -> stop before any request.
# Emergency stop: Ctrl-C (the evaluator stops before its next request and releases its lock).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
profile="exploratory-dev"
run_id=""
check_only=0
verify_key_only=0
key_source=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile) profile="${2:?--profile needs a name}"; shift 2 ;;
    --run-id) run_id="${2:?--run-id needs an ID}"; shift 2 ;;
    --check-only) check_only=1; shift ;;
    --verify-key-only) verify_key_only=1; shift ;;
    --key-source) key_source="${2:?--key-source needs shell|env-file|keychain|hidden-input}"; shift 2 ;;
    -*) echo "STOP: unknown option $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
if [[ $verify_key_only -eq 1 ]]; then APPROVAL="${1:-}"; else
APPROVAL="${1:?usage: $0 [--profile NAME] [--run-id ID] [--check-only|--verify-key-only] --key-source SOURCE APPROVAL_FILE}"; fi

case "$profile" in
  exploratory-dev)
    CASES="reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl"
    SHA="fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b"
    MAX=14; default_run="exploratory-live-01-development" ;;
  auth-smoke)
    CASES="reports/pilot-v4/pr-06h/auth-smoke.locked.jsonl"
    SHA="f98c4346f977bc589e46f831a2cf87965f633f6dec629efd588c60223ad77f77"
    MAX=2; default_run="exploratory-auth-smoke-01" ;;
  *) echo "STOP: unknown profile $profile" >&2; exit 2 ;;
esac
run_id="${run_id:-$default_run}"
[[ "$run_id" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || { echo "STOP: invalid run ID" >&2; exit 2; }
OUT=".tmp/$run_id"
cd "$ROOT"

fail() { echo "STOP: $*" >&2; exit 1; }

load_key() {
# The key source must be named explicitly; there is no automatic fallback, so the source is never ambiguous.
[[ -n "$key_source" ]] || fail "key source not specified (--key-source shell|env-file|keychain|hidden-input); no request sent"
key=""
case "$key_source" in
  shell)
    key="${VIETMAP_API_KEY:-}" ;;
  env-file)
    # Reads ONLY the VIETMAP_API_KEY line of $ROOT/.env with bash builtins: the file is not sourced,
    # no external process sees the value, nothing is written. Several matching lines -> ambiguous -> stop.
    env_file="$ROOT/.env"
    [[ -f "$env_file" && -r "$env_file" ]] || fail "env-file: $env_file not readable; no request sent"
    matches=0
    re='^[[:space:]]*(export[[:space:]]+)?VIETMAP_API_KEY[[:space:]]*=(.*)$'
    while IFS= read -r line || [[ -n "$line" ]]; do
      if [[ "$line" =~ $re ]]; then
        matches=$((matches + 1))
        key="${BASH_REMATCH[2]}"
      fi
    done < "$env_file"
    [[ "x" =~ x ]]   # overwrite BASH_REMATCH so the value does not linger there
    line=""
    [[ $matches -eq 1 ]] || { key=""; fail "env-file: expected exactly one VIETMAP_API_KEY line, found $matches; no request sent"; }
    key="${key%$'\r'}"
    if [[ "$key" == \"*\" || "$key" == \'*\' ]]; then key="${key:1:${#key}-2}"; fi ;;
  keychain)
    command -v security >/dev/null 2>&1 || fail "keychain: macOS security tool not available; no request sent"
    key="$(security find-generic-password -s parrotgo-vietmap-eval -a "$USER" -w 2>/dev/null || true)" ;;
  hidden-input)
    [[ -t 0 ]] || fail "hidden-input needs an interactive terminal; no request sent"
    read -rs -p "Vietmap API key (hidden): " key </dev/tty; echo >&2 ;;
  *) fail "unknown key source $key_source; no request sent" ;;
esac
[[ -n "$key" ]] || fail "VIETMAP_API_KEY missing from $key_source; no request sent"
# Quotes, spaces, CR, inline comments or other characters are not part of a Vietmap key; refuse rather than send them.
[[ "$key" =~ ^[A-Za-z0-9_-]{16,128}$ ]] || { key=""; fail "key from $key_source has an unexpected format (quotes/whitespace/characters); no request sent"; }
[[ "x" =~ x ]]
echo "key source: $key_source (value not shown)" >&2
}

if [[ $verify_key_only -eq 1 ]]; then
  # Reads the named key source and checks only its format. No approval, no evaluator, no request.
  load_key
  key=""
  echo "verify-key-only OK: key source $key_source, format valid (16-128 of A-Za-z0-9_-). Value not shown. No request sent."
  exit 0
fi


[[ -f "$CASES" ]] || fail "dataset $CASES not found"
actual_sha="$(shasum -a 256 "$CASES" | cut -d' ' -f1)"
[[ "$actual_sha" == "$SHA" ]] || fail "dataset SHA $actual_sha != locked $SHA"
[[ -f "$APPROVAL" ]] || fail "approval file $APPROVAL not found"

"$PY" - "$APPROVAL" "$SHA" "$run_id" "$MAX" <<'PY' || exit 1
import json, sys
path, sha, run_id, ceiling = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
a = json.load(open(path, encoding="utf-8"))
problems = [f"{k} is empty" for k in ("approval_ref", "approved_by") if not str(a.get(k) or "").strip()]
if a.get("dataset_sha256") != sha:
    problems.append("dataset_sha256 does not match the locked dataset")
if a.get("run_id") != run_id:
    problems.append(f"run_id must be {run_id}")
if a.get("max_requests") != ceiling:
    problems.append(f"max_requests must be {ceiling}")
for key, want in (("provider", "vietmap_v4"), ("address_verification_enabled", True), ("environment", "staging"),
                  ("evaluation_mode", "exploratory"), ("split", "development"), ("stage", "resolver")):
    if a.get(key) != want:
        problems.append(f"{key} must be {want!r} (found {a.get(key)!r})")
if problems:
    sys.exit("STOP: approval: " + "; ".join(problems))
PY
# The evaluator re-checks every binding (provider, flag, environment, mode, split, single use) before any request.

if [[ $check_only -eq 1 ]]; then
  echo "check-only OK: profile $profile, dataset SHA, approval fields, run_id $run_id, ceiling $MAX. No key read, no request sent."
  exit 0
fi

load_key

metrics="$OUT/metrics.json"
before="absent"; [[ -f "$metrics" ]] && before="$(shasum -a 256 "$metrics" | cut -d' ' -f1)"

trap 'echo; echo "Interrupted: evaluator stops before its next request. Check $OUT/metrics.json if written." >&2' INT TERM
status=0
# printf is a builtin: the key travels through a pipe (bash 3.2 here-strings would write a temp file).
printf '%s\n' "$key" | env -u VIETMAP_API_KEY \
  PARROTGO_DISABLE_DOTENV=1 MAP_MODE=live APP_ENV=local LLM_MODE=mock RAG_ENABLED=false \
  ADDRESS_VERIFICATION_ENABLED=true PARROTGO_EVAL_ENVIRONMENT=staging PARROTGO_EVAL_ALLOW_LIVE=1 \
  "$PY" -c '
import os, sys
os.environ["VIETMAP_API_KEY"] = sys.stdin.readline().rstrip("\n")
sys.path.insert(0, os.getcwd())
from eval.address.evaluate import main
main(sys.argv[1:])
' --cases "$CASES" --out "$OUT" --stage resolver --split development --exploratory --live \
    --max-requests "$MAX" --approval-file "$APPROVAL" || status=$?
unset key VIETMAP_API_KEY

after="absent"; [[ -f "$metrics" ]] && after="$(shasum -a 256 "$metrics" | cut -d' ' -f1)"
if [[ "$after" == "absent" || "$after" == "$before" ]]; then
  # Never present an older run's numbers as this run's result.
  echo "No new metrics: the evaluator stopped before writing results (exit $status). Any $metrics present is from an EARLIER run." >&2
else
  "$PY" - "$metrics" <<'PY'
import collections, json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
g = m["meta"]["live_guard"]
ev = g["request_events"]
print(f"run generated_at {m['meta']['generated_at']}; approval {(g.get('approval') or {}).get('approval_ref')}")
print(f"HTTP requests: {g['actual_requests']} / ceiling {g['max_requests']}; stop: {g['stop_reason'] or 'none'}")
print("by endpoint:", dict(collections.Counter(e["endpoint"] for e in ev)))
print("by status:", dict(collections.Counter(str(e.get("status_code", e.get("status"))) for e in ev)))
errors = sorted({e["error"] for e in ev if e.get("error")})
if errors:
    print("provider errors (redacted):", errors)
print(m.get("disclaimer"))
PY
fi
exit $status
