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
        # Safely add new columns to existing schema
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN recurrence TEXT")
        except sqlite3.OperationalError:
            pass
        
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN snooze_count INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
            
        # Create interaction logs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS interaction_logs (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id          INTEGER NOT NULL,
                escalation_level INTEGER NOT NULL,
                action_taken     TEXT    NOT NULL,
                timestamp        TEXT    NOT NULL,
                FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
            )
        """)
        
        conn.commit()


def log_interaction(task_id: int, escalation_level: int, action_taken: str):
    """Log an interaction from a notification popup (e.g. acknowledged, snoozed, ignored)."""
    timestamp = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO interaction_logs (task_id, escalation_level, action_taken, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (task_id, escalation_level, action_taken, timestamp)
        )
        conn.commit()


def insert_task(task_name: str, due_datetime: str, confidence: float, recurrence: str | None = None) -> int:
    """Insert a new task and return its row id."""
    created_at = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (task_name, due_datetime, confidence, status, created_at, recurrence, snooze_count)
            VALUES (?, ?, ?, 'pending', ?, ?, 0)
            """,
            (task_name, due_datetime, confidence, created_at, recurrence),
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


def update_task_time_and_snooze(task_id: int, new_due_datetime: str):
    """Update a task's due datetime and increment its snooze count."""
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE tasks 
            SET due_datetime = ?, snooze_count = snooze_count + 1 
            WHERE id = ?
            """, 
            (new_due_datetime, task_id)
        )
        conn.commit()


def delete_task(task_id: int):
    """Permanently delete a task by id."""
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
