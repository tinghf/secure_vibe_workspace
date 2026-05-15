# Secure Vibe Coding — Python Devcontainer Template

> **You're looking at a GitHub template, not a project.** Click **Use this template** above
> to create your own repository from it, then follow [TEMPLATE.md](TEMPLATE.md) to bring up
> the environment. **Step 1 after that: rewrite this `README.md` to describe *your* project**
> — the text below describes the template and becomes misleading the moment it lives in your repo.

A hardened Python 3.11 devcontainer for "vibe coding" with [Claude Code](https://docs.anthropic.com/claude-code).
Capability-dropped container, secret-aware AI guardrails with a 231-case test suite, and a
strict-by-default editor stack — pre-wired for the moment you open the workspace.

## What you get

- **Hardened devcontainer** — `--cap-drop=ALL` + `no-new-privileges`, non-root `vscode` user, no inbound ports, secrets mounted via `--env-file` and never baked into the image.
- **Python 3.11 + Pylance (strict) + Ruff** — format-on-save, organize-imports-on-save, workspace-wide diagnostics, single source of truth via `pyproject.toml`.
- **Claude Code guardrails** — 30 permission deny rules, 5 enforcement hooks (destructive-bash blocking, secret-path refusal, prompt secret-scanner, JSONL audit log, session banner), WebFetch limited to 5 allowlisted domains.
- **Contract-enforced** — 231-case `pytest` suite under [.claude/tests/](.claude/tests/) prevents anyone from quietly weakening the guardrails; runs in CI on every PR that touches `.claude/**`.
- **Reproducible** — [requirements.txt](requirements.txt), [pyproject.toml](pyproject.toml), and [.devcontainer/devcontainer.json](.devcontainer/devcontainer.json) describe the entire stack. `git clone` → *Reopen in Container* and you're done.

## Quick start

1. Click **Use this template** at the top of this page → **Create a new repository**.
2. Clone your new repo inside WSL2 (Ubuntu 22.04), open it in VS Code, and choose **Dev Containers: Reopen in Container**.
3. Read [TEMPLATE.md](TEMPLATE.md) for the full setup, security model, guardrail inventory, and test/CI documentation.

## CI

The `Guardrails CI` workflow ([.github/workflows/guardrails.yml](.github/workflows/guardrails.yml))
runs on every push and pull request that touches `.claude/**`, `pyproject.toml`, or the workflow
itself. To wire up the status badge in your forked README, paste this line and substitute your
own `owner/repo`:

```markdown
![Guardrails CI](https://github.com/<owner>/<repo>/actions/workflows/guardrails.yml/badge.svg)
```

## First steps after using this template

The order matters — do these before you write any application code:

1. **Rewrite this `README.md`.** Replace this entire file with a description of *your* project. The text above describes the template, not what you are building.
2. **Delete [TEMPLATE.md](TEMPLATE.md).** It documents *using the template*, not running your project. After step 1, no remaining link points to it.
3. **Edit [.env.example](.env.example)** to declare additional environment variables your project needs, then `cp .env.example .env` and fill in real values (`.env` is git-ignored).
4. **Add a `[project]` table to [pyproject.toml](pyproject.toml)** with your package name, version, and runtime dependencies. Migrate `httpx`, `pydantic`, etc. out of `requirements.txt` into `[project.dependencies]` as you go.
5. **Customize [.claude/settings.json](.claude/settings.json)** if your project needs different guardrails — and add the matching test cases to [.claude/tests/](.claude/tests/) so the change is visible in your PR diff.

## License

This template imposes no license on its contents. Add your project's `LICENSE` file as part of the cleanup above.
