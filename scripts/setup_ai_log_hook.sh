#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$repo_root/.githooks" "$repo_root/.ai-log/archive"
chmod +x "$repo_root/scripts/submit_ai_log.py" "$repo_root/scripts/log_ai_chat.py" "$repo_root/scripts/setup_ai_log_hook.sh"
git -C "$repo_root" config core.hooksPath .githooks
echo "Installed repo hook path: .githooks"
