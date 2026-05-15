#!/usr/bin/env python3
"""UserPromptSubmit hook. Scans the user prompt for accidentally-pasted secrets.

If a high-confidence credential pattern is matched, the prompt is BLOCKED
before it reaches the model. Better to interrupt the user than to ship a key
into a session transcript and (worse) into Anthropic's logs.

False-positive policy: only patterns with a distinctive prefix/format are
included. Generic high-entropy strings are intentionally NOT flagged.
"""
from __future__ import annotations

import json
import re
import sys

# (compiled-regex, human-readable label)
PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-ant-(?:api03|admin01)-[A-Za-z0-9_\-]{20,}"), "Anthropic API key"),
    (re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),                       "OpenAI API key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                          "AWS access key ID"),
    (re.compile(r"\bASIA[0-9A-Z]{16}\b"),                          "AWS temporary access key ID"),
    (re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),                       "GitHub personal access token"),
    (re.compile(r"\bgho_[A-Za-z0-9]{36}\b"),                       "GitHub OAuth token"),
    (re.compile(r"\bghs_[A-Za-z0-9]{36}\b"),                       "GitHub app token"),
    (re.compile(r"\bghu_[A-Za-z0-9]{36}\b"),                       "GitHub user token"),
    (re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}\b"),                 "GitLab personal access token"),
    (re.compile(r"\bxox[abps]-[A-Za-z0-9\-]{10,}\b"),              "Slack token"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),                    "Google API key"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"), "PEM private key block"),
    (re.compile(r"\bnpm_[A-Za-z0-9]{36}\b"),                       "npm access token"),
    (re.compile(r"\bhf_[A-Za-z0-9]{34}\b"),                        "Hugging Face token"),
]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0

    prompt = payload.get("prompt", "") or ""
    if not prompt:
        return 0

    for pattern, label in PATTERNS:
        m = pattern.search(prompt)
        if m:
            redacted = m.group(0)[:8] + "..." + ("*" * 6)
            msg = (
                f"[guardrail] BLOCKED: prompt contains what looks like a {label}.\n"
                f"[guardrail] Match:   {redacted}\n"
                f"[guardrail] Remove the secret, rotate it if it was a real key, then resubmit."
            )
            sys.stderr.write(msg + "\n")
            sys.stdout.write(json.dumps({
                "decision": "block",
                "reason": f"Prompt rejected: contains a {label}. Rotate it and resubmit without the secret.",
            }))
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
