# 🔒 RemindAI — Privacy-First Local Voice Reminder Assistant

A fully local, edge-based reminder assistant. **Zero cloud APIs. Zero data leaving your device.**

| Layer | Technology |
|---|---|
| Speech-to-Text | OpenAI Whisper `small` (offline) |
| NLP Phase 1 | spaCy `en_core_web_sm` (rule-based) |
| NLP Phase 2 | `facebook/bart-large-mnli` (zero-shot classification) |
| Backend | Python 3.9+ / FastAPI / Uvicorn |
| Scheduler | APScheduler |
| Notifications | pyttsx3 TTS + tkinter popup |
| Database | SQLite (local file `reminders.db`) |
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
│   ├── notifier.py       ← TTS + popup notifications
│   ├── scheduler.py      ← APScheduler escalating reminders
│   ├── database.py       ← SQLite wrapper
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
uvicorn main:app --reload --host 0.0.0.0 --port 8000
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

### More test phrases:
| Phrase | Expected |
|---|---|
| "I will email the client by end of day" | ✅ Task extracted |
| "Remind me to book the hotel on Monday" | ✅ Task extracted |
| "I called the doctor yesterday" | ❌ Not extracted (past tense) |
| "Should I visit the dentist?" | ❌ Not extracted (question) |
| "I need to finish the presentation tonight and pay the rent tomorrow" | ✅ Two tasks |

---

## 🔔 How Reminders Work

When you confirm a task with a due date:
1. **Primary reminder** fires at the exact due time → TTS + popup
2. **Secondary reminder** fires 5 minutes later (if not dismissed)
3. **Tertiary reminder** fires 15 minutes later (final escalation)

Reminders use **pyttsx3** (offline TTS) and **tkinter messagebox** (no internet needed).

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: pyaudio` | Run `pipwin install pyaudio` (see Step 1) |
| `OSError: [Errno -9986] Internal PortAudio error` | Check your microphone is plugged in and set as default input |
| `RuntimeError: spaCy model not found` | Run `python -m spacy download en_core_web_sm` |
| Backend starts but NLP is slow | Normal on first run — models are downloading |
| `CORS error` in browser | Make sure backend is running on port 8000 |
| No tasks extracted from speech | Try speaking more slowly, or use the demo phrases above |
| `torch` install fails | Try `pip install torch --index-url https://download.pytorch.org/whl/cpu` |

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
    │       ├── Phase 1: spaCy dependency parse (commitment verb matching)
    │       └── Phase 2: bart-large-mnli zero-shot (75% threshold)
    ├── /confirm-tasks   → database.py (SQLite) + scheduler.py (APScheduler)
    ├── /tasks           → database.py → list all tasks
    └── /tasks/{id}      → PATCH status / DELETE
            │
            └── scheduler.py → T+0, T+5, T+15 min
                    └── notifier.py → pyttsx3 TTS + tkinter popup
```

---

## 📦 Model Cache Locations

After first download, models are cached here (no re-download needed):

| Model | Cache location |
|---|---|
| Whisper `small` | `~/.cache/whisper/` |
| HuggingFace models | `~/.cache/huggingface/hub/` |
| spaCy `en_core_web_sm` | Inside your Python env's `site-packages` |

---

## 📄 API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/start-recording` | Begin mic capture |
| POST | `/stop-recording` | Stop + Whisper transcribe |
| POST | `/extract-tasks` | Run hybrid NLP pipeline |
| POST | `/confirm-tasks` | Save tasks + schedule reminders |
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
