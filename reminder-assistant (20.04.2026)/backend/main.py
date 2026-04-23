"""
main.py - FastAPI application entry point.
All processing is local — no cloud APIs used.
"""

import sys
import os

# Ensure backend directory is on the path so relative imports work
sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import atexit
import tempfile

from database import create_table
from task_manager import (
    create_and_schedule_task,
    dismiss_task,
    complete_task,
    remove_task,
    list_tasks,
)
from scheduler import shutdown as shutdown_scheduler

# ─────────────────────────────────────────────────────────────────────────────
# App setup
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Privacy-First Reminder Assistant",
    description="Local, edge-based reminder assistant — no cloud APIs.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure DB table exists on startup
create_table()

# Graceful shutdown of scheduler when the process exits
atexit.register(shutdown_scheduler)

# ─────────────────────────────────────────────────────────────────────────────
# Lazy imports for heavy modules (audio + NLP) so the server starts fast
# ─────────────────────────────────────────────────────────────────────────────

_audio_module = None
_nlp_module = None


def _get_audio():
    global _audio_module
    if _audio_module is None:
        import audio as _a
        _audio_module = _a
    return _audio_module


def _get_nlp():
    global _nlp_module
    if _nlp_module is None:
        import nlp_pipeline as _n
        _nlp_module = _n
    return _nlp_module


# ─────────────────────────────────────────────────────────────────────────────
# Request / Response schemas
# ─────────────────────────────────────────────────────────────────────────────

class ExtractTasksRequest(BaseModel):
    transcript: str


class TaskConfirmation(BaseModel):
    task_name: str
    due_datetime: Optional[str] = None
    confidence: float = 0.0
    recurrence: Optional[str] = None


class ConfirmTasksRequest(BaseModel):
    tasks: list[TaskConfirmation]


class StatusUpdateRequest(BaseModel):
    status: str   # pending | completed | dismissed


class SnoozeRequest(BaseModel):
    minutes: int


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Reminder Assistant backend is running."}


# ── Transcription (browser audio upload → Whisper) ──────────────────────

@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    """
    Accept an audio file (webm / ogg / wav) recorded by the browser,
    save it to a temp file, transcribe locally with Whisper, return text.
    """
    audio = _get_audio()

    # Preserve the original extension so ffmpeg can detect the format
    ext = os.path.splitext(file.filename or "")[1] or ".webm"
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        transcript = audio.transcribe_file(tmp_path)
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass

    return {"status": "done", "transcript": transcript}


# ── Recording (legacy — kept for backward compat) ──────────────────────

@app.post("/start-recording")
def start_recording():
    """Begin capturing audio from the default microphone."""
    audio = _get_audio()
    audio.start_recording()
    return {"status": "recording", "message": "Recording started."}


@app.post("/stop-recording")
def stop_recording():
    """
    Stop the microphone, transcribe with Whisper (local), return transcript.
    This call may take 10–30 seconds depending on audio length.
    """
    audio = _get_audio()
    transcript = audio.stop_recording()
    return {"status": "done", "transcript": transcript}


# ── NLP ──────────────────────────────────────────────────────────────────────

@app.post("/extract-tasks")
def extract_tasks(body: ExtractTasksRequest):
    """
    Run the hybrid NLP pipeline on the provided transcript.
    Returns candidate tasks with confidence scores.
    """
    nlp = _get_nlp()
    tasks = nlp.run_pipeline(body.transcript)
    return {"tasks": tasks}


# ── Task Management ──────────────────────────────────────────────────────────

@app.post("/confirm-tasks")
def confirm_tasks(body: ConfirmTasksRequest):
    """
    Persist confirmed tasks to SQLite and schedule reminders.
    """
    created = []
    for t in body.tasks:
        task = create_and_schedule_task(
            task_name=t.task_name,
            due_datetime=t.due_datetime,
            confidence=t.confidence,
            recurrence=t.recurrence,
        )
        created.append(task)
    return {"created": created}


@app.get("/tasks")
def get_tasks():
    """Return all tasks from the local SQLite database."""
    return {"tasks": list_tasks()}


@app.patch("/tasks/{task_id}/status")
def update_task_status(task_id: int, body: StatusUpdateRequest):
    """Update the status of a task (completed / dismissed)."""
    valid_statuses = {"pending", "completed", "dismissed"}
    if body.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Status must be one of {valid_statuses}")
    if body.status == "dismissed":
        from task_manager import dismiss_task
        dismiss_task(task_id)
    elif body.status == "completed":
        from task_manager import complete_task
        complete_task(task_id)
    return {"message": f"Task {task_id} updated to '{body.status}'."}


@app.post("/tasks/{task_id}/snooze")
def snooze_task_endpoint(task_id: int, body: SnoozeRequest):
    """Snooze a pending task by a given number of minutes."""
    from task_manager import snooze_task
    try:
        updated_task = snooze_task(task_id, body.minutes)
        return {"status": "snoozed", "task": updated_task}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/tasks/{task_id}")
def delete_task_endpoint(task_id: int):
    """Permanently delete a task and cancel its scheduled reminders."""
    from task_manager import remove_task
    remove_task(task_id)
    return {"message": f"Task {task_id} deleted."}
