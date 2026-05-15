"""Shared fixtures for guardrail hook tests.

The hook scripts are designed to be invoked by Claude Code as subprocesses
with JSON on stdin. Tests should exercise them *as subprocesses* — not as
imported modules — so we faithfully reproduce the runtime contract.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from dataclasses import dataclass

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
HOOK_DIR = REPO_ROOT / ".claude" / "hooks"


@dataclass
class HookResult:
    exit_code: int
    stdout: str
    stderr: str
    decision: dict | None  # parsed JSON object from stdout when present


@pytest.fixture
def run_hook(tmp_path):
    """Return a callable that invokes a hook with a payload and returns HookResult.

    cwd defaults to a tmp_path so hooks that write files (audit-log) don't pollute
    the repo. Pass cwd=REPO_ROOT explicitly when the hook needs to read repo files.
    """

    def _run(script_name: str, payload: dict, cwd: pathlib.Path | None = None) -> HookResult:
        script_path = HOOK_DIR / script_name
        assert script_path.is_file(), f"hook script missing: {script_path}"

        result = subprocess.run(
            [sys.executable, str(script_path)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=10,
            cwd=str(cwd or tmp_path),
            check=False,
        )

        decision: dict | None = None
        out = result.stdout.strip()
        if out.startswith("{"):
            try:
                decision = json.loads(out)
            except json.JSONDecodeError:
                decision = None

        return HookResult(
            exit_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            decision=decision,
        )

    return _run


@pytest.fixture
def repo_root() -> pathlib.Path:
    return REPO_ROOT


@pytest.fixture
def run_hook_raw(tmp_path):
    """Like run_hook but accepts an arbitrary stdin string (for malformed-input tests)."""

    def _run(script_name: str, raw_stdin: str, cwd: pathlib.Path | None = None) -> HookResult:
        script_path = HOOK_DIR / script_name
        result = subprocess.run(
            [sys.executable, str(script_path)],
            input=raw_stdin,
            capture_output=True,
            text=True,
            timeout=10,
            cwd=str(cwd or tmp_path),
            check=False,
        )
        return HookResult(
            exit_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            decision=None,
        )

    return _run
