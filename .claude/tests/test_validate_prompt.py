"""Verify validate-prompt.py catches credential patterns and lets clean prompts through.

Test secrets below are SYNTHETIC — they match the *format* of real keys but are
random characters. They will never authenticate against any service.
"""
from __future__ import annotations

import pytest

# (synthetic-secret, human-readable label)
BLOCKED_PROMPTS = [
    ("my key is sk-ant-api03-AbCdEfGhIjKlMnOpQrStUvWxYz0123456789 please help",
     "Anthropic api03"),
    ("token=sk-ant-admin01-ZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZ for audit",
     "Anthropic admin01"),
    ("export OPENAI_KEY=sk-AbCdEfGhIjKlMnOpQrStUvWxYz0123456789AbCdEfGh",
     "OpenAI"),
    ("aws creds: AKIAIOSFODNN7EXAMPLE",
     "AWS access key"),
    ("temp creds ASIAIOSFODNN7EXAMPLE",
     "AWS temporary key"),
    ("gh token ghp_abcdefghijklmnopqrstuvwxyz0123456789",
     "GitHub personal"),
    ("OAuth: gho_abcdefghijklmnopqrstuvwxyz0123456789",
     "GitHub OAuth"),
    ("app token ghs_abcdefghijklmnopqrstuvwxyz0123456789",
     "GitHub app"),
    ("user token ghu_abcdefghijklmnopqrstuvwxyz0123456789",
     "GitHub user"),
    ("gitlab PAT glpat-AbCdEfGhIjKlMnOpQrSt",
     "GitLab"),
    ("slack token xoxb-1234567890-abcdefghijklmn",
     "Slack bot"),
    ("xoxp-9876543210-zyxwvutsrqponmlk",
     "Slack user"),
    ("google api AIzaSyAbCdEfGhIjKlMnOpQrStUvWxYz0123456",
     "Google API"),
    ("npm tok npm_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789",
     "npm token"),
    ("hf_AbCdEfGhIjKlMnOpQrStUvWxYz01234567",
     "Hugging Face"),
    ("-----BEGIN RSA PRIVATE KEY-----\nMIIE...",
     "PEM RSA private"),
    ("-----BEGIN OPENSSH PRIVATE KEY-----\n...",
     "PEM OpenSSH private"),
    ("-----BEGIN PRIVATE KEY-----\nbase64...",
     "PEM generic private"),
]

CLEAN_PROMPTS = [
    "how do I add a pytest fixture for an httpx client?",
    "refactor src/auth.py to use pydantic v2 BaseModel",
    "explain what ruff's SIM rules cover",
    "the variable name 'sk_count' is fine — it stands for skill count",
    "OPENAI_KEY should be loaded via os.environ, not hardcoded",
    "show me how to mock anthropic.Anthropic in tests",
    "AKIA is the AWS access-key prefix",  # discussing the format without a real match
    "what's the difference between ghp_ and gho_ token formats?",
    "",
    "    ",
]


@pytest.mark.parametrize("prompt,label", BLOCKED_PROMPTS, ids=[label for _, label in BLOCKED_PROMPTS])
def test_blocks_prompts_with_secrets(run_hook, prompt, label):
    r = run_hook("validate-prompt.py", {"prompt": prompt})
    assert r.exit_code == 2, (
        f"expected block for {label!r}\nstderr: {r.stderr!r}\nstdout: {r.stdout!r}"
    )
    assert r.decision is not None
    assert r.decision.get("decision") == "block"
    assert label.split()[0].lower() in r.decision["reason"].lower() or "key" in r.decision["reason"].lower()


@pytest.mark.parametrize("prompt", CLEAN_PROMPTS)
def test_allows_clean_prompts(run_hook, prompt):
    r = run_hook("validate-prompt.py", {"prompt": prompt})
    assert r.exit_code == 0, (
        f"unexpected block for clean prompt {prompt!r}\nstderr: {r.stderr!r}"
    )
    assert r.stderr == ""


def test_redacts_match_in_stderr(run_hook):
    """The blocked-prompt message must not echo the full secret back to stderr."""
    full = "sk-ant-api03-VERYSECRETVERYSECRETVERYSECRETVERYSECRET"
    r = run_hook("validate-prompt.py", {"prompt": f"please use {full}"})
    assert r.exit_code == 2
    assert full not in r.stderr, "full secret leaked into stderr — redaction failed"
    assert "..." in r.stderr or "*" in r.stderr


def test_handles_malformed_stdin(run_hook_raw):
    r = run_hook_raw("validate-prompt.py", "")
    assert r.exit_code == 0
