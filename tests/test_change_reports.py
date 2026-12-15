"""Exercise the report gate using real isolated Git repositories."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "change_reports",
    Path(__file__).resolve().parents[1] / "scripts/check_change_reports.py",
)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
REPORT = "docs/changes/2026-10-13-1200-test-task.md"
VALID = "# Thay đổi thử nghiệm\n\n" + "\n\n".join(
    f"## {section}\n\nNội dung thực tế của tác vụ và kết quả kiểm tra."
    for section in gate.SECTIONS
)


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo).decode().strip()


def write(repo, path, text="test content"):
    file = repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "test change")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Report test")
    write(tmp_path, "README.md")
    write(tmp_path, REPORT, VALID)
    return tmp_path, commit(tmp_path)


@pytest.mark.parametrize(
    "path", ["src/change.py", "docs/guide.md", "docs/changes/TEMPLATE.md"]
)
def test_source_and_documentation_need_new_report(repo, path):
    root, base = repo
    write(root, path)
    commit(root)
    assert gate.check(root, base)


def test_modifying_old_report_is_not_new(repo):
    root, base = repo
    write(root, "src/change.py")
    write(root, REPORT, VALID + "\nThông tin bổ sung.")
    commit(root)
    assert gate.check(root, base)


def test_renaming_old_report_is_not_new(repo):
    root, base = repo
    git(root, "mv", REPORT, "docs/changes/2026-10-13-1201-renamed.md")
    write(root, "src/change.py")
    commit(root)
    assert gate.check(root, base)


def test_valid_new_report_across_multiple_commits(repo):
    root, base = repo
    write(root, "src/file with spaces.py")
    commit(root)
    write(root, "docs/changes/2026-10-13-1201-new.md", VALID)
    commit(root)
    assert gate.check(root, base) == []


@pytest.mark.parametrize(
    "content",
    [
        VALID.replace("## Kiểm thử", "## Khác"),
        VALID + "\nTODO",
        VALID.replace(
            "Nội dung thực tế của tác vụ và kết quả kiểm tra.", "<!-- ghi sau -->"
        ),
        VALID + "\n[Điền kết quả]",
    ],
)
def test_invalid_report_only_change_fails(repo, content):
    root, base = repo
    write(root, "docs/changes/2026-10-13-1201-new.md", content)
    commit(root)
    assert gate.check(root, base)


def test_invalid_date_fails():
    assert gate.validate_report("docs/changes/2026-13-40-2900-new.md", VALID)


def test_artifacts_only_are_exempt(repo):
    root, base = repo
    write(root, "outputs/result.txt")
    write(root, "reports/test evidence.md")
    commit(root)
    assert gate.check(root, base) == []


def test_delete_and_rename_keep_source_paths(repo):
    root, _ = repo
    write(root, "src/file with spaces.py")
    write(root, "src/deleted.py")
    base = commit(root)
    (root / "src/deleted.py").unlink()
    (root / "outputs").mkdir()
    git(root, "mv", "src/file with spaces.py", "outputs/file.py")
    commit(root)
    assert gate.check(root, base)


def test_initial_push_and_cli_use_only_standard_library(repo):
    root, _ = repo
    assert gate.check(root, "0" * 40) == []
    completed = subprocess.run(
        [
            sys.executable,
            "-S",
            str(Path(gate.__file__)),
            "--repo",
            str(root),
            "--base",
            "0" * 40,
        ],
        capture_output=True,
    )
    assert completed.returncode == 0, completed.stderr


def test_merge_base_ignores_unrelated_base_branch_changes(repo):
    root, _ = repo
    git(root, "checkout", "-qb", "base")
    write(root, "docs/base-only.md")
    base = commit(root)
    git(root, "checkout", "-qb", "feature", "HEAD~1")
    write(root, "outputs/feature.txt")
    commit(root)
    assert gate.check(root, base) == []
