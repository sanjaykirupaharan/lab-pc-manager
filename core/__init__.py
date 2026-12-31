"""
Member 1: Public interface for the core SSH execution engine.
Imported by Member 4's background task worker (web/worker.py).
"""

from core.ssh_client import run_remote_command


def test_ssh_connection(ip: str, username: str) -> dict:
    """Quick health check: runs 'whoami' over SSH to verify key authentication."""
    return run_remote_command(ip=ip, username=username, command="whoami", timeout=10)


def execute_install(pc: dict, package_info: dict) -> dict:
    """
    Dispatch silent software installation to a Windows or Linux lab PC.
    (Week 1 contract stub — full Linux & Windows install commands wire in Week 2.)
    """
    os_type = str(pc.get("os_type", "")).lower()
    pkg_name = package_info.get("name", package_info.get("id", "unknown"))

    if os_type not in ("windows", "linux"):
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Unsupported os_type '{os_type}' for PC {pc.get('ip')}.",
            "exit_code": -1,
        }

    return {
        "success": False,
        "stdout": "",
        "stderr": f"Install handler for '{pkg_name}' ({os_type}) scheduled for Week 2.",
        "exit_code": -1,
    }


def execute_cleanup(pc: dict) -> dict:
    """
    Dispatch safe student folder cleanup to a Windows or Linux lab PC.
    (Week 1 contract stub — full Linux & Windows cleanup commands wire in Week 2.)
    """
    os_type = str(pc.get("os_type", "")).lower()

    if os_type not in ("windows", "linux"):
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Unsupported os_type '{os_type}' for PC {pc.get('ip')}.",
            "exit_code": -1,
        }

    return {
        "success": False,
        "stdout": "",
        "stderr": f"Cleanup handler ({os_type}) scheduled for Week 2.",
        "exit_code": -1,
    }


__all__ = [
    "run_remote_command",
    "test_ssh_connection",
    "execute_install",
    "execute_cleanup",
]