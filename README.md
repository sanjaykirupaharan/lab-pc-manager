# Lab PC Manager (`lab-pc-manager`)

Remote Software Installation & Student File Cleanup System for mixed Windows 10/11 and Linux university lab PCs over an isolated Ethernet switch LAN (`192.168.10.0/24`).

## Key Capabilities
- **Hands-Free Boot SSH:** Uses built-in OpenSSH Server (`sshd`) running automatically at boot (before user login) on Windows 10/11 and Linux with Ed25519 key authentication—no custom agent app or manual login needed.
- **Offline LAN Software Installation:** Hosts both single-file installers (`.msi`, `.exe`, `.deb`) and zipped multi-file setup folders (`setup.exe` + supporting directories) over HTTP from the Admin PC (`192.168.10.1:8000`) and installs silently.
- **Safe Student File Cleanup:** Closes running student apps on Windows to release file locks, enforces strict folder whitelists, and cleans designated student directories.
- **Turned-Off PC Task Queue:** Tracks live reachability via TCP Port `22` in SQLite and automatically runs queued install/cleanup jobs as soon as powered-off lab PCs turn on.
- **Web Admin Control Panel:** Local Flask + offline-bundled Bootstrap dashboard (`http://192.168.10.1:5000`).

---

## Project Structure & Team Ownership

To avoid Git merge conflicts, each team member owns a dedicated directory:

```text
lab-pc-manager/
├── config.py                  # Shared IPs, ports, timeouts, paths & safe-cleanup whitelists
├── requirements.txt           # Python dependencies (flask, paramiko)
├── core/                      # Member 1: Paramiko SSH engine & Linux remote install/cleanup
├── scripts/                   # Member 1: Admin PC SSH key generation & helper scripts
├── network/                   # Member 2: Switch LAN config, dnsmasq DHCP & HTTP software repo (:8000)
│   └── packages/              # manifest.json + gitignored local installer binaries
├── windows/                   # Member 3: Windows 10/11 OpenSSH boot setup & PowerShell scripts
└── web/                       # Member 4: SQLite DB, TCP Port-22 offline queue worker & Flask UI (:5000)
    ├── static/                # Local offline Bootstrap assets (no internet CDN required)
    └── templates/             # HTML templates
```

---

## Git Workflow for Team Members

1. Clone the repository and create a local Python virtual environment:
   ```bash
   git clone <REPO_URL>
   cd lab-pc-manager
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Work on your own feature branch instead of committing directly to `main`:
   - Member 1: `git checkout -b feat/core-ssh`
   - Member 2: `git checkout -b feat/network-repo`
   - Member 3: `git checkout -b feat/windows-scripts`
   - Member 4: `git checkout -b feat/web-queue`
3. Only modify files inside your assigned folder (ask the group before changing `config.py`).
4. Open a Pull Request into `main` when a task is tested and ready.
