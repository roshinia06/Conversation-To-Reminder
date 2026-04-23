"""
notifier.py - Offline notifications: Tkinter popup for all escalation levels.
Supports tiered escalation, interaction logging, and reactive re-escalation.
"""

import sys
import os
# Ensure backend dir is importable in subprocess context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import threading
import multiprocessing
import pyttsx3
import winsound
from datetime import datetime, timedelta


def _speak(message: str, loops: int = 1):
    """Run pyttsx3 TTS in its own thread."""
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 175)   # words per minute
        engine.setProperty("volume", 1.0)
        for _ in range(loops):
            engine.say(message)
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        print(f"[notifier] TTS Error: {e}")


def _show_tkinter_popup(task_id: int, task_name: str, level: int):
    """
    Show a custom Tkinter reminder popup with three actions:
      ✓ Done        → marks task completed, cancels all future reminders
      ⏰ Remind in 5 → re-fires this exact reminder after 5 minutes
      ✕ Dismiss     → logs ignore; if task still pending, re-fires after 5 min
    Closing window 'X' is treated as Dismiss.
    """
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tkinter as tk
    from database import log_interaction, update_status
    from scheduler import cancel_task_reminders, schedule_single_reminder

    LEVEL_COLORS = {
        0: {"bg": "#1e1e2e", "accent": "#7c3aed", "label": "🔔 Reminder"},
        1: {"bg": "#1e1a2e", "accent": "#f59e0b", "label": "⏰ Follow-up Reminder"},
        2: {"bg": "#2e1a1a", "accent": "#ef4444", "label": "🚨 Final Reminder"},
    }
    cfg = LEVEL_COLORS.get(level, LEVEL_COLORS[0])

    root = tk.Tk()
    root.title("RemindAI")
    root.attributes("-topmost", True)
    root.geometry("440x240")
    root.resizable(False, False)
    root.configure(bg=cfg["bg"])

    # ── Header bar ──────────────────────────────────────────────────
    header = tk.Frame(root, bg=cfg["accent"], height=6)
    header.pack(fill="x")

    tk.Label(
        root, text=cfg["label"],
        bg=cfg["bg"], fg=cfg["accent"],
        font=("Segoe UI", 11, "bold")
    ).pack(pady=(14, 4))

    tk.Label(
        root, text=task_name,
        bg=cfg["bg"], fg="#e2e8f0",
        font=("Segoe UI", 13),
        wraplength=400, justify="center"
    ).pack(pady=8, padx=20)

    # ── Due time label ───────────────────────────────────────────────
    tk.Label(
        root, text=f"Due: {datetime.now().strftime('%I:%M %p')}",
        bg=cfg["bg"], fg="#94a3b8",
        font=("Segoe UI", 9)
    ).pack()

    # ── Action state ─────────────────────────────────────────────────
    action_taken = [None]   # mutable cell so closures can write to it

    def _complete():
        action_taken[0] = "completed"
        log_interaction(task_id, level, "completed")
        cancel_task_reminders(task_id)
        update_status(task_id, "completed")
        root.destroy()

    def _remind_later():
        action_taken[0] = "snoozed"
        log_interaction(task_id, level, "snoozed_5min")
        cancel_task_reminders(task_id)
        fire_at = datetime.now() + timedelta(minutes=5)
        schedule_single_reminder(task_id, task_name, fire_at, level)
        root.destroy()

    def _dismiss():
        action_taken[0] = "dismissed"
        log_interaction(task_id, level, "dismissed")
        # Re-fire in 5 minutes if not completed
        cancel_task_reminders(task_id)
        fire_at = datetime.now() + timedelta(minutes=5)
        schedule_single_reminder(task_id, task_name, fire_at, min(level + 1, 2))
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _dismiss)

    # ── Buttons ───────────────────────────────────────────────────────
    btn_frame = tk.Frame(root, bg=cfg["bg"])
    btn_frame.pack(pady=18)

    tk.Button(
        btn_frame,
        text="  ✓  Done  ",
        command=_complete,
        bg="#22c55e", fg="white",
        font=("Segoe UI", 10, "bold"),
        relief="flat", cursor="hand2",
        padx=12, pady=6
    ).pack(side=tk.LEFT, padx=8)

    tk.Button(
        btn_frame,
        text="  ⏰  +5 min  ",
        command=_remind_later,
        bg="#f59e0b", fg="white",
        font=("Segoe UI", 10, "bold"),
        relief="flat", cursor="hand2",
        padx=12, pady=6
    ).pack(side=tk.LEFT, padx=8)

    tk.Button(
        btn_frame,
        text="  ✕  Dismiss  ",
        command=_dismiss,
        bg="#64748b", fg="white",
        font=("Segoe UI", 10),
        relief="flat", cursor="hand2",
        padx=12, pady=6
    ).pack(side=tk.LEFT, padx=8)

    # ── Sound ─────────────────────────────────────────────────────────
    if level == 0:
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    elif level == 1:
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    else:
        # Critical: repeating beep every 2 seconds
        def beep_loop():
            try:
                winsound.MessageBeep(winsound.MB_ICONHAND)
                root.after(2000, beep_loop)
            except Exception:
                pass
        beep_loop()

    root.focus_force()
    root.mainloop()


def send_reminder(task_id: int, task_name: str, escalation_level: int = 0):
    """
    Fire a multimodal reminder popup for `task_name`.
    escalation_level: 0 = primary, 1 = follow-up (+5 min after close), 2 = final
    """
    prefix = {
        0: "Reminder",
        1: "Follow-up reminder",
        2: "Final reminder",
    }.get(escalation_level, "Reminder")

    message = f"{prefix}: {task_name} is due."
    print(f"[notifier] 🔔 L{escalation_level} for Task {task_id}: {message}")

    # TTS runs in background thread
    tts_loops = max(1, escalation_level + 1)
    threading.Thread(target=_speak, args=(message, tts_loops), daemon=True).start()

    # Popup runs in a separate process to avoid Tkinter threading issues
    p = multiprocessing.Process(
        target=_show_tkinter_popup,
        args=(task_id, task_name, escalation_level),
        daemon=True
    )
    p.start()
