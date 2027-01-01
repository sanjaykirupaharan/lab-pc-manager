"""
Member 4: Background TCP Port-22 reachability checker and offline task queue worker.
Polls lab PCs every WORKER_POLL_INTERVAL seconds and runs queued tasks via core/.
"""

from datetime import datetime
import json
import socket
import threading
import time
from typing import Optional

from config import MANIFEST_PATH, PORT_CHECK_TIMEOUT, SSH_PORT, WORKER_POLL_INTERVAL
from core import execute_cleanup, execute_install
from web import db

_worker_lock = threading.Lock()
_worker_thread: Optional[threading.Thread] = None


def _now_str() -> str:
    """Return the current local timestamp formatted for SQLite logs."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def check_pc_online(ip: str) -> bool:
    """Return True if TCP Port 22 responds within PORT_CHECK_TIMEOUT seconds."""
    try:
        with socket.create_connection((ip, SSH_PORT), timeout=PORT_CHECK_TIMEOUT):
            return True
    except OSError:
        return False


def load_manifest() -> list[dict]:
    """Load available software packages from MANIFEST_PATH."""
    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def find_package_by_id(package_id: str) -> Optional[dict]:
    """Look up a single package entry in manifest.json by its 'id'."""
    for pkg in load_manifest():
        if pkg.get("id") == package_id:
            return pkg
    return None


def refresh_all_pc_statuses() -> None:
    """Probe TCP Port 22 on every registered PC and update its status in SQLite."""
    for pc in db.get_all_pcs():
        is_online = check_pc_online(pc["ip"])
        if is_online:
            db.update_pc_status(pc["id"], "online", last_seen=_now_str())
        else:
            db.update_pc_status(pc["id"], "offline")


def _format_result_log(result: dict) -> str:
    """Format a core/ execution result dict into a readable task log string."""
    exit_code = result.get("exit_code", -1)
    stdout = (result.get("stdout") or "").strip()
    stderr = (result.get("stderr") or "").strip()

    parts = [f"exit_code={exit_code}"]
    if stdout:
        parts.append(f"stdout:\n{stdout}")
    if stderr:
        parts.append(f"stderr:\n{stderr}")
    return "\n".join(parts)


def process_queued_tasks() -> None:
    """Execute all queued tasks whose target PC is currently online."""
    pending_tasks = db.get_queued_tasks_for_online_pcs()
    for task in pending_tasks:
        task_id = task["id"]
        action_type = task["action_type"]
        pc_info = {
            "id": task["pc_id"],
            "hostname": task["hostname"],
            "ip": task["ip"],
            "mac": task["mac"],
            "os_type": task["os_type"],
            "ssh_user": task["ssh_user"],
        }

        db.update_task_status(task_id, "running", output_log="Starting task...")

        try:
            if action_type == "install":
                package_id = task["payload"]
                package_info = find_package_by_id(package_id)
                if not package_info:
                    result = {
                        "success": False,
                        "stdout": "",
                        "stderr": f"Package '{package_id}' not found in manifest.json.",
                        "exit_code": -1,
                    }
                else:
                    result = execute_install(pc_info, package_info)
            elif action_type == "cleanup":
                result = execute_cleanup(pc_info)
            else:
                result = {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Unknown action_type '{action_type}'.",
                    "exit_code": -1,
                }
        except Exception as exc:
            result = {
                "success": False,
                "stdout": "",
                "stderr": f"Worker exception: {exc}",
                "exit_code": -1,
            }

        final_status = "success" if result.get("success") else "failed"
        db.update_task_status(
            task_id,
            final_status,
            output_log=_format_result_log(result),
            completed_at=_now_str(),
        )


def run_poll_cycle() -> None:
    """Run one full check: update PC online/offline statuses, then process queued tasks."""
    refresh_all_pc_statuses()
    process_queued_tasks()


def _worker_loop(stop_event: threading.Event) -> None:
    """Background loop that polls PCs and executes queued tasks until stopped."""
    while not stop_event.is_set():
        try:
            run_poll_cycle()
        except Exception as exc:
            print(f"[worker] Unexpected poll cycle error: {exc}")
        stop_event.wait(WORKER_POLL_INTERVAL)


def start_worker(stop_event: Optional[threading.Event] = None) -> threading.Thread:
    """Start the background worker thread once and return it."""
    global _worker_thread
    with _worker_lock:
        if _worker_thread is not None and _worker_thread.is_alive():
            return _worker_thread

        event = stop_event or threading.Event()
        _worker_thread = threading.Thread(
            target=_worker_loop,
            args=(event,),
            name="lab-pc-worker",
            daemon=True,
        )
        _worker_thread.start()
        return _worker_thread
