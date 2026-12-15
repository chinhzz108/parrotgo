"""Controlled SQLite journal operations; no providers, never creates a database.

Run enable-wal/disable-wal only in a maintenance window with Web/worker stopped
and after a verified backup. See docs/SQLITE_OPERATIONS.md.
"""

import argparse
import json

from src.db import sqlite_config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "enable-wal", "disable-wal", "checkpoint"):
        sub.add_parser(name).add_argument("--db", required=True)
    args = parser.parse_args(argv)
    if args.action == "status":
        result = sqlite_config.status(args.db)
    elif args.action == "enable-wal":
        result = {"journal_mode": sqlite_config.enable_wal(args.db)}
    elif args.action == "disable-wal":
        result = {"journal_mode": sqlite_config.disable_wal(args.db)}
    else:
        busy, frames, done = sqlite_config.checkpoint(args.db)
        result = {"busy": busy, "wal_frames": frames, "checkpointed": done}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
