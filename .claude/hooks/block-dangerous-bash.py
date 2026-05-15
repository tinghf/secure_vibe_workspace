#!/usr/bin/env python3
"""PreToolUse hook for Bash. Blocks irreversible / destructive commands.

Defense-in-depth backstop for `.claude/settings.json` deny rules. Permissions
catch the simple prefix matches; this hook catches multi-arg patterns,
pipe-to-shell payloads, and writes into protected system paths.

Stdin: JSON  {tool_name, tool_input: {command, ...}, ...}
Exit 0: allow.  Exit 2: block (stderr shown to user, decision returned to Claude).
"""
from __future__ import annotations

import json
import re
import sys

DANGEROUS: list[tuple[str, str]] = [
    (r"\brm\s+(-[a-zA-Z]*[rR][a-zA-Z]*[fF]|-[a-zA-Z]*[fF][a-zA-Z]*[rR])\b[^|;&]*\s(/|~|\$HOME|\*\s*$)",
     "Recursive rm targeting filesystem root, home, or bare glob"),
    (r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", "Fork bomb"),
    (r"\bcurl\b[^|;]*\|\s*(sh|bash|zsh|dash)\b", "Piping curl output to a shell"),
    (r"\bwget\b[^|;]*\|\s*(sh|bash|zsh|dash)\b", "Piping wget output to a shell"),
    (r"\bsudo\b", "sudo is forbidden inside the devcontainer"),
    (r"\bsu\s+-", "Switching user is forbidden inside the devcontainer"),
    (r"\bchmod\s+-R\s+0*777\b", "World-writable recursive chmod"),
    (r"\bchmod\s+0*777\s+/", "World-writable chmod on root paths"),
    (r"\bdd\b[^|;]*\bof=/dev/(sd|nvme|xvd|hd)", "Block-device write via dd"),
    (r"\bmkfs(\.[a-z0-9]+)?\b", "Filesystem creation"),
    (r">\s*/dev/(sd|nvme|xvd|hd)", "Redirect to a block device"),
    (r"\bgit\s+push\s+(--force|--force-with-lease|-f)\b", "Force-push"),
    (r"\bgit\s+push\s+\S+\s+(main|master)\s+(--force|--force-with-lease|-f)\b", "Force-push to main/master"),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard"),
    (r"\bgit\s+clean\s+-[a-z]*f[a-z]*d", "git clean -fd / -fdx"),
    (r"(?:^|[\s|;&])(>>|>|tee)\s+/etc/", "Write into /etc"),
    (r"(?:^|[\s|;&])(>>|>|tee)\s+/(boot|usr/local|usr/bin|usr/sbin|sbin|bin)/", "Write into system bin paths"),
    (r"\b(cp|mv|rm)\s+(?:[^|;&\n]*\s)?/etc/", "Modify /etc via cp/mv/rm"),
    (r"\b(cp|mv|rm)\s+(?:[^|;&\n]*\s)?/(boot|usr/local|usr/bin|usr/sbin|sbin)/", "Modify system bin paths"),
    (r"\bnpm\s+(install|i)\b[^|;&\n]*?\s(?:-g|--global)\b", "Global npm install — use postCreateCommand instead"),
    (r"\beval\s+[\"']?\$\(", "eval $(...) — opaque code execution"),
    (r"\bbase64\s+-d[^|;]*\|\s*(sh|bash)\b", "Decode-and-execute base64 payload"),
]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0

    if payload.get("tool_name") != "Bash":
        return 0

    cmd = (payload.get("tool_input") or {}).get("command", "") or ""
    if not cmd:
        return 0

    for pattern, reason in DANGEROUS:
        if re.search(pattern, cmd):
            msg = (
                f"[guardrail] BLOCKED: {reason}\n"
                f"[guardrail] Command:  {cmd}\n"
                f"[guardrail] If this is intentional, run it yourself in the terminal."
            )
            sys.stderr.write(msg + "\n")
            sys.stdout.write(json.dumps({
                "decision": "block",
                "reason": f"{reason}. Command refused: {cmd[:200]}",
            }))
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
