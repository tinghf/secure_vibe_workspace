# Secure Vibe Coding — Python Devcontainer Template

A hardened, batteries-included starting point for "vibe coding" with **Claude Code** in Python.
The devcontainer enforces capability-dropped isolation, keeps your API key out of the image,
and ships with Pylance (strict) + Ruff pre-wired so the IDE catches mistakes before the model does.

> **This file (`TEMPLATE.md`) documents how to *use the template*.**
> When you spin up a new project from it, delete this file and replace it with a project-specific `README.md`.

---

## What you get

| Concern              | Decision                                                              |
| -------------------- | --------------------------------------------------------------------- |
| Host OS              | Windows 11 + WSL2 (Ubuntu 22.04) + VS Code (Dev Containers extension) |
| Container base       | `mcr.microsoft.com/devcontainers/python:1-3.11-bookworm`              |
| Container user       | `vscode` (non-root, UID-aligned with host)                            |
| Linux capabilities   | `--cap-drop=ALL` + minimal add-back (`CHOWN/SETUID/SETGID/DAC_OVERRIDE`) |
| Privilege escalation | Blocked via `--security-opt=no-new-privileges:true`                   |
| Inbound network      | None — `forwardPorts: []`, all auto-forwards ignored                  |
| Secrets              | `.env` (git-ignored) mounted via `--env-file`; **never baked into the image** |
| Persistence          | Bind mount into WSL2 ext4 (`/home/<you>/...`) — survives container/WSL crashes |
| AI                   | Claude Code CLI installed globally into a `vscode`-owned npm prefix   |
| Type checking        | Pylance, **strict** mode, workspace-wide diagnostics                  |
| Lint + format        | Ruff on save (`source.fixAll.ruff` + `source.organizeImports.ruff`)   |
| Tests                | `pytest` + `pytest-cov` + `pytest-asyncio` pre-pinned                 |

---

## Prerequisites

Install once per workstation:

1. **WSL2 with Ubuntu 22.04** — `wsl --install -d Ubuntu-22.04` from an elevated PowerShell.
2. **Docker Desktop** for Windows with the WSL2 backend enabled (Settings → Resources → WSL Integration → toggle your Ubuntu distro).
3. **VS Code** (Windows-side) with the official **Dev Containers** extension (`ms-vscode-remote.remote-containers`).
4. **An Anthropic API key** — generate one at <https://console.anthropic.com/settings/keys>.

> ⚠ Keep your project folder on the **WSL2 Linux filesystem** (e.g. `\\wsl$\Ubuntu-22.04\home\<you>\code\...`), not under `/mnt/c/`. The devcontainer assumes ext4 semantics for `delegated` mounts; placing the workspace on the Windows filesystem will cause I/O thrash and break file watchers.

---

## Quick start

From inside WSL2 (Ubuntu shell):

```bash
# 1. Create a new repo from this template (via GitHub UI) and clone it.
cd ~/code
git clone git@github.com:<you>/<your-new-repo>.git
cd <your-new-repo>

# 2. Provision your secret. The .env file is git-ignored.
cp .env.example .env
$EDITOR .env   # set ANTHROPIC_API_KEY=sk-ant-...

# 3. Open in VS Code, then reopen in the container.
code .
#   → Command Palette → "Dev Containers: Reopen in Container"
```

On first launch the container will:

1. Pull the Python 3.11 base image and the Node LTS feature.
2. Run `npm install -g @anthropic-ai/claude-code` into `/usr/local/share/npm-global` (vscode-owned).
3. Create `.venv` and install `requirements.txt`.

When the build finishes, open the integrated terminal and run:

```bash
claude --version    # confirms the CLI is on PATH
claude              # start a session — the key is already in the environment
```

---

## File map

```
.
├── .devcontainer/
│   └── devcontainer.json   # container image, runArgs, features, VS Code settings
├── .env.example            # template for ANTHROPIC_API_KEY (commit this)
├── .gitignore              # blocks .env, .venv, caches, secrets
├── requirements.txt        # pinned Python runtime + dev tooling
└── TEMPLATE.md             # this file — delete when forking into a real project
```

When you start a real project on top of this template, the typical first commits are:

1. Delete `TEMPLATE.md` and write a project-specific `README.md`.
2. Edit `requirements.txt` to match the libraries you actually need.
3. Add a `pyproject.toml` with your Ruff rules, `pytest` config, and package metadata.
4. Add `src/` and `tests/` directories.

---

## Security model

### Capability drops

`runArgs` in `devcontainer.json` starts the container with `--cap-drop=ALL` and re-adds only the four capabilities required for `apt`, `pip`, and `npm` to function as the `vscode` user:

| Capability     | Why it's needed                                                     |
| -------------- | ------------------------------------------------------------------- |
| `CHOWN`        | `pip install` and `npm install` set ownership on extracted files    |
| `SETUID`       | `sudo` (used by `onCreateCommand`) drops to `vscode`                |
| `SETGID`       | Group switching during install                                      |
| `DAC_OVERRIDE` | `pip` writes into `site-packages` owned by mixed UIDs during builds |

Everything else — `NET_ADMIN`, `SYS_ADMIN`, `SYS_PTRACE`, raw sockets, mount, etc. — is **gone**.

### No-new-privileges

`--security-opt=no-new-privileges:true` prevents any binary inside the container (including `sudo` and setuid executables) from gaining capabilities beyond what the process started with. Even if a dependency ships a malicious setuid binary, it cannot escalate.

### No inbound ports

`forwardPorts: []` plus `otherPortsAttributes.onAutoForward: "ignore"` means VS Code will not auto-publish any port the container opens. If your code starts a web server on `:8000`, traffic stays inside the container's network namespace unless you explicitly add the port to `forwardPorts`.

### Secret handling

- `.env` is git-ignored (see `.gitignore`).
- The key is delivered to the container only at runtime via `--env-file=${localWorkspaceFolder}/.env` — **it never lands in the image layer**, so `docker history` reveals nothing.
- `initializeCommand` copies `.env.example` → `.env` on first build so the mount doesn't fail; you must edit `.env` to provide a real key before Claude Code will authenticate.
- The Claude Code CLI itself caches session state under `.claude/` — those subdirectories are git-ignored (`cache/`, `logs/`, `sessions/`, `tmp/`).

### Storage durability

The workspace is a `bind` mount with `consistency: delegated`. Because the source lives on WSL2's ext4 filesystem (`/home/<you>/...`), file edits flush to disk independent of container or WSL lifecycle — a container crash, `wsl --shutdown`, or Windows reboot will not lose work.

---

## Guardrails for Claude Code

The container is your **hard** isolation boundary. On top of it, this template ships an
application-layer guardrail stack so the AI agent itself cannot foot-gun you: destructive
shell commands are refused, secret files are unreadable, dangerous git operations require
approval, and every tool call is recorded. The guardrails live entirely under `.claude/`
and are version-controlled, so a fresh clone gets identical protection.

### Layered defense

| Layer            | Where it lives                       | What it gates                                            | Bypassable?                                  |
| ---------------- | ------------------------------------ | -------------------------------------------------------- | -------------------------------------------- |
| Container        | `.devcontainer/devcontainer.json`    | Linux capabilities, network, host filesystem             | No — kernel-enforced                         |
| Permissions      | `.claude/settings.json` → `permissions` | Tool calls matching glob patterns                        | `deny` never; `ask` always prompts the user  |
| Hooks            | `.claude/settings.json` → `hooks` + `.claude/hooks/*.py` | Arbitrary scripts on `PreToolUse` / `PostToolUse` / `UserPromptSubmit` / `SessionStart` | Only by editing the script and committing it |
| User awareness   | This `## Guardrails` section         | Habits and conventions for the human at the keyboard     | Up to you                                    |

### What's enforced

**Bash command refusal (hook: `block-dangerous-bash.py`)**
- `rm -rf /`, `rm -rf ~`, `rm -rf $HOME`, and recursive `rm` against a bare glob.
- Fork bombs (`:(){ :|:& };:`).
- `curl … | sh` / `wget … | bash` and base64-decode-and-execute payloads.
- `sudo` and `su -` (not needed — the container runs as a non-root user).
- `chmod -R 777` and `chmod 777 /…`.
- `dd of=/dev/sdX`, `mkfs.*`, redirects into block devices.
- `git push --force[-with-lease]`, `git reset --hard`, `git clean -fd[x]`.
- Writes (`>`, `>>`, `tee`, `cp`, `mv`, `rm`) into `/etc/`, `/boot/`, `/usr/`, `/sbin/`.
- Global `npm install -g …` (use `postCreateCommand` so it's reproducible).
- Opaque `eval $(…)` expressions.

**File path refusal (hook: `block-secret-access.py`)**
- Reads, writes, or edits to `.env`, `.env.*` (except `.env.example`, which is the safe template).
- `*.pem`, `*.key`, `*.p12`, `*.pfx`, and any path containing `id_rsa` / `id_ed25519` / `id_ecdsa`.
- Any path traversing `.ssh/`, `secrets/`, `.aws/`, `.gcp/`, `.azure/`, `.kube/`, `.gnupg/`, `.anthropic/`.
- `credentials*`, `.netrc`, `.pypirc`, `.npmrc`, `.pgpass`.

**Prompt secret-scanning (hook: `validate-prompt.py`)**
Submitting a prompt that contains a high-confidence credential pattern is blocked **before**
the prompt reaches the model:
- `sk-ant-api03-…` / `sk-ant-admin01-…` (Anthropic)
- `sk-…32+` (OpenAI), `AKIA…` / `ASIA…` (AWS), `ghp_/gho_/ghs_/ghu_` (GitHub),
  `glpat-…` (GitLab), `xox[abps]-…` (Slack), `AIza…` (Google), `npm_…`, `hf_…`,
  PEM `-----BEGIN PRIVATE KEY-----` blocks.

If a real key was pasted: **rotate it.** Treat any value that reached your clipboard while
unredacted as compromised.

**Approval-required operations (permissions: `ask`)**
These run only with an explicit "yes" from you at the prompt:
- `git push …`, `git commit …`
- `pip install …`, `pip uninstall …`, `npm install …`, `npx …`

**WebFetch allowlist (permissions: `allow` for these domains; `deny` for everything else)**
- `docs.anthropic.com`
- `pypi.org`, `files.pythonhosted.org`
- `github.com`, `raw.githubusercontent.com`

Anything else returns "denied" without ever leaving the container.

**Audit log (hook: `audit-log.py`)**
Every tool call (Bash, Read, Write, Edit, WebFetch, …) appends one JSON line to
`.claude/logs/audit.jsonl`:

```json
{"ts":"2026-05-15T16:42:08Z","session":"…","tool":"Bash","args_hash":"a3f1c0e9bb12","cmd":"pytest -x","path":"","cwd":"/workspaces/secure_vibe_workspace","error":null}
```

Bash commands are recorded verbatim (truncated at 500 chars); for other tools the input is
SHA-256 hashed so prompt content and file bodies are **not** echoed back to disk. Inspect with
`jq`:

```bash
jq 'select(.tool=="Bash")' .claude/logs/audit.jsonl     # all shell commands
jq 'select(.error)' .claude/logs/audit.jsonl            # everything that failed
jq -r '.ts + " " + .tool + " " + (.cmd // .path // "")' .claude/logs/audit.jsonl | tail
```

The log is git-ignored — it's a local forensic artifact, not a shared record.

### User-awareness checklist

The container and hooks catch *mistakes*. They cannot catch *bad habits*. When working
with Claude Code in this template, hold yourself to these rules — they keep your reviews
short and your incidents zero:

- **Use the venv interpreter.** `.venv/bin/python`, `.venv/bin/pytest`, `.venv/bin/ruff`.
  System Python is for bootstrapping only; libraries you import in your code must come
  from the venv that `requirements.txt` defines.
- **Lint and test before you let Claude commit.** Run `ruff check --fix` and `pytest`
  yourself, or have Claude run them, before any `git commit`. The `ask` rule will prompt
  you on every commit — use that pause.
- **Never use `--no-verify`, `--force`, or `--force-with-lease`** unless you've typed it
  out yourself in the terminal for a specific reason. The hook blocks force-push outright;
  don't ask Claude to work around it.
- **Don't ask Claude to edit `.env`.** The hook blocks it. If a new variable is needed,
  add the placeholder to `.env.example`, commit that, and edit the real `.env` yourself.
- **Propose first for non-trivial scope.** If the change crosses more than two files or
  touches `requirements.txt`, `.devcontainer/`, or `.claude/`, ask Claude to outline the
  plan before implementing. Approve, then let it write.
- **Treat the audit log as evidence, not noise.** When something feels off, `jq` through
  `.claude/logs/audit.jsonl` for the session ID and you have a complete tool-call timeline.
- **Loosen guardrails in a commit, not in chat.** If a hook is wrong for your project,
  edit `.claude/settings.json` or the hook script and commit the change with rationale.
  Don't disable rules by talking the model into a workaround.

### Extending the guardrails

| If you want to …                          | Edit                                                                            |
| ----------------------------------------- | ------------------------------------------------------------------------------- |
| Always-deny a new bash pattern            | `.claude/hooks/block-dangerous-bash.py` → add `(regex, reason)` to `DANGEROUS`  |
| Always-deny a new file/dir pattern        | `.claude/hooks/block-secret-access.py` → `SECRET_PATTERNS` / `SECRET_DIR_SEGMENTS` |
| Auto-approve a routine command            | `.claude/settings.json` → `permissions.allow` (use `Bash(cmd:*)` for prefix)    |
| Prompt-on-use for a sensitive command     | `.claude/settings.json` → `permissions.ask`                                     |
| Add an allowed WebFetch domain            | `.claude/settings.json` → `permissions.allow` → `WebFetch(domain:example.com)`  |
| Add a credential regex to the prompt scan | `.claude/hooks/validate-prompt.py` → `PATTERNS`                                 |
| Per-user override that stays off git      | Create `.claude/settings.local.json` — already git-ignored                      |

Test changes with `claude` in the integrated terminal; failed hooks print to stderr with a
`[guardrail]` prefix, so you'll see immediately whether the new rule fires as intended.

### Guardrail test suite

The guardrails layer ships with its own automated test suite. Whenever you change a hook
or a permission rule, the suite must stay green — it's how you know the security contract
still holds.

**Where the tests live and why**

| Path                          | Purpose                                                                      |
| ----------------------------- | ---------------------------------------------------------------------------- |
| `.claude/tests/conftest.py`   | `run_hook` / `run_hook_raw` fixtures — spawn hooks as subprocesses with JSON on stdin |
| `.claude/tests/test_block_dangerous_bash.py` | 30 destructive bash patterns × must-block, 20 safe commands × must-allow |
| `.claude/tests/test_block_secret_access.py`  | 19 secret paths × 4 tools × must-block, 12 non-secret paths × must-allow  |
| `.claude/tests/test_validate_prompt.py`      | 18 synthetic credential patterns × must-block, 10 clean prompts × must-allow; verifies the rejection message redacts the matched substring |
| `.claude/tests/test_audit_log.py`            | JSONL schema, command truncation, append-not-overwrite, fail-open on unwritable log |
| `.claude/tests/test_session_banner.py`       | Banner reaches stderr, model note reaches stdout, no `decision` is emitted    |
| `.claude/tests/test_settings.py`             | Lints `.claude/settings.json` itself: required deny rules present, WebFetch allowlist unchanged, every referenced hook script exists, no orphan scripts, every hook syntactically valid Python, `*` matcher present on `PostToolUse` |

Test files are co-located with the hooks they verify — delete `.claude/`, the guardrail
subsystem (production code *and* its tests) goes with it.

**How derived projects stay clean**

`pyproject.toml` declares `testpaths = ["tests"]` and `norecursedirs = [".claude", …]`.
Two layers of belt-and-suspenders:

```bash
pytest                  # derived project: collects ./tests only — guardrail tests invisible
pytest .claude/tests/   # CI: explicit path overrides testpaths, runs the guardrail suite
```

So your project tests and the guardrail tests **never share the same `pytest` invocation**.
A developer running `pytest` from the repo root will see exactly their own `tests/` —
nothing else — and the guardrail tests neither slow them down nor produce confusing
output about hooks they didn't write.

**Run the suite locally**

```bash
.venv/bin/pytest .claude/tests/ -v        # full run, verbose
.venv/bin/pytest .claude/tests/ -x        # stop on first failure
.venv/bin/pytest .claude/tests/test_block_dangerous_bash.py -k "force"   # focused
```

The suite uses only the Python stdlib + `pytest`. It does not import the rest of
`requirements.txt`, so it runs even on a freshly-cloned repo before `.venv` is built —
useful when you want to verify guardrails before any other setup.

**Continuous integration**

`.github/workflows/guardrails.yml` runs on every push and pull request that touches
`.claude/**`, `pyproject.toml`, or the workflow file itself. Path filters mean the
workflow stays **off** the critical path for normal commits — it only burns CI minutes
when the guardrails layer is actually being modified.

The job, in order:

1. `actions/checkout` and `actions/setup-python@v5` (Python 3.11).
2. `pip install pytest`.
3. `python -c "json.load(open('.claude/settings.json'))"` — fail-fast if settings.json doesn't parse.
4. `python -m compileall -q .claude/hooks` — byte-compile every hook (catches syntax errors).
5. `pytest .claude/tests/ -v --tb=short` — the full suite.
6. Inline sanity check: pipe a `rm -rf /` payload through `block-dangerous-bash.py` and assert the exit code is non-zero — guards against the hooks accidentally being made executable-but-silent.

Total runtime is under a minute and the runner uses `actions/setup-python` cache, so the
overhead per push is negligible. The workflow declares `permissions: contents: read` —
it cannot push, comment, or release.

**Adding a new guardrail = adding a new test**

The workflow is the contract. When you tighten a rule:

1. Add the deny entry / new hook regex / new pattern.
2. Add a parametrized case to the matching test file that asserts the rule fires.
3. Add (if relevant) a counter-example to the "allowed" list that asserts the rule
   doesn't over-block.
4. Run `pytest .claude/tests/` locally.
5. Commit. CI re-runs the suite on the PR and on `main` after merge.

When you loosen a rule, the test for that case will fail — that's a forcing function:
either update the test (deliberately weakening the contract, visible in the diff) or
restore the rule. Either way the change is reviewable.

---

## Customizing the template

### Change the Python version

Edit `image` in `.devcontainer/devcontainer.json`:

```jsonc
"image": "mcr.microsoft.com/devcontainers/python:1-3.12-bookworm"
```

Rebuild with **Dev Containers: Rebuild Container**.

### Loosen capabilities (only if you must)

If a tool needs an extra capability, add it explicitly — never use `--privileged`:

```jsonc
"runArgs": [
  "--cap-drop=ALL",
  "--cap-add=NET_RAW",   // example: needed for `ping`
  // ...
]
```

Document *why* in the commit message.

### Add an extension or VS Code setting

`customizations.vscode.extensions` and `customizations.vscode.settings` in `devcontainer.json` are the source of truth — they apply to every developer who opens the project. Avoid putting team-wide settings in `.vscode/settings.json` unless they must run outside the container.

### Pin Ruff rules

Add a `pyproject.toml` with `[tool.ruff]` configuration; both the CLI (`ruff` in `requirements.txt`) and the VS Code extension (`ruff.importStrategy: "fromEnvironment"`) will pick it up automatically.

---

## Troubleshooting

**`docker: failed to read --env-file`**
You skipped step 2 of the quick start. Run `cp .env.example .env` from the repo root before reopening in container. The `initializeCommand` normally does this for you; if it failed, your shell's `cp` may not be on PATH from the host context.

**`claude: command not found` after the build**
The `postCreateCommand` installed Claude Code into `/usr/local/share/npm-global/bin`, which is added to `PATH` via `remoteEnv`. Reload the VS Code window (**Developer: Reload Window**) so the new env is picked up by the integrated terminal.

**File watcher exhaustion or slow saves**
Confirm the workspace is on the WSL2 ext4 filesystem, not on `/mnt/c/`. Check with `pwd` inside the container — it should be `/workspaces/<repo>`, and the corresponding host path should be `\\wsl$\Ubuntu-22.04\home\...`.

**Ruff isn't formatting on save**
`ruff.importStrategy` is set to `fromEnvironment`, so the extension uses the version pinned in `requirements.txt`. If `.venv` wasn't created (e.g., `postCreateCommand` failed mid-way), open a terminal and run `python -m venv .venv && .venv/bin/pip install -r requirements.txt`, then reload the window.

**Pylance reports `unknown import` for an installed package**
Confirm `python.defaultInterpreterPath` resolves to `.venv/bin/python` — open the Command Palette → **Python: Select Interpreter** and pick the `.venv` interpreter inside `/workspaces/<repo>`.

---

## License

This template imposes no license on its contents. Add your project's `LICENSE` file when you fork.
