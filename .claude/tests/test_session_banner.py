"""Verify session-banner.py prints the human banner and the model context note."""
from __future__ import annotations


def test_emits_banner_to_stderr(run_hook):
    r = run_hook("session-banner.py", {
        "session_id": "test-banner",
        "source": "startup",
    })
    assert r.exit_code == 0
    assert "Guardrails ACTIVE" in r.stderr
    assert "audit.jsonl" in r.stderr
    assert "TEMPLATE.md" in r.stderr


def test_emits_model_note_to_stdout(run_hook):
    r = run_hook("session-banner.py", {"session_id": "test-banner"})
    assert r.exit_code == 0
    note = r.stdout
    # The model should learn: rules are active, what's blocked, and to not retry.
    assert "Guardrails are active" in note
    assert "blocked at the hook layer" in note
    assert "cannot be bypassed" in note
    assert "WebFetch" in note


def test_decision_is_not_emitted(run_hook):
    """SessionStart hook should not return a JSON 'decision' — its stdout
    is treated as additional context, not a tool-permission verdict."""
    r = run_hook("session-banner.py", {"session_id": "x"})
    assert r.decision is None


def test_survives_empty_stdin(run_hook_raw):
    r = run_hook_raw("session-banner.py", "")
    assert r.exit_code == 0
    assert "Guardrails ACTIVE" in r.stderr
