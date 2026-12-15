"""Validate new change reports against a Git base (standard library only)."""

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

REPORT_DIR = "docs/changes/"
REPORT_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*\.md\Z")
SECTIONS = (
    "Yêu cầu và mục tiêu",
    "Hành vi trước và sau",
    "File/module đã thay đổi",
    "Quyết định kỹ thuật và lý do",
    "Kiểm thử",
    "Ảnh hưởng tương thích, dữ liệu và cấu hình",
    "Hạn chế còn lại và cách hoàn tác",
)
PLACEHOLDER = re.compile(
    r"\b(?:TODO|TBD|FIXME)\b|\[(?:điền|mô tả|ghi|chưa điền)[^\]]*\]|"
    r"<[^>]*(?:điền|mô tả)[^>]*>|^\s*(?:[-*]\s*)?(?:\.\.\.|…)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def git(repo, *args, input_data=None):
    result = subprocess.run(
        ["git", *args], cwd=repo, input=input_data, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout


def changed_paths(repo, base, head="HEAD"):
    """Return status plus all paths, preserving rename sources and NUL-safe names."""
    if not base or set(base) == {"0"}:
        # Writing an empty Git tree is required for an initial push comparison.
        comparison = (
            git(repo, "hash-object", "-w", "-t", "tree", "--stdin", input_data=b"")
            .decode()
            .strip()
        )
    else:
        comparison = git(repo, "merge-base", base, head).decode().strip()
    tokens = (
        git(repo, "diff", "--name-status", "-z", "--find-renames", comparison, head)
        .decode("utf-8")
        .split("\0")
    )
    result = []
    index = 0
    while index < len(tokens) and tokens[index]:
        status = tokens[index]
        count = 2 if status[0] in {"R", "C"} else 1
        paths = tokens[index + 1 : index + count + 1]
        result.append((status, paths))
        index += count + 1
    return result


def validate_report(path, content):
    errors = []
    name = PurePosixPath(path).name
    if not REPORT_NAME.fullmatch(name):
        errors.append(f"{path}: tên phải theo YYYY-MM-DD-HHMM-ten-tac-vu.md")
    else:
        try:
            datetime.strptime(name[:15], "%Y-%m-%d-%H%M")
        except ValueError:
            errors.append(f"{path}: ngày/giờ trong tên không hợp lệ")
    if PLACEHOLDER.search(content):
        errors.append(f"{path}: còn placeholder chưa điền")
    headings = list(re.finditer(r"^## ([^\r\n]+)\s*$", content, re.MULTILINE))
    for section in SECTIONS:
        matching = [
            i for i, match in enumerate(headings) if match.group(1).strip() == section
        ]
        if len(matching) != 1:
            errors.append(f"{path}: cần đúng một mục '## {section}'")
            continue
        index = matching[0]
        begin = headings[index].end()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(content)
        body = re.sub(r"<!--.*?-->", "", content[begin:end], flags=re.DOTALL).strip()
        if (
            not body
            or not re.search(r"\w", body)
            or body.casefold() in {"không", "n/a", "none"}
        ):
            errors.append(f"{path}: mục '{section}' chưa có nội dung mô tả")
    return errors


def check(repo, base, head="HEAD"):
    changes = changed_paths(repo, base, head)
    required = False
    added = []
    modified = []
    for status, paths in changes:
        for path in paths:
            report = (
                path.startswith(REPORT_DIR)
                and path.endswith(".md")
                and PurePosixPath(path).name != "TEMPLATE.md"
            )
            if not path.startswith(("outputs/", "reports/")) and not report:
                required = True
        destination = paths[-1]
        is_report = (
            destination.startswith(REPORT_DIR)
            and destination.endswith(".md")
            and PurePosixPath(destination).name != "TEMPLATE.md"
        )
        if is_report and status[0] != "D":
            modified.append(destination)
            # Renaming/copying an existing report does not count as a new record.
            if status == "A":
                added.append(destination)
    errors = []
    if required and not added:
        errors.append(
            "Thay đổi repo cần ít nhất một báo cáo mới trong docs/changes/; sửa/đổi tên báo cáo cũ không đủ."
        )
    for path in sorted(set(modified)):
        content = git(repo, "show", f"{head}:{path}").decode("utf-8-sig")
        errors.extend(validate_report(path, content))
    return errors


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base", required=True, help="PR base SHA, previous push SHA, or all-zero SHA"
    )
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        errors = check(args.repo, args.base, args.head)
    except (ValueError, UnicodeError, OSError) as exc:
        errors = [f"Không kiểm tra được báo cáo: {exc}"]
    for error in errors:
        print(error, file=sys.stderr)
    if not errors:
        print("Báo cáo thay đổi hợp lệ.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
