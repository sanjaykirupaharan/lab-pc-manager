"""
Member 4: SQLite database helper for tracking lab PCs and the offline task queue.
Uses Python's built-in sqlite3 and DB_PATH from config.py.
"""

from datetime import datetime
import sqlite3
from typing import Optional

from config import DB_PATH


def _now_str() -> str:
    """Return the current local timestamp formatted for SQLite storage."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection to DB_PATH with dict-like rows and foreign keys enabled."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Create the pcs and tasks tables if they do not already exist."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS pcs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hostname TEXT NOT NULL,
                    ip TEXT NOT NULL UNIQUE,
                    mac TEXT NOT NULL DEFAULT '',
                    os_type TEXT NOT NULL CHECK (os_type IN ('windows', 'linux')),
                    ssh_user TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'offline' CHECK (status IN ('online', 'offline')),
                    last_seen TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pc_id INTEGER NOT NULL,
                    action_type TEXT NOT NULL CHECK (action_type IN ('install', 'cleanup')),
                    payload TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'success', 'failed')),
                    output_log TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    FOREIGN KEY (pc_id) REFERENCES pcs (id) ON DELETE CASCADE
                );
                """
            )
    finally:
        conn.close()


def add_pc(
    hostname: str,
    ip: str,
    mac: str,
    os_type: str,
    ssh_user: str,
) -> int:
    """Insert a new lab PC and return its generated row ID."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO pcs (hostname, ip, mac, os_type, ssh_user, status)
                VALUES (?, ?, ?, ?, ?, 'offline');
                """,
                (hostname.strip(), ip.strip(), mac.strip(), os_type.strip().lower(), ssh_user.strip()),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_all_pcs() -> list[dict]:
    """Return all registered lab PCs ordered by ID."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM pcs ORDER BY id ASC;").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_pc_by_id(pc_id: int) -> Optional[dict]:
    """Return a single lab PC by ID, or None if not found."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM pcs WHERE id = ?;", (pc_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_pc_status(pc_id: int, status: str, last_seen: Optional[str] = None) -> None:
    """Update a PC's online/offline status and optionally its last_seen timestamp."""
    conn = get_connection()
    try:
        with conn:
            if last_seen is not None:
                conn.execute(
                    "UPDATE pcs SET status = ?, last_seen = ? WHERE id = ?;",
                    (status, last_seen, pc_id),
                )
            else:
                conn.execute(
                    "UPDATE pcs SET status = ? WHERE id = ?;",
                    (status, pc_id),
                )
    finally:
        conn.close()


def delete_pc(pc_id: int) -> None:
    """Remove a lab PC and its associated tasks from the database."""
    conn = get_connection()
    try:
        with conn:
            conn.execute("DELETE FROM pcs WHERE id = ?;", (pc_id,))
    finally:
        conn.close()


def enqueue_task(pc_id: int, action_type: str, payload: str = "") -> int:
    """Add a new install or cleanup task to the queue and return its task ID."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (pc_id, action_type, payload, status, created_at)
                VALUES (?, ?, ?, 'queued', ?);
                """,
                (pc_id, action_type.strip().lower(), payload.strip(), _now_str()),
            )
            return cursor.lastrowid
    finally:
        conn.close()


def get_queued_tasks_for_online_pcs() -> list[dict]:
    """Return queued tasks whose target PC is currently online, oldest first."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                tasks.id,
                tasks.pc_id,
                tasks.action_type,
                tasks.payload,
                tasks.status,
                tasks.created_at,
                pcs.hostname,
                pcs.ip,
                pcs.mac,
                pcs.os_type,
                pcs.ssh_user
            FROM tasks
            JOIN pcs ON tasks.pc_id = pcs.id
            WHERE tasks.status = 'queued' AND pcs.status = 'online'
            ORDER BY tasks.created_at ASC, tasks.id ASC;
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def update_task_status(
    task_id: int,
    status: str,
    output_log: str = "",
    completed_at: Optional[str] = None,
) -> None:
    """Update a task's status, output log, and completion timestamp."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                UPDATE tasks
                SET status = ?, output_log = ?, completed_at = ?
                WHERE id = ?;
                """,
                (status, output_log, completed_at, task_id),
            )
    finally:
        conn.close()


def get_recent_tasks(limit: int = 50) -> list[dict]:
    """Return the most recent tasks joined with their target PC details."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                tasks.*,
                pcs.hostname,
                pcs.ip,
                pcs.os_type
            FROM tasks
            JOIN pcs ON tasks.pc_id = pcs.id
            ORDER BY tasks.id DESC
            LIMIT ?;
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
