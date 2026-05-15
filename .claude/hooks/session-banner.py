#!/usr/bin/env python3
"""SessionStart hook. Prints a guardrails reminder banner to the user.

stderr is rendered to the human; stdout is fed into the model as additional
context. We write the banner to stderr (user awareness) and a short machine
note to stdout (so the model knows guardrails are active and won't be
confused when its calls get rejected).
"""
from __future__ import annotations

import json
import sys

BANNER = r"""
+--------------------------------------------------------------------+
|  Secure Vibe Workspace -- Claude Code Guardrails ACTIVE            |
+--------------------------------------------------------------------+
|  * Destructive bash blocked   (rm -rf /, fork bombs, sudo, ...)    |
|  * Secret-path I/O blocked    (.env, *.pem, *.key, .ssh, .aws ...) |
|  * Prompt secret-scanner ON   (sk-ant-, AKIA, ghp_, PEM blocks)    |
|  * Approval required for      (git push, pip install, npm install) |
|  * WebFetch limited to        (anthropic, pypi, github only)       |
|  * All tool calls logged to   (.claude/logs/audit.jsonl)           |
+--------------------------------------------------------------------+
|  Rules and hooks live in .claude/. See TEMPLATE.md > Guardrails.   |
+--------------------------------------------------------------------+
"""

MODEL_NOTE = (
    "Guardrails are active in this workspace. The following are blocked at "
    "the hook layer and cannot be bypassed by retrying: destructive bash "
    "(rm -rf, sudo, force-push, fork bombs), reads/writes to secret paths "
    "(.env, *.pem, *.key, .ssh, .aws), and WebFetch outside the allowlist "
    "(docs.anthropic.com, pypi.org, files.pythonhosted.org, github.com, "
    "raw.githubusercontent.com). git push, pip install, and npm install "
    "require explicit user approval. If a call is blocked, surface the "
    "guardrail message to the user instead of retrying with variations."
)


def main() -> int:
    try:
        json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        pass

    sys.stderr.write(BANNER)
    sys.stdout.write(MODEL_NOTE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
