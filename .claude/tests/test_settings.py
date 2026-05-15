"""Lint-style tests for .claude/settings.json itself.

These guard against drift between the permission rules, the hooks declared in
settings.json, and the actual scripts on disk. Run by CI on every PR that
touches .claude/.
"""
from __future__ import annotations

import ast
import json
import pathlib
import re

SETTINGS_PATH = pathlib.Path(".claude/settings.json")
HOOK_DIR = pathlib.Path(".claude/hooks")
SCRIPT_REF_RE = re.compile(r"\.claude/hooks/([\w\-]+\.py)")


def _settings(repo_root):
    return json.loads((repo_root / SETTINGS_PATH).read_text(encoding="utf-8"))


def test_settings_parses_as_json(repo_root):
    data = _settings(repo_root)
    assert isinstance(data, dict)


def test_permissions_structure(repo_root):
    perms = _settings(repo_root)["permissions"]
    assert perms["defaultMode"] == "default"
    for bucket in ("allow", "deny", "ask"):
        assert isinstance(perms[bucket], list), f"{bucket} must be a list"
        assert all(isinstance(rule, str) for rule in perms[bucket]), f"{bucket} entries must be strings"
        assert len(perms[bucket]) == len(set(perms[bucket])), f"{bucket} contains duplicates"


def test_deny_contains_critical_rules(repo_root):
    """If anyone deletes a critical deny rule, CI should fail."""
    deny = set(_settings(repo_root)["permissions"]["deny"])
    required = {
        "Bash(rm -rf:*)",
        "Bash(sudo:*)",
        "Bash(git push --force:*)",
        "Bash(git reset --hard:*)",
        "Read(./.env)",
        "Read(**/*.pem)",
        "Read(**/*.key)",
        "Read(**/.ssh/**)",
        "Write(./.env)",
        "Edit(./.env)",
        "WebFetch(domain:*)",
    }
    missing = required - deny
    assert not missing, f"deny list is missing critical rules: {missing}"


def test_ask_list_is_terse(repo_root):
    """The user chose a terse ask list — guard against accidental bloat."""
    ask = _settings(repo_root)["permissions"]["ask"]
    assert len(ask) <= 12, f"ask list has grown to {len(ask)} entries — keep it terse"


def test_webfetch_allowlist_is_exactly_these_domains(repo_root):
    """Domain allowlist drift is a security regression."""
    allow = _settings(repo_root)["permissions"]["allow"]
    webfetch = {rule for rule in allow if rule.startswith("WebFetch(domain:")}
    expected = {
        "WebFetch(domain:docs.anthropic.com)",
        "WebFetch(domain:pypi.org)",
        "WebFetch(domain:files.pythonhosted.org)",
        "WebFetch(domain:github.com)",
        "WebFetch(domain:raw.githubusercontent.com)",
    }
    assert webfetch == expected, (
        f"WebFetch allowlist changed.\nExpected: {expected}\nGot:      {webfetch}\n"
        "If this change is intentional, update test_settings.py to match."
    )


def test_every_hook_command_references_a_real_script(repo_root):
    """Catches typos in .claude/settings.json's hook command paths."""
    settings = _settings(repo_root)
    referenced: set[str] = set()
    for event in settings.get("hooks", {}).values():
        for matcher in event:
            for hook in matcher.get("hooks", []):
                cmd = hook.get("command", "")
                for match in SCRIPT_REF_RE.findall(cmd):
                    referenced.add(match)
    assert referenced, "no hook scripts referenced — settings.json may be misconfigured"
    for name in referenced:
        path = repo_root / HOOK_DIR / name
        assert path.is_file(), f"settings.json references missing hook: {path}"


def test_all_hook_scripts_have_a_settings_reference(repo_root):
    """Catches orphan scripts in .claude/hooks/ that aren't wired into settings.json."""
    on_disk = {p.name for p in (repo_root / HOOK_DIR).glob("*.py")}
    settings = _settings(repo_root)
    referenced: set[str] = set()
    for event in settings.get("hooks", {}).values():
        for matcher in event:
            for hook in matcher.get("hooks", []):
                referenced.update(SCRIPT_REF_RE.findall(hook.get("command", "")))
    orphans = on_disk - referenced
    assert not orphans, f"hooks on disk but not registered in settings.json: {orphans}"


def test_all_hook_scripts_parse_as_python(repo_root):
    """Syntax-check every hook before it ships."""
    for script in (repo_root / HOOK_DIR).glob("*.py"):
        source = script.read_text(encoding="utf-8")
        try:
            ast.parse(source, filename=str(script))
        except SyntaxError as exc:  # pragma: no cover — informative failure only
            raise AssertionError(f"{script.name} has a syntax error: {exc}") from exc


def test_pretooluse_matchers_cover_guarded_tools(repo_root):
    """The Bash hook should match Bash; the secret hook should match file I/O tools."""
    pretool = _settings(repo_root)["hooks"]["PreToolUse"]
    matchers = {m["matcher"] for m in pretool}
    assert "Bash" in matchers, "Bash PreToolUse matcher missing"
    file_io_matcher = next((m for m in matchers if "Read" in m or "Write" in m or "Edit" in m), None)
    assert file_io_matcher is not None, "File-I/O PreToolUse matcher missing"
    for tool in ("Read", "Write", "Edit", "NotebookEdit"):
        assert tool in file_io_matcher, f"{tool} not covered by PreToolUse matcher {file_io_matcher!r}"


def test_posttooluse_matches_everything(repo_root):
    """Audit log must capture every tool call, not a subset."""
    posttool = _settings(repo_root)["hooks"]["PostToolUse"]
    assert any(m.get("matcher") == "*" for m in posttool), "PostToolUse must have a '*' matcher for the audit log"
