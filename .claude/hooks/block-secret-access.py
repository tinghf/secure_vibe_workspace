#!/usr/bin/env python3
"""PreToolUse hook for Read/Write/Edit/NotebookEdit. Blocks secret paths.

Defense-in-depth backstop for `.claude/settings.json` deny rules.
The deny list handles literal matches; this script handles edge cases like
absolute paths, symlinked names, and notebook-specific input fields.

Exit 0: allow.  Exit 2: block.
"""
from __future__ import annotations

import fnmatch
import json
import os
import sys

# fnmatch patterns matched against both the full path and basename.
SECRET_PATTERNS: list[str] = [
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "known_hosts",
    "authorized_keys",
    "*credentials*",
    ".netrc",
    ".pypirc",
    ".npmrc",
    ".pgpass",
]

# Directory fragments — if any path segment matches, the access is blocked.
SECRET_DIR_SEGMENTS: set[str] = {
    ".ssh",
    "secrets",
    ".aws",
    ".gcp",
    ".azure",
    ".kube",
    ".gnupg",
    ".anthropic",
}

# Exceptions — these are SAFE templates, allow reads.
ALLOWED_BASENAMES: set[str] = {".env.example", ".env.sample", ".env.template"}

GUARDED_TOOLS = {"Read", "Write", "Edit", "NotebookEdit"}


def extract_path(tool_input: dict) -> str:
    for key in ("file_path", "path", "notebook_path"):
        value = tool_input.get(key)
        if value:
            return str(value)
    return ""


def is_secret(path: str) -> str | None:
    if not path:
        return None

    basename = os.path.basename(path)
    if basename in ALLOWED_BASENAMES:
        return None

    segments = {seg for seg in path.replace("\\", "/").split("/") if seg}
    hit = segments & SECRET_DIR_SEGMENTS
    if hit:
        return f"path traverses protected directory: {next(iter(hit))}"

    for pat in SECRET_PATTERNS:
        if fnmatch.fnmatch(basename, pat) or fnmatch.fnmatch(path, pat) or fnmatch.fnmatch(path, f"**/{pat}"):
            return f"basename matches secret pattern: {pat}"

    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0

    tool = payload.get("tool_name")
    if tool not in GUARDED_TOOLS:
        return 0

    path = extract_path(payload.get("tool_input") or {})
    reason = is_secret(path)
    if reason is None:
        return 0

    msg = (
        f"[guardrail] BLOCKED: {tool} on '{path}'\n"
        f"[guardrail] Reason:  {reason}\n"
        f"[guardrail] Edit the file yourself in the terminal if needed."
    )
    sys.stderr.write(msg + "\n")
    sys.stdout.write(json.dumps({
        "decision": "block",
        "reason": f"Secret path access refused: {reason} (path={path})",
    }))
    return 2


if __name__ == "__main__":
    sys.exit(main())
