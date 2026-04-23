"""
audio.py - Microphone recording + local Whisper transcription.
No cloud APIs — everything runs on-device.
"""

import os
import shutil
import glob
import wave
import tempfile
import threading
import numpy as np

# ── ffmpeg PATH auto-discovery ────────────────────────────────────────────────
# Whisper needs ffmpeg to decode webm/ogg/mp4 audio.
# This runs before `import whisper` so the subprocess call finds ffmpeg even if
# the terminal was opened before ffmpeg was installed.

def _ensure_ffmpeg_on_path():
    if shutil.which("ffmpeg"):
        return  # already on PATH

    # Common install locations (winget Gyan.FFmpeg, choco, manual)
    candidates = [
        r"C:\Program Files\ffmpeg\bin",
        r"C:\Program Files (x86)\ffmpeg\bin",
        r"C:\ffmpeg\bin",
        r"C:\tools\ffmpeg\bin",
    ]

    # Also search winget packages directory dynamically
    winget_base = os.path.expandvars(
        r"%LOCALAPPDATA%\Microsoft\WinGet\Packages"
    )
    if os.path.isdir(winget_base):
        for match in glob.glob(os.path.join(winget_base, "Gyan.FFmpeg*", "**", "bin"), recursive=True):
            candidates.insert(0, match)

    for path in candidates:
        if os.path.isfile(os.path.join(path, "ffmpeg.exe")):
            os.environ["PATH"] = path + os.pathsep + os.environ.get("PATH", "")
            print(f"[audio] Found ffmpeg at: {path}")
            return

    print(
        "[audio] WARNING: ffmpeg not found. Install it with:\n"
        "  winget install --id Gyan.FFmpeg\n"
        "Then open a fresh terminal and restart the backend."
    )

_ensure_ffmpeg_on_path()

import pyaudio
import whisper

# Audio configuration
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK = 1024
FORMAT = pyaudio.paInt16

# Global state for recording session
_recording = False
_frames: list[bytes] = []
_audio_thread: threading.Thread | None = None
_pa_instance: pyaudio.PyAudio | None = None
_stream = None

# Load Whisper model once at import time (downloads ~461 MB on first run)
print("[audio] Loading Whisper 'small' model (first run downloads ~461 MB)...")
_whisper_model = whisper.load_model("small")
print("[audio] Whisper model ready.")


def start_recording():
    """
    Open a PyAudio stream and begin capturing audio from the default mic.
    Non-blocking — audio is captured on a background thread.
    """
    global _recording, _frames, _pa_instance, _stream, _audio_thread

    _frames = []
    _recording = True
    _pa_instance = pyaudio.PyAudio()
    _stream = _pa_instance.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK,
    )

    def _capture():
        while _recording:
            data = _stream.read(CHUNK, exception_on_overflow=False)
            _frames.append(data)

    _audio_thread = threading.Thread(target=_capture, daemon=True)
    _audio_thread.start()
    print("[audio] Recording started.")


def stop_recording() -> str:
    """
    Stop the mic stream, save to a temp WAV, apply normalisation,
    then transcribe with Whisper. Returns the transcript string.
    """
    global _recording, _stream, _pa_instance

    _recording = False
    if _audio_thread:
        _audio_thread.join(timeout=2)

    if _stream:
        _stream.stop_stream()
        _stream.close()
    if _pa_instance:
        _pa_instance.terminate()

    # Write raw frames to a temp WAV file
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    with wave.open(tmp_path, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(pyaudio.get_sample_size(FORMAT))
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(_frames))

    # Normalize audio amplitude
    tmp_path = _normalize_wav(tmp_path)

    print(f"[audio] Saved recording to {tmp_path}. Transcribing...")

    # Transcribe locally with Whisper
    result = _whisper_model.transcribe(tmp_path, language="en", fp16=False)
    transcript = result["text"].strip()

    # Cleanup temp file
    try:
        os.remove(tmp_path)
    except OSError:
        pass

    print(f"[audio] Transcript: {transcript}")
    return transcript


def transcribe_file(path: str) -> str:
    """
    Transcribe an audio file at the given path with Whisper.
    Accepts any format supported by ffmpeg (webm, ogg, wav, mp4, …).
    This is the primary code path when the browser uploads audio.
    """
    print(f"[audio] Transcribing uploaded file: {path}")
    result = _whisper_model.transcribe(path, language="en", fp16=False)
    transcript = result["text"].strip()
    print(f"[audio] Transcript: {transcript}")
    return transcript


def _normalize_wav(path: str) -> str:
    """
    Normalize WAV amplitude to avoid Whisper struggling with quiet/loud audio.
    Overwrites the file in-place and returns the same path.
    """
    with wave.open(path, "rb") as wf:
        params = wf.getparams()
        raw = wf.readframes(params.nframes)

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    peak = np.abs(samples).max()
    if peak > 0:
        samples = samples / peak * 32000  # target peak ~32000
    normalized = samples.astype(np.int16).tobytes()

    with wave.open(path, "wb") as wf:
        wf.setparams(params)
        wf.writeframes(normalized)

    return path
