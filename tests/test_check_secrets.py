"""PR-08E: the CI secret scan finds credential-shaped values without printing them, and guards the image."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/check_secrets.py"


def repo(tmp_path, files, dockerignore="parrotgo_data_user/\n"):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    files = {".dockerignore": dockerignore, **files} if dockerignore is not None else files
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)


# Built at run time so this file itself never contains a credential-shaped literal.
FAKE_GITHUB = "ghp_" + "a1B2c3D4" * 5
FAKE_ASSIGNED = "SERVICE_API_KEY=" + "q9W8e7R6t5Y4u3I2o1P0" + "zXcV"


def test_clean_tree_passes(tmp_path):
    run = repo(tmp_path, {"src/app.py": "API_KEY = os.environ['API_KEY']\n",
                          "docs/setup.md": "GOOGLE_CLIENT_SECRET=PASTE_THE_SECRET_FROM_THE_CONSOLE\n"})
    assert run.returncode == 0 and "0 finding" in run.stdout


def test_credentials_are_reported_by_rule_without_their_value(tmp_path):
    run = repo(tmp_path, {"a.md": f"token: {FAKE_GITHUB}\n", "b.env.example": FAKE_ASSIGNED + "\n"})
    assert run.returncode == 1
    assert "a.md:1: github_token" in run.stdout and "b.env.example:1: assigned_secret" in run.stdout
    assert FAKE_GITHUB not in run.stdout and "q9W8e7" not in run.stdout


def test_tracked_env_file_is_forbidden(tmp_path):
    run = repo(tmp_path, {".env": "A=1\n", ".env.example": "A=\n"})
    assert run.returncode == 1 and ".env: forbidden_tracked_file" in run.stdout and ".env.example" not in run.stdout


def test_customer_data_must_stay_out_of_the_image(tmp_path):
    run = repo(tmp_path, {"src/app.py": "x = 1\n"}, dockerignore="reports/\n")
    assert run.returncode == 1 and ".dockerignore: missing parrotgo_data_user/" in run.stdout


def test_integration_tree_is_clean():
    run = subprocess.run([sys.executable, str(SCRIPT), str(ROOT)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout
