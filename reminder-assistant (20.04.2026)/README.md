# 🔒 RemindAI — Privacy-First Local Voice Reminder Assistant

A fully local, edge-based reminder assistant. **Zero cloud APIs. Zero data leaving your device.**

| Layer | Technology |
|---|---|
| Speech-to-Text | OpenAI Whisper `small` (offline) |
| NLP Phase 1 | spaCy `en_core_web_sm` (rule-based) |
| NLP Phase 2 | `facebook/bart-large-mnli` (zero-shot classification) |
| Backend | Python 3.9+ / FastAPI / Uvicorn |
| Scheduler | APScheduler w/ SQLAlchemyJobStore |
| Notifications | pyttsx3 (TTS) + plyer (OS) + tkinter (UI) |
| Database | SQLite (`reminders.db` w/ interaction logs) |
| Frontend | React JS / Axios |

---

## 📁 Project Structure

```
reminder-assistant/
├── backend/
│   ├── main.py           ← FastAPI app + all endpoints
│   ├── audio.py          ← PyAudio recording + Whisper STT
│   ├── nlp_pipeline.py   ← Hybrid NLP (spaCy + zero-shot)
│   ├── task_manager.py   ← Task CRUD + scheduler integration
│   ├── notifier.py       ← Multimodal feedback (TTS + Windows + plyer)
│   ├── scheduler.py      ← Persistent SQLite background scheduler
│   ├── database.py       ← SQLite wrapper + Interaction Logging
│   └── requirements.txt
└── frontend/
    ├── public/index.html
    └── src/
        ├── App.js
        ├── App.css
        ├── index.js
        ├── components/
        │   ├── RecordingPanel.jsx
        │   ├── TranscriptDisplay.jsx
        │   ├── TaskVerification.jsx
        │   └── ReminderDashboard.jsx
        └── services/
            └── api.js
```

---

## ⚙️ Setup Instructions

### Prerequisites
- Python 3.9+ (download from https://python.org)
- Node.js 18+ (download from https://nodejs.org)
- At least 4 GB RAM, ~2 GB free disk space (for model downloads)
- A working microphone

---

### Step 1 — Install PyAudio (Windows — do this first!)

PyAudio requires a pre-built wheel on Windows to avoid needing C++ Build Tools:

```powershell
pip install pipwin
pipwin install pyaudio
```

> **Alternative**: If `pipwin` fails, download the `.whl` directly from
> https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
> and install with `pip install PyAudio‑0.2.14‑cpXX‑cpXX‑win_amd64.whl`

---

### Step 2 — Install Python dependencies

```powershell
cd reminder-assistant\backend
pip install -r requirements.txt
```

> ⚠️ This will take a few minutes. PyTorch alone is ~800 MB.

---

### Step 3 — Download the spaCy language model

```powershell
python -m spacy download en_core_web_sm
```

---

### Step 4 — Install React dependencies

```powershell
cd reminder-assistant\frontend
npm install
```

---

## 🚀 Running the Application

### Terminal 1 — Start the Backend

```powershell
cd reminder-assistant\backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**First run note**: The backend will download:
- Whisper `small` model: **~461 MB** (cached after first run)
- `facebook/bart-large-mnli`: **~400 MB** (cached after first run)

Wait for the console to show:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### Terminal 2 — Start the Frontend

```powershell
cd reminder-assistant\frontend
npm start
```

Then open **http://localhost:3000** in your browser.

---

## ✅ Verifying Everything Works

### 1. Backend health check
```powershell
curl http://localhost:8000/health
```
Expected: `{"status":"ok","message":"Reminder Assistant backend is running."}`

### 2. Tasks endpoint
```powershell
curl http://localhost:8000/tasks
```
Expected: `{"tasks":[]}`

### 3. Frontend
Visit http://localhost:3000 — you should see the RemindAI interface with two tabs.

---

## 🎤 Demo Script — What to Say

After clicking Record, say one of these phrases to trigger task extraction:

### Full workflow test phrase:
> *"I need to call the doctor tomorrow at 3 PM and submit the report by Friday."*

Expected result:
- ✅ Card 1: **"Call doctor"** | Tomorrow 3:00 PM | ~88% confidence
- ✅ Card 2: **"Submit report"** | Friday | ~85% confidence

---

## 🔔 Tiered Notification Engine

The background scheduler is **fully persistent**. Tasks remain safely scheduled even after closing your computer.

When a confirmed task becomes due, it executes through escalating multimodal feedback tiers:

1. **Level 1 (Primary)**: Soft OS Desktop Notification (`plyer`) + Local TTS.
2. **Level 2 (+5 Minutes)**: Custom UI Overlay with interactive "Acknowledge" & "Snooze" buttons + Aggressive Beep.
3. **Level 3 (+15 Minutes)**: Red Critical Escalation looping a high-volume alarm.

All pop-ups push physical **Interaction Logs** into your SQLite `interaction_logs` table (e.g. `acknowledged`, `snoozed`, or `ignored`).

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: pyaudio` | Run `pipwin install pyaudio` (see Step 1) |
| `OSError: [Errno -9986] Internal PortAudio error` | Check your microphone is plugged in and set as default input |
| `RuntimeError: spaCy model not found` | Run `python -m spacy download en_core_web_sm` |
| `Tcl_AsyncDelete` crashes | Upgrade backend to utilize the Multi-Processing Tkinter isolated loop |
| Backend starts but NLP is slow | Normal on first run — models are downloading |
| `CORS error` in browser | Make sure backend is running on port 8000 |

---

## 🏗️ Architecture Overview

```
Browser (localhost:3000)
    │
    ▼ REST API (axios)
FastAPI (localhost:8000)
    ├── /start-recording → audio.py → PyAudio stream opens
    ├── /stop-recording  → audio.py → Whisper STT → transcript
    ├── /extract-tasks   → nlp_pipeline.py
    ├── /confirm-tasks   → database.py (SQLite) + scheduler.py (SQLAlchemyJobStore)
    ├── /tasks/{id}/snooze → Defers task and edits interaction_logs
    ├── /tasks           → database.py → list all tasks
    └── /tasks/{id}      → PATCH status / DELETE
            │
            └── scheduler.py → Local Isolated Multi-Processing
                    └── notifier.py → Multimodal Escalation (plyer / tkinter / TTS)
```

---

## 📄 API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/transcribe` | Upload web audio buffer & process via Whisper |
| POST | `/extract-tasks` | Run hybrid NLP pipeline |
| POST | `/confirm-tasks` | Save tasks + schedule persistent reminders |
| POST | `/tasks/{id}/snooze`| Snooze a task by X minutes |
| GET | `/tasks` | List all tasks |
| PATCH | `/tasks/{id}/status` | Update task status |
| DELETE | `/tasks/{id}` | Delete task permanently |

Interactive API docs available at: **http://localhost:8000/docs**

---

## ⚖️ Privacy Guarantee

- ✅ Whisper runs 100% locally — no audio sent anywhere
- ✅ NLP models run on CPU, no GPU or cloud required
- ✅ All task data stored in local `reminders.db` SQLite file
- ✅ Notifications use offline TTS (pyttsx3) and tkinter
- ✅ No telemetry, no analytics, no external API calls
