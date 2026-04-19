"""
notifier.py - Offline notifications: text-to-speech + visual popup.
Uses pyttsx3 (TTS) and tkinter messagebox (popup). No internet required.
"""

import threading
import pyttsx3


def _speak(message: str):
    """Run pyttsx3 TTS in its own thread (pyttsx3 is not thread-safe globally)."""
    engine = pyttsx3.init()
    engine.setProperty("rate", 175)   # words per minute
    engine.setProperty("volume", 1.0)
    engine.say(message)
    engine.runAndWait()
    engine.stop()


def _show_popup(title: str, message: str):
    """Show a tkinter messagebox popup in its own thread."""
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()          # hide the main window
    root.attributes("-topmost", True)
    messagebox.showinfo(title, message, parent=root)
    root.destroy()


def send_reminder(task_name: str, escalation_level: int = 0):
    """
    Fire an audio + visual reminder for `task_name`.
    escalation_level: 0 = primary, 1 = secondary (+5 min), 2 = tertiary (+15 min)
    """
    prefix = {
        0: "Reminder",
        1: "Follow-up reminder",
        2: "Final reminder",
    }.get(escalation_level, "Reminder")

    message = f"{prefix}: {task_name} is due now."
    print(f"[notifier] 🔔 {message}")

    # Run TTS and popup in separate threads so they don't block the scheduler
    tts_thread = threading.Thread(target=_speak, args=(message,), daemon=True)
    popup_thread = threading.Thread(
        target=_show_popup, args=("⏰ Reminder", message), daemon=True
    )
    tts_thread.start()
    popup_thread.start()
