#!/usr/bin/env python3
"""PostToolUse hook. Appends one JSON line per tool call to the audit log.

Log location:  .claude/logs/audit.jsonl   (git-ignored)
Format:        one JSON object per line. Grep-friendly, jq-friendly.

For Bash calls the full command is recorded (we need it to audit what ran).
For Read/Write/Edit the path is recorded.
Tool-input arguments are SHA-256 hashed (first 12 chars) so the log is
useful for forensics without echoing prompt content or secrets back to disk.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import sys

LOG_PATH = pathlib.Path(".claude/logs/audit.jsonl")
MAX_CMD_LEN = 500


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0

    tool = payload.get("tool_name", "?")
    tool_input = payload.get("tool_input") or {}
    tool_response = payload.get("tool_response") or {}

    raw = json.dumps(tool_input, sort_keys=True, default=str, ensure_ascii=False)
    args_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]

    cmd: str | None = None
    if tool == "Bash":
        c = str(tool_input.get("command", ""))
        cmd = c if len(c) <= MAX_CMD_LEN else c[:MAX_CMD_LEN] + "...<truncated>"

    path: str = ""
    for key in ("file_path", "path", "notebook_path"):
        if tool_input.get(key):
            path = str(tool_input[key])
            break

    error = None
    if isinstance(tool_response, dict):
        if tool_response.get("is_error") or tool_response.get("error"):
            error = str(tool_response.get("error") or tool_response.get("stderr") or "error")[:200]

    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "session": payload.get("session_id", ""),
        "tool": tool,
        "args_hash": args_hash,
        "cmd": cmd,
        "path": path,
        "cwd": os.getcwd(),
        "error": error,
    }

    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        # Never fail the user's tool call because logging failed.
        pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
