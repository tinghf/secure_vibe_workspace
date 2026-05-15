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
