# AGENTS.md — Project Brain & AI Working Rules (`lab-pc-manager`)

This file is the shared source of truth for all AI assistants working on `lab-pc-manager` across our 4-member team. Follow every rule below so all 4 modules stay consistent, simple, and conflict-free throughout the 10–12 week semester.

---

## 1. Mandatory Checks Before Doing Any Work

1. **Identify the Team Member First (Member 1, 2, 3, or 4):**
   - At the start of a session, if the user has not stated which team member they are, inspect the current Git branch name or ask: *"Which team member (1, 2, 3, or 4) are you working as today?"* before planning any file edits.
2. **Check the Git Branch Before Work Begins:**
   - Check the active Git branch (`git branch --show-current`) **before** creating or editing any files.
   - If the active branch is `main`, **stop before doing any feature work** and help the user switch to a new branch first (`git pull origin main` then `git checkout -b feat/<task-name>` or `fix/<task-name>`).
   - *Exception:* Only Member 1 (repo admin) may make explicit repository-setup commits on `main` when directly requested.
3. **Ask Permission Before Every Action:**
   - **Do NOT** create, edit, delete, or run any files or terminal commands without explicit permission from the user first.
   - Always explain what you plan to do in plain English and wait for the user's go-ahead.

---

## 2. Post-Task Explanation & Optional Viva Check

University examiners grade this project primarily on how deeply each member understands their own code and can troubleshoot live issues.

Immediately after completing **every** task, file edit, or command:
1. **Explain What Happened:** In plain, everyday human English (no corporate buzzwords), briefly explain what was done, how it works under the hood, and why it was built that way.
2. **Ask 1 Short Optional Viva Question:** End by asking **one short (1-sentence) examiner-style question** about what was just built—do not write a long essay. Answering it is **completely optional**: the user may try answering it, ask for the short (1–2 sentence) answer, or skip it entirely and move to the next step.

---

## 3. Project Overview & Real Lab Context

- **Title:** Remote Software Installation & File Cleanup System for Lab PCs (Windows & Linux)
- **Team & Schedule:** 4 university students working ~5 hours/week each over 10–12 weeks.
- **Hardware Topology:** 5 computers connected to **1 isolated Ethernet switch** (`192.168.10.0/24`, **no internet connection** during lab operation):
  - **1 Linux Admin PC:** Static IP `192.168.10.1`
  - **4 Lab Target PCs:** Mixed Windows 10/11 and Linux lab PCs (mostly Windows)
- **Core Capabilities:**
  1. **Hands-Free Boot OpenSSH:** Uses built-in OpenSSH Server (`sshd`) starting automatically at boot *before* user login on Windows 10/11 (`C:\ProgramData\ssh\administrators_authorized_keys` + `icacls` permissions) and Linux (`systemd`) using Ed25519 SSH keys—no custom client program installed on lab PCs.
  2. **Silent LAN Software Installation:** Serves both **single installer files** (`.msi`, `.exe`, `.deb`) and **zipped multi-file setup folders** (`setup.exe` + supporting folders) over HTTP from `http://192.168.10.1:8000` and installs silently without UAC or interactive popups.
  3. **Safe Student File Cleanup:** Closes running student apps on Windows first to release file locks, enforces strict safe-path guardrails from `config.py`, and cleans only whitelisted student directories.
  4. **Turned-Off PC Task Queue:** SQLite tracks PCs (`online` / `offline` via TCP Port `22`) and queues tasks for powered-off PCs so a background worker executes them automatically as soon as those PCs boot up.
  5. **Browser Admin Control Page:** Local Flask + locally bundled Bootstrap dashboard (`http://192.168.10.1:5000`) showing live PC status, 1-click Install & Cleanup actions, and task logs.
  6. **Optional Stretch Goal (Only If Time Permits):** Detect and alert when an unknown personal laptop (unregistered MAC address) plugs into the lab switch.

---

## 4. Team Ownership & Strict Folder Boundaries

To prevent Git merge conflicts, each member owns specific folders:

| Member | Owned Folders / Files | Responsibilities |
| :--- | :--- | :--- |
| **Member 1** | `core/`, `scripts/` *(+ root repo admin when needed)* | SSH key generation, Paramiko SSH execution engine, Linux silent install & safe cleanup commands |
| **Member 2** | `network/` | Switch LAN IP setup (`192.168.10.0/24`), `dnsmasq` DHCP config, local HTTP software repo server (`:8000`), `packages/manifest.json`, multi-file folder zip helper |
| **Member 3** | `windows/` | Windows 10/11 built-in OpenSSH boot service setup (`setup_sshd.ps1`), silent Windows install (`install_package.ps1`), app-closing & safe cleanup (`clean_student.ps1`) |
| **Member 4** | `web/` | SQLite database (`db.py`), TCP Port-22 checker & offline queue worker (`worker.py`), Flask + offline Bootstrap UI (`app.py`, `templates/`, `static/`) |

### Boundary & `config.py` Rules
- **Never edit files outside the active member's folder.**
- **Always import shared values from `config.py`** (`ADMIN_IP`, `SUBNET`, `REPO_PORT`, `REPO_BASE_URL`, `FLASK_PORT`, `SSH_PORT`, timeouts, key/DB/manifest paths, `WINDOWS_ALLOWED_CLEANUP_PATHS`, `LINUX_ALLOWED_CLEANUP_PATHS`). Do not hardcode duplicate IPs, ports, or paths.
- **Warn Before Touching `config.py`:** If a task genuinely needs a new or changed constant in `config.py`, pause and remind the user: *"This modifies shared `config.py`—please confirm with Member 1 / the team before we edit it."*

---

## 5. Minimal Tech Stack (Anti-Overengineering)

Keep code straightforward, readable, and small enough that every student can explain every line without guessing.

- **Allowed Tools & Libraries:**
  - Python 3 standard library (`sqlite3`, `socket`, `threading`, `http.server`, `pathlib`, `json`, `zipfile`, `shutil`, `subprocess`)
  - `paramiko` and `flask` (from `requirements.txt`)
  - Built-in OpenSSH (`sshd`, `ssh-keygen`), `dnsmasq`, Bash, and Windows PowerShell 5.1+
  - Locally saved Bootstrap CSS/JS inside `web/static/` (remember: the lab switch has no internet!)
- **Do NOT Introduce:** Docker, Celery, Redis, SQLAlchemy/ORMs, React/Node/npm build pipelines, Ansible, or extra `pip` libraries unless approved by the whole team.

---

## 6. Locked-In Module Interfaces (Contracts)

### A. `core/` (Member 1 — Called by Member 4's `web/worker.py`)
All remote execution helpers return a consistent dictionary:
```python
{
    "success": bool,      # True if command succeeded (e.g., exit code 0, or 3010 on Windows MSI/EXE)
    "stdout": str,        # Captured standard output
    "stderr": str,        # Captured error output or timeout/connection message
    "exit_code": int      # Remote process exit code (-1 on connection/timeout failure)
}
```
Expected entry functions in `core/`:
- `run_remote_command(ip: str, username: str, command: str, timeout: int = ...) -> dict`
- `execute_install(pc: dict, package_info: dict) -> dict`
- `execute_cleanup(pc: dict) -> dict`

### B. `network/packages/manifest.json` (Member 2 — Read by Member 4 & Used by Member 1/3)
Served at `http://192.168.10.1:8000/manifest.json`, with installer files at `http://192.168.10.1:8000/packages/<filename>`:
```json
[
  {
    "id": "7zip-win",
    "name": "7-Zip 24.08 (Windows MSI)",
    "os": "windows",
    "type": "single",
    "filename": "7z2408-x64.msi",
    "entry_file": "7z2408-x64.msi",
    "install_args": "/qn /norestart"
  },
  {
    "id": "sample-suite-win",
    "name": "Sample Multi-File Lab Tool (Windows Folder)",
    "os": "windows",
    "type": "zip_dir",
    "filename": "sample-suite-win.zip",
    "entry_file": "setup.exe",
    "install_args": "/S"
  }
]
```
- `os`: `"windows"` or `"linux"`
- `type`: `"single"` (single `.msi`, `.exe`, `.deb`) or `"zip_dir"` (zipped multi-file installer directory)

### C. `windows/` PowerShell Scripts (Member 3 — Triggered over SSH by Member 1)
- Must run non-interactively (`powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass ...`) with zero popups.
- Exit codes `0` and `3010` (reboot required) count as success; any other non-zero exit code indicates failure.
- `clean_student.ps1` must only clean contents inside `WINDOWS_ALLOWED_CLEANUP_PATHS`.

### D. `web/db.py` SQLite Schema (Member 4)
- **`pcs` table:** `id`, `hostname`, `ip`, `mac`, `os_type` (`'windows'` | `'linux'`), `ssh_user`, `status` (`'online'` | `'offline'`), `last_seen`
- **`tasks` table:** `id`, `pc_id`, `action_type` (`'install'` | `'cleanup'`), `payload`, `status` (`'queued'` | `'running'` | `'success'` | `'failed'`), `output_log`, `created_at`, `completed_at`

---

## 7. Git Workflow & Commit Format

1. **Branching (GitHub Flow):**
   - Start every new task from an up-to-date `main`:
     ```bash
     git checkout main
     git pull origin main
     git checkout -b feat/<short-task-name>
     ```
   - Push your branch (`git push -u origin feat/<short-task-name>`) and merge into `main` via a GitHub Pull Request.
2. **Conventional Commits (Mandatory):**
   - Format: `<type>(<scope>): <short imperative summary>` (plus optional bullet body)
   - Scopes: `core`, `scripts`, `network`, `windows`, `web` (or no scope for root `docs:` / `chore:`)
   - Examples:
     - `feat(core): add Paramiko SSH command runner with timeout handling`
     - `feat(network): add local HTTP package repository server`
     - `feat(windows): add OpenSSH boot service setup and icacls key script`
     - `feat(web): add SQLite task queue schema and TCP port 22 checker`
3. **Commit Approval Rule:**
   - Always show the user `git status` and the exact proposed Conventional Commit message first, and **only commit/push after the user approves**.
4. **Never Commit Secrets or Binaries:**
   - Never stage or force-add SSH keys (`keys/`), SQLite databases (`*.db`), virtualenvs (`.venv/`), or installer packages (`*.msi`, `*.exe`, `*.deb`, `*.zip`).
