"""
Shared configuration constants for lab-pc-manager.
All 4 team modules import paths, IPs, ports, and safety rules from here.
"""

from pathlib import Path

# Root project directory
BASE_DIR = Path(__file__).resolve().parent

# Isolated Lab Switch LAN Settings (No internet required)
ADMIN_IP = "192.168.10.1"
SUBNET = "192.168.10.0/24"
DHCP_RANGE_START = "192.168.10.100"
DHCP_RANGE_END = "192.168.10.150"

# Service Ports
SSH_PORT = 22
REPO_PORT = 8000
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000

# Base URL for Lab PCs downloading installers from Admin PC
REPO_BASE_URL = f"http://{ADMIN_IP}:{REPO_PORT}"

# Timeouts & Background Worker Intervals (in seconds)
PORT_CHECK_TIMEOUT = 1.5       # Fast TCP Port 22 check for Online/Offline status
WORKER_POLL_INTERVAL = 5       # How often worker checks PCs & queued tasks
SSH_CONNECT_TIMEOUT = 5        # Max time to establish SSH handshake
SSH_COMMAND_TIMEOUT = 300      # Max time for silent software installation (5 mins)

# Local Admin SSH Key Paths (Generated locally via scripts/generate_keys.sh, gitignored)
SSH_KEY_DIR = BASE_DIR / "keys"
SSH_PRIVATE_KEY_PATH = SSH_KEY_DIR / "lab_admin_ed25519"
SSH_PUBLIC_KEY_PATH = SSH_KEY_DIR / "lab_admin_ed25519.pub"

# Local Software Repository & SQLite Database Paths
PACKAGES_DIR = BASE_DIR / "network" / "packages"
MANIFEST_PATH = PACKAGES_DIR / "manifest.json"
DB_PATH = BASE_DIR / "web" / "lab_manager.db"

# Strict Safe-Cleanup Whitelists (Only contents inside these folders may be cleaned)
WINDOWS_ALLOWED_CLEANUP_PATHS = [
    r"C:\LabWorkspace",
    r"C:\Users\Student\Downloads",
    r"C:\Users\Student\Desktop",
    r"C:\Users\Student\Documents",
]

LINUX_ALLOWED_CLEANUP_PATHS = [
    "/home/student/LabWorkspace",
    "/home/student/Downloads",
    "/home/student/Desktop",
    "/home/student/Documents",
]
