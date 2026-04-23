"""
scheduler.py - APScheduler-based reminder scheduler.
Schedules reminder jobs per task and supports reactive re-escalation.
Persistent using SQLite.
"""

from datetime import datetime, timedelta
import os
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from notifier import send_reminder

DB_PATH = os.path.join(os.path.dirname(__file__), "reminders.db")

jobstores = {
    'default': SQLAlchemyJobStore(url=f'sqlite:///{DB_PATH}', tablename='apscheduler_jobs')
}

_scheduler = BackgroundScheduler(jobstores=jobstores)
_scheduler.start()


def schedule_task_reminders(task_id: int, task_name: str, due_datetime_iso: str, recurrence: str | None = None):
    """
    Schedule the initial reminder for a task at its due time.
    For recurring tasks, set up an interval trigger.
    Escalation beyond L0 is handled reactively by the popup (via schedule_single_reminder).
    """
    try:
        due_dt = datetime.fromisoformat(due_datetime_iso)
    except ValueError:
        print(f"[scheduler] Invalid datetime '{due_datetime_iso}' for task {task_id}. Skipping.")
        return

    now = datetime.now()

    if recurrence:
        recurrence = recurrence.lower()
        if recurrence == "daily":
            trigger = IntervalTrigger(days=1, start_date=due_dt)
        elif recurrence == "weekly":
            trigger = IntervalTrigger(weeks=1, start_date=due_dt)
        else:
            print(f"[scheduler] Unsupported recurrence pattern: {recurrence}")
            return

        job_id = f"task_{task_id}_recurring"
        _scheduler.add_job(
            func=send_reminder,
            trigger=trigger,
            args=[task_id, task_name, 0],
            id=job_id,
            replace_existing=True,
            misfire_grace_time=300,
        )
        print(f"[scheduler] Scheduled recurring '{recurrence}' job '{job_id}' starting at {due_dt.isoformat()}.")
        return

    # Schedule the initial L0 reminder
    if due_dt <= now:
        print(f"[scheduler] Due time {due_dt} is in the past for task {task_id}. Firing immediately.")
        due_dt = now + timedelta(seconds=5)

    job_id = f"task_{task_id}_level_0"
    _scheduler.add_job(
        func=send_reminder,
        trigger=DateTrigger(run_date=due_dt),
        args=[task_id, task_name, 0],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )
    print(f"[scheduler] Scheduled initial reminder '{job_id}' at {due_dt.isoformat()}.")


def schedule_single_reminder(task_id: int, task_name: str, fire_at: datetime, level: int):
    """
    Schedule a single one-shot reminder at `fire_at` for the given escalation `level`.
    Called by the notifier popup when the user dismisses or closes the window.
    """
    job_id = f"task_{task_id}_level_{level}_refire"
    # Remove any existing re-fire job for this task+level
    if _scheduler.get_job(job_id):
        _scheduler.remove_job(job_id)

    _scheduler.add_job(
        func=send_reminder,
        trigger=DateTrigger(run_date=fire_at),
        args=[task_id, task_name, level],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )
    print(f"[scheduler] Re-fire reminder '{job_id}' at {fire_at.isoformat()} (L{level}).")


def cancel_task_reminders(task_id: int):
    """Remove all scheduled reminders for a given task id."""
    removed = []

    # Cancel initial L0 job
    for level in range(3):
        for suffix in [f"level_{level}", f"level_{level}_refire"]:
            job_id = f"task_{task_id}_{suffix}"
            if _scheduler.get_job(job_id):
                _scheduler.remove_job(job_id)
                removed.append(job_id)

    # Cancel recurring job
    recurring_job_id = f"task_{task_id}_recurring"
    if _scheduler.get_job(recurring_job_id):
        _scheduler.remove_job(recurring_job_id)
        removed.append(recurring_job_id)

    if removed:
        print(f"[scheduler] Cancelled jobs for task {task_id}: {removed}")


def shutdown():
    """Gracefully shut down the scheduler."""
    _scheduler.shutdown(wait=False)
