#!/usr/bin/env python3
"""Release gate: tracked files carry no credentials, and exported customer data never enters an image.

Prints file:line and the rule name only, never the matched value. Exit 1 on any finding.
"""
import re
import subprocess
import sys
from pathlib import Path

RULES = {
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{20,}\b"),
    "openai_style_key": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b"),
    "groq_key": re.compile(r"\bgsk_[A-Za-z0-9]{40,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "assigned_secret": re.compile(
        # Values written as an ALL_CAPS_PHRASE are documentation placeholders, not credentials.
        r"""\b[A-Za-z0-9_]*(?i:API_KEY|SECRET|TOKEN|PASSWORD)\s*[=:]\s*["']?(?!\$|<|(?i:placeholder|fake|test|example|changeme|your|envfile))(?![A-Z_]+\b)[A-Za-z0-9/+_-]{24,}"""),
}
# Synthetic placeholders used by tests and docs.
ALLOW = re.compile(r"placeholderKEY|fake-secret-long-enough|example\.test")
FORBIDDEN_PATHS = (re.compile(r"(^|/)\.env$"), re.compile(r"(^|/)\.env\.(?!example$)[^/]+$"),
                   re.compile(r"\.(?:pem|key|p12|pfx)$"))
DOCKERIGNORE_REQUIRED = ("parrotgo_data_user/",)


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p]


def scan(root: Path) -> list[str]:
    findings = []
    for rel in tracked(root):
        if any(rule.search(rel) for rule in FORBIDDEN_PATHS):
            findings.append(f"{rel}: forbidden_tracked_file")
            continue
        path = root / rel
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4096]:
            continue
        for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            if ALLOW.search(line):
                continue
            for name, rule in RULES.items():
                if rule.search(line):
                    findings.append(f"{rel}:{number}: {name}")
    ignore = (root / ".dockerignore").read_text(encoding="utf-8").splitlines() if (root / ".dockerignore").exists() else []
    findings += [f".dockerignore: missing {entry}" for entry in DOCKERIGNORE_REQUIRED if entry not in ignore]
    return findings


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    findings = scan(root)
    for finding in findings:
        print(finding)
    print(f"secret scan: {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
