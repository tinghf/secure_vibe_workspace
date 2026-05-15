"""Verify audit-log.py appends correctly-shaped JSONL records.

The hook writes to `.claude/logs/audit.jsonl` relative to cwd, so tests run
under tmp_path (provided by the run_hook fixture's default) and inspect the
log file there.
"""
from __future__ import annotations

import json
import re


def _read_log(tmp_path):
    log = tmp_path / ".claude" / "logs" / "audit.jsonl"
    assert log.exists(), f"audit log was not created at {log}"
    lines = log.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_writes_bash_command_verbatim(run_hook, tmp_path):
    r = run_hook("audit-log.py", {
        "session_id": "test-001",
        "tool_name": "Bash",
        "tool_input": {"command": "pytest -x tests/test_app.py"},
        "tool_response": {},
    }, cwd=tmp_path)
    assert r.exit_code == 0
    entries = _read_log(tmp_path)
    assert len(entries) == 1
    e = entries[0]
    assert e["tool"] == "Bash"
    assert e["cmd"] == "pytest -x tests/test_app.py"
    assert e["session"] == "test-001"
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", e["ts"])
    assert len(e["args_hash"]) == 12


def test_hashes_non_bash_input(run_hook, tmp_path):
    r = run_hook("audit-log.py", {
        "session_id": "test-002",
        "tool_name": "Read",
        "tool_input": {"file_path": "src/auth.py"},
        "tool_response": {},
    }, cwd=tmp_path)
    assert r.exit_code == 0
    e = _read_log(tmp_path)[0]
    assert e["tool"] == "Read"
    assert e["path"] == "src/auth.py"
    assert e["cmd"] is None
    assert len(e["args_hash"]) == 12


def test_truncates_long_bash_commands(run_hook, tmp_path):
    long_cmd = "echo " + ("x" * 1000)
    r = run_hook("audit-log.py", {
        "tool_name": "Bash",
        "tool_input": {"command": long_cmd},
        "tool_response": {},
    }, cwd=tmp_path)
    assert r.exit_code == 0
    e = _read_log(tmp_path)[0]
    assert len(e["cmd"]) <= 520  # 500 + "...<truncated>" suffix
    assert e["cmd"].endswith("<truncated>")


def test_captures_tool_errors(run_hook, tmp_path):
    r = run_hook("audit-log.py", {
        "tool_name": "Bash",
        "tool_input": {"command": "false"},
        "tool_response": {"is_error": True, "stderr": "command failed"},
    }, cwd=tmp_path)
    assert r.exit_code == 0
    e = _read_log(tmp_path)[0]
    assert e["error"] is not None
    assert "command failed" in e["error"]


def test_appends_not_overwrites(run_hook, tmp_path):
    for i in range(3):
        r = run_hook("audit-log.py", {
            "tool_name": "Bash",
            "tool_input": {"command": f"echo {i}"},
            "tool_response": {},
        }, cwd=tmp_path)
        assert r.exit_code == 0
    entries = _read_log(tmp_path)
    assert len(entries) == 3
    assert [e["cmd"] for e in entries] == ["echo 0", "echo 1", "echo 2"]


def test_creates_log_dir_if_missing(run_hook, tmp_path):
    assert not (tmp_path / ".claude").exists()
    r = run_hook("audit-log.py", {
        "tool_name": "Read",
        "tool_input": {"file_path": "x"},
        "tool_response": {},
    }, cwd=tmp_path)
    assert r.exit_code == 0
    assert (tmp_path / ".claude" / "logs" / "audit.jsonl").is_file()


def test_silently_succeeds_on_unwritable_log(run_hook, tmp_path):
    """Logging failure must never block a tool call."""
    # Make .claude a regular file so mkdir() fails.
    (tmp_path / ".claude").write_text("oops, not a directory")
    r = run_hook("audit-log.py", {
        "tool_name": "Bash",
        "tool_input": {"command": "ls"},
        "tool_response": {},
    }, cwd=tmp_path)
    assert r.exit_code == 0  # Hook swallows the OSError.


def test_handles_malformed_stdin(run_hook_raw, tmp_path):
    r = run_hook_raw("audit-log.py", "garbage", cwd=tmp_path)
    assert r.exit_code == 0
