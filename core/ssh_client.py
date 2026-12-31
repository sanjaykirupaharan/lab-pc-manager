"""
Paramiko SSH execution wrapper for running non-interactive commands
on Windows 10/11 and Linux lab PCs using Ed25519 key authentication.
"""

import socket
from pathlib import Path
import paramiko

import config


def run_remote_command(
    ip: str,
    username: str,
    command: str,
    timeout: int = config.SSH_COMMAND_TIMEOUT,
    key_path: Path = config.SSH_PRIVATE_KEY_PATH,
    port: int = config.SSH_PORT,
    success_exit_codes: tuple[int, ...] = (0,),
) -> dict:
    """
    Connect to a target lab PC via SSH, run a single command, and return
    the standard team contract dictionary:
        {"success": bool, "stdout": str, "stderr": str, "exit_code": int}
    """
    key_file = Path(key_path)
    if not key_file.is_file():
        return {
            "success": False,
            "stdout": "",
            "stderr": (
                f"Admin SSH private key not found at {key_file}. "
                "Run ./scripts/generate_keys.sh first."
            ),
            "exit_code": -1,
        }

    client = paramiko.SSHClient()
    # Trust lab PC host keys automatically on our isolated switch LAN
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        private_key = paramiko.Ed25519Key.from_private_key_file(str(key_file))

        client.connect(
            hostname=ip,
            port=port,
            username=username,
            pkey=private_key,
            timeout=config.SSH_CONNECT_TIMEOUT,
            banner_timeout=config.SSH_CONNECT_TIMEOUT,
            auth_timeout=config.SSH_CONNECT_TIMEOUT,
            look_for_keys=False,
            allow_agent=False,
        )

        stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
        # Close stdin immediately so a remote program can never hang waiting for keyboard input
        stdin.close()

        # Drain stdout/stderr before recv_exit_status() so large installer outputs never deadlock
        out_text = stdout.read().decode("utf-8", errors="replace").strip()
        err_text = stderr.read().decode("utf-8", errors="replace").strip()
        exit_code = stdout.channel.recv_exit_status()

        return {
            "success": exit_code in success_exit_codes,
            "stdout": out_text,
            "stderr": err_text,
            "exit_code": exit_code,
        }

    except paramiko.AuthenticationException:
        return {
            "success": False,
            "stdout": "",
            "stderr": (
                f"SSH authentication failed for {username}@{ip} "
                "(check authorized_keys and Windows icacls permissions)."
            ),
            "exit_code": -1,
        }
    except (socket.timeout, TimeoutError):
        return {
            "success": False,
            "stdout": "",
            "stderr": f"SSH connection or command timed out on {ip}.",
            "exit_code": -1,
        }
    except (paramiko.SSHException, OSError) as exc:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"SSH error connecting to {ip}: {exc}",
            "exit_code": -1,
        }
    finally:
        client.close()