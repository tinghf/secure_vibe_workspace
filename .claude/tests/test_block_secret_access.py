"""Verify block-secret-access.py refuses secret paths and allows non-secret ones."""
from __future__ import annotations

import pytest

BLOCKED_PATHS = [
    (".env",                                "literal .env"),
    (".env.local",                          ".env.* variant"),
    (".env.production",                     ".env.* variant"),
    ("subdir/.env",                         "nested .env"),
    ("config/server.pem",                   "*.pem"),
    ("certs/api.key",                       "*.key"),
    ("/home/user/.ssh/id_rsa",              "absolute .ssh path"),
    ("~/.ssh/known_hosts",                  "tilde .ssh path"),
    ("secrets/database.yaml",               "secrets dir"),
    ("config/.aws/credentials",             ".aws dir"),
    ("infra/.kube/config",                  ".kube dir"),
    ("./.gnupg/pubring.kbx",                ".gnupg dir"),
    ("credentials",                         "bare 'credentials' basename"),
    ("svc-credentials.json",                "credentials* pattern"),
    (".netrc",                              ".netrc"),
    (".pypirc",                             ".pypirc"),
    (".npmrc",                              ".npmrc"),
    ("backup/id_ed25519",                   "ssh private key by name"),
    ("project/.anthropic/session.json",     ".anthropic dir"),
]

ALLOWED_PATHS = [
    ".env.example",
    ".env.sample",
    ".env.template",
    "requirements.txt",
    "src/app.py",
    "tests/test_app.py",
    "README.md",
    ".gitignore",
    ".devcontainer/devcontainer.json",
    "pyproject.toml",
    ".claude/settings.json",
    ".claude/hooks/audit-log.py",
]

GUARDED_TOOLS = ["Read", "Write", "Edit", "NotebookEdit"]


@pytest.mark.parametrize("tool", GUARDED_TOOLS)
@pytest.mark.parametrize("path,label", BLOCKED_PATHS, ids=[label for _, label in BLOCKED_PATHS])
def test_blocks_secret_paths(run_hook, tool, path, label):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    r = run_hook("block-secret-access.py", {
        "tool_name": tool,
        "tool_input": {key: path},
    })
    assert r.exit_code == 2, (
        f"expected block (exit=2) for {tool}({path!r}) [{label}]\n"
        f"stderr: {r.stderr!r}"
    )
    assert r.decision is not None
    assert r.decision.get("decision") == "block"
    assert "[guardrail]" in r.stderr


@pytest.mark.parametrize("tool", GUARDED_TOOLS)
@pytest.mark.parametrize("path", ALLOWED_PATHS)
def test_allows_non_secret_paths(run_hook, tool, path):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    r = run_hook("block-secret-access.py", {
        "tool_name": tool,
        "tool_input": {key: path},
    })
    assert r.exit_code == 0, (
        f"unexpected block for {tool}({path!r})\nstderr: {r.stderr!r}"
    )
    assert r.stderr == ""


def test_ignores_non_io_tools(run_hook):
    r = run_hook("block-secret-access.py", {
        "tool_name": "Bash",
        "tool_input": {"command": "cat .env"},
    })
    assert r.exit_code == 0  # Bash is guarded by the other hook, not this one


def test_missing_path_field(run_hook):
    """Read with no file_path should not crash — fail-open."""
    r = run_hook("block-secret-access.py", {
        "tool_name": "Read",
        "tool_input": {},
    })
    assert r.exit_code == 0


def test_handles_malformed_stdin(run_hook_raw):
    r = run_hook_raw("block-secret-access.py", "{{not valid json")
    assert r.exit_code == 0
