"""
database.py - SQLite wrapper for the Reminder Assistant.
Handles all persistence for tasks/reminders locally (no cloud).
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "reminders.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    """Create the tasks table if it doesn't already exist."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name    TEXT    NOT NULL,
                due_datetime TEXT,
                confidence   REAL    DEFAULT 0.0,
                status       TEXT    DEFAULT 'pending',
                created_at   TEXT    NOT NULL
            )
        """)
        conn.commit()


def insert_task(task_name: str, due_datetime: str, confidence: float) -> int:
    """Insert a new task and return its row id."""
    created_at = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (task_name, due_datetime, confidence, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (task_name, due_datetime, confidence, created_at),
        )
        conn.commit()
        return cursor.lastrowid


def get_all_tasks() -> list[dict]:
    """Return all tasks as a list of dicts."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_task_by_id(task_id: int) -> dict | None:
    """Return a single task by id, or None if not found."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        return dict(row) if row else None


def update_status(task_id: int, status: str):
    """Update the status of a task (pending / completed / dismissed)."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status = ? WHERE id = ?", (status, task_id)
        )
        conn.commit()


def delete_task(task_id: int):
    """Permanently delete a task by id."""
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
