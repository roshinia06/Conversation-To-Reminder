"""
task_manager.py - Business logic layer for task CRUD.
Bridges the database layer and the scheduler.
"""

from database import insert_task, get_all_tasks, update_status, delete_task, get_task_by_id
from scheduler import schedule_task_reminders, cancel_task_reminders


def create_and_schedule_task(
    task_name: str,
    due_datetime: str | None,
    confidence: float,
) -> dict:
    """
    Persist a confirmed task to the database and schedule its reminders.
    Returns the full task record.
    """
    task_id = insert_task(task_name, due_datetime or "", confidence)
    task = get_task_by_id(task_id)

    # Only schedule if we have a valid due datetime
    if due_datetime:
        schedule_task_reminders(task_id, task_name, due_datetime)

    return task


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
