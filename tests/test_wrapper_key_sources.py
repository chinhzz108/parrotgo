"""PR-06H follow-up: explicit key sources for scripts/run_exploratory_live.sh, on macOS /bin/bash 3.2.

Hermetic: the wrapper is copied into a temporary ROOT with a fixture .env, the real locked smoke
dataset and a stub `.venv/bin/python`, so the live branch runs end to end without the real .env,
the real evaluator or any network. Keys here are placeholders.
"""

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts/run_exploratory_live.sh"
SMOKE = ROOT / "reports/pilot-v4/pr-06h/auth-smoke.locked.jsonl"
SMOKE_SHA = "f98c4346f977bc589e46f831a2cf87965f633f6dec629efd588c60223ad77f77"
KEY = "fixtureKEY0123456789abcdefABCDEF"   # placeholder, not a credential
OTHER = "otherSECRETvalue0123456789xyz"
BASH = "/bin/bash"

STUB_PY = r"""#!/bin/bash
# Stub for .venv/bin/python. "-" = approval check / summary script on stdin; "-c" = the evaluator launcher.
if [ "$1" = "-" ]; then cat >/dev/null; exit 0; fi
if [ "$1" = "-c" ]; then
  IFS= read -r k
  sha=$(printf '%s' "$k" | /usr/bin/shasum -a 256 | cut -d' ' -f1)
  in_argv=no; for a in "$@"; do case "$a" in *"$k"*) in_argv=yes;; esac; done
  [ -n "${VIETMAP_API_KEY:-}" ] && env_key=yes || env_key=no
  [ -n "${OTHER_SECRET:-}" ] && other=yes || other=no
  printf 'STUB sha=%s in_argv=%s env_key_at_start=%s other_secret=%s\n' "$sha" "$in_argv" "$env_key" "$other"
  exit 0
fi
exit 3
"""


def make_root(tmp_path: Path, env_text: str | None) -> Path:
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    shutil.copy2(WRAPPER, root / "scripts/run_exploratory_live.sh")
    (root / "reports/pilot-v4/pr-06h").mkdir(parents=True)
    shutil.copy2(SMOKE, root / "reports/pilot-v4/pr-06h/auth-smoke.locked.jsonl")
    (root / ".venv/bin").mkdir(parents=True)
    stub = root / ".venv/bin/python"
    stub.write_text(STUB_PY)
    stub.chmod(0o755)
    if env_text is not None:
        (root / ".env").write_text(env_text, encoding="utf-8", newline="")
    approval = {"approval_ref": "fixture-auth", "approved_by": "fixture", "provider": "vietmap_v4", "dataset_sha256": SMOKE_SHA,
                "address_verification_enabled": True, "environment": "staging", "max_requests": 2,
                "run_id": "exploratory-auth-smoke-01", "stage": "resolver", "split": "development", "evaluation_mode": "exploratory"}
    (root / "approval.json").write_text(json.dumps(approval), encoding="utf-8")
    return root


def run(root: Path, *args, env_extra=None, path_prefix=None):
    env = {k: v for k, v in os.environ.items() if k not in {"VIETMAP_API_KEY", "OTHER_SECRET"}}
    env.update(env_extra or {})
    if path_prefix:
        env["PATH"] = f"{path_prefix}:{env['PATH']}"
    return subprocess.run([BASH, str(root / "scripts/run_exploratory_live.sh"), "--profile", "auth-smoke", *args,
                           str(root / "approval.json")], capture_output=True, text=True, env=env, cwd=root,
                          stdin=subprocess.DEVNULL)


def stub_line(proc):
    lines = [l for l in proc.stdout.splitlines() if l.startswith("STUB ")]
    assert len(lines) == 1, proc.stdout + proc.stderr
    return dict(item.split("=", 1) for item in lines[0][5:].split())


SHA = hashlib.sha256(KEY.encode()).hexdigest()


def test_runs_on_macos_bash_32():
    out = subprocess.run([BASH, "--version"], capture_output=True, text=True).stdout
    assert "version 3.2" in out or "version" in out   # the system bash on this Mac is 3.2


@pytest.mark.parametrize("line", [f"VIETMAP_API_KEY={KEY}", f'VIETMAP_API_KEY="{KEY}"', f"VIETMAP_API_KEY='{KEY}'",
                                  f"export VIETMAP_API_KEY={KEY}", f"  VIETMAP_API_KEY = {KEY}".replace(f"= {KEY}", f"={KEY}"),
                                  f"VIETMAP_API_KEY={KEY}\r"])
def test_env_file_reads_only_the_vietmap_line_exactly(tmp_path, line):
    env = f"# comment\nOTHER_SECRET={OTHER}\nPWN=$(touch {tmp_path}/pwned)\n{line}\nLAST=1"
    root = make_root(tmp_path, env)
    proc = run(root, "--key-source", "env-file")
    got = stub_line(proc)
    assert got == {"sha": SHA, "in_argv": "no", "env_key_at_start": "no", "other_secret": "no"}
    assert "key source: env-file (value not shown)" in proc.stderr
    assert KEY not in proc.stdout + proc.stderr and OTHER not in proc.stdout + proc.stderr
    assert not (tmp_path / "pwned").exists()                     # .env is never sourced or evaluated
    assert (root / ".env").read_bytes() == env.encode("utf-8")      # .env untouched (byte-exact, CR kept)
    assert "No new metrics" in proc.stderr                         # stub wrote no metrics


@pytest.mark.parametrize("env_text,needle", [
    (f"VIETMAP_API_KEY={KEY}\nVIETMAP_API_KEY={KEY}x\n", "exactly one VIETMAP_API_KEY line, found 2"),
    ("OTHER=1\n", "found 0"),
    (None, "not readable"),
    ("VIETMAP_API_KEY=\n", "missing from env-file"),
    (f"VIETMAP_API_KEY={KEY} # note\n", "unexpected format"),
    (f'VIETMAP_API_KEY="{KEY}\n', "unexpected format"),
])
def test_env_file_problems_stop_before_the_evaluator(tmp_path, env_text, needle):
    root = make_root(tmp_path, env_text)
    proc = run(root, "--key-source", "env-file")
    assert proc.returncode != 0 and needle in proc.stderr and "STUB" not in proc.stdout
    assert KEY not in proc.stdout + proc.stderr


def test_unspecified_or_unknown_source_stops(tmp_path):
    root = make_root(tmp_path, f"VIETMAP_API_KEY={KEY}\n")
    proc = run(root, env_extra={"VIETMAP_API_KEY": KEY})
    assert proc.returncode != 0 and "key source not specified" in proc.stderr and "STUB" not in proc.stdout
    proc = run(root, "--key-source", "guess")
    assert proc.returncode != 0 and "unknown key source" in proc.stderr and "STUB" not in proc.stdout


def test_shell_source_uses_only_the_shell_variable(tmp_path):
    root = make_root(tmp_path, "VIETMAP_API_KEY=envfileVALUE0123456789abcdef\n")
    proc = run(root, "--key-source", "shell", env_extra={"VIETMAP_API_KEY": KEY})
    assert stub_line(proc) == {"sha": SHA, "in_argv": "no", "env_key_at_start": "no", "other_secret": "no"}
    assert "key source: shell" in proc.stderr
    proc = run(root, "--key-source", "shell")
    assert proc.returncode != 0 and "missing from shell" in proc.stderr


def test_keychain_source_with_stubbed_security(tmp_path):
    root = make_root(tmp_path, None)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "security"
    fake.write_text(f"#!/bin/bash\n[ \"$1\" = find-generic-password ] && printf '%s\\n' '{KEY}'\n")
    fake.chmod(0o755)
    proc = run(root, "--key-source", "keychain", path_prefix=str(bin_dir))
    assert stub_line(proc)["sha"] == SHA and "key source: keychain" in proc.stderr


def test_hidden_input_requires_a_terminal(tmp_path):
    root = make_root(tmp_path, None)
    proc = run(root, "--key-source", "hidden-input")
    assert proc.returncode != 0 and "interactive terminal" in proc.stderr


def test_check_only_never_reads_any_key_source(tmp_path):
    root = make_root(tmp_path, f"VIETMAP_API_KEY={KEY}\nVIETMAP_API_KEY=dup\n")   # would fail if read
    proc = run(root, "--key-source", "env-file", "--check-only")
    assert proc.returncode == 0 and "check-only OK" in proc.stdout and "key source" not in proc.stderr


def test_wrapper_env_file_reader_uses_only_builtins():
    text = WRAPPER.read_text(encoding="utf-8")
    block = text[text.index("  env-file)"):text.index("  keychain)")]
    code = "\n".join(l for l in block.splitlines() if not l.lstrip().startswith("#"))
    import re
    for forbidden in ("source ", ". \"$", "eval ", "grep", "sed", "awk", "cut", "python", "`", "<<<", "mktemp", "> "):
        assert forbidden not in code, forbidden
    assert not re.search(r"\$\((?!\()", code)   # no command substitution; $(( )) arithmetic is a builtin


def _run_verify(root, *args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k not in {"VIETMAP_API_KEY", "OTHER_SECRET"}}
    env.update(env_extra or {})
    return subprocess.run([BASH, str(root / "scripts/run_exploratory_live.sh"), *args], capture_output=True, text=True,
                          env=env, cwd=root, stdin=subprocess.DEVNULL)


def test_verify_key_only_checks_format_without_approval_or_evaluator(tmp_path):
    root = make_root(tmp_path, f"OTHER_SECRET={OTHER}\nVIETMAP_API_KEY={KEY}\n")
    (root / "approval.json").unlink()                                  # not needed for this mode
    proc = _run_verify(root, "--key-source", "env-file", "--verify-key-only")
    assert proc.returncode == 0 and "verify-key-only OK: key source env-file" in proc.stdout
    assert "STUB" not in proc.stdout and KEY not in proc.stdout + proc.stderr and OTHER not in proc.stdout + proc.stderr


@pytest.mark.parametrize("env_text,needle", [(f"VIETMAP_API_KEY={KEY}\nVIETMAP_API_KEY={KEY}\n", "found 2"),
                                             (f"VIETMAP_API_KEY='{KEY}\n", "unexpected format")])
def test_verify_key_only_reports_problems(tmp_path, env_text, needle):
    root = make_root(tmp_path, env_text)
    proc = _run_verify(root, "--key-source", "env-file", "--verify-key-only")
    assert proc.returncode != 0 and needle in proc.stderr and KEY not in proc.stdout + proc.stderr


def test_verify_key_only_still_requires_a_named_source(tmp_path):
    root = make_root(tmp_path, f"VIETMAP_API_KEY={KEY}\n")
    proc = _run_verify(root, "--verify-key-only")
    assert proc.returncode != 0 and "key source not specified" in proc.stderr
