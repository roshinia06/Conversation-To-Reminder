"""
task_manager.py - Business logic layer for task CRUD.
Bridges the database layer and the scheduler.
"""

from database import insert_task, get_all_tasks, update_status, delete_task, get_task_by_id, update_task_time_and_snooze
from scheduler import schedule_task_reminders, cancel_task_reminders
from datetime import datetime, timedelta

def create_and_schedule_task(
    task_name: str,
    due_datetime: str | None,
    confidence: float,
    recurrence: str | None = None,
) -> dict:
    """
    Persist a confirmed task to the database and schedule its reminders.
    Returns the full task record.
    """
    task_id = insert_task(task_name, due_datetime or "", confidence, recurrence)
    task = get_task_by_id(task_id)

    # Only schedule if we have a valid due datetime
    if due_datetime:
        schedule_task_reminders(task_id, task_name, due_datetime, recurrence)

    return task


def snooze_task(task_id: int, minutes: int):
    """Snooze a task by X minutes."""
    task = get_task_by_id(task_id)
    if not task:
        raise ValueError(f"Task {task_id} not found.")
    
    if not task["due_datetime"]:
        raise ValueError(f"Task {task_id} has no due_datetime, cannot snooze.")
        
    # Cancel existing jobs
    cancel_task_reminders(task_id)
    
    # Calculate new time
    due_dt = datetime.fromisoformat(task["due_datetime"])
    new_due_dt = due_dt + timedelta(minutes=minutes)
    new_due_iso = new_due_dt.isoformat()
    
    # Update DB
    update_task_time_and_snooze(task_id, new_due_iso)
    
    # Reschedule
    schedule_task_reminders(task_id, task["task_name"], new_due_iso, task["recurrence"])
    
    return get_task_by_id(task_id)


def dismiss_task(task_id: int):
    """Mark a task as dismissed and cancel its scheduled reminders."""
    cancel_task_reminders(task_id)
    update_status(task_id, "dismissed")


def complete_task(task_id: int):
    """Mark a task as completed and cancel its scheduled reminders."""
    cancel_task_reminders(task_id)
    update_status(task_id, "completed")


def remove_task(task_id: int):
    """Permanently delete a task and cancel its reminders."""
    cancel_task_reminders(task_id)
    delete_task(task_id)


def list_tasks() -> list[dict]:
    return get_all_tasks()
