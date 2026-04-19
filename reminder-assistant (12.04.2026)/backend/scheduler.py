"""
scheduler.py - APScheduler-based reminder scheduler.
Schedules three escalating reminders per task: T+0, T+5min, T+15min.
"""

from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from notifier import send_reminder

_scheduler = BackgroundScheduler(timezone="UTC")
_scheduler.start()


def schedule_task_reminders(task_id: int, task_name: str, due_datetime_iso: str):
    """
    Schedule three reminders for a task at:
      - due_datetime          (primary)
      - due_datetime + 5 min  (secondary)
      - due_datetime + 15 min (tertiary)
    """
    try:
        due_dt = datetime.fromisoformat(due_datetime_iso)
    except ValueError:
        print(f"[scheduler] Invalid datetime '{due_datetime_iso}' for task {task_id}. Skipping.")
        return

    now = datetime.utcnow()

    reminders = [
        (due_dt,                      0),
        (due_dt + timedelta(minutes=5), 1),
        (due_dt + timedelta(minutes=15), 2),
    ]

    for fire_time, level in reminders:
        if fire_time <= now:
            print(f"[scheduler] Skipping past reminder at {fire_time} for task {task_id}.")
            continue

        job_id = f"task_{task_id}_level_{level}"
        _scheduler.add_job(
            func=send_reminder,
            trigger=DateTrigger(run_date=fire_time),
            args=[task_name, level],
            id=job_id,
            replace_existing=True,
            misfire_grace_time=300,   # allow up to 5 min late firing
        )
        print(f"[scheduler] Scheduled reminder '{job_id}' at {fire_time.isoformat()}.")


def cancel_task_reminders(task_id: int):
    """Remove all scheduled reminders for a given task id."""
    for level in range(3):
        job_id = f"task_{task_id}_level_{level}"
        if _scheduler.get_job(job_id):
            _scheduler.remove_job(job_id)
            print(f"[scheduler] Cancelled job '{job_id}'.")


def shutdown():
    """Gracefully shut down the scheduler."""
    _scheduler.shutdown(wait=False)
