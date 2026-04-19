import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000, // 2 min — Whisper transcription can take a while
  headers: { 'Content-Type': 'application/json' },
});

// ── Transcription (browser MediaRecorder → Whisper) ──────────────────────────
export const transcribeAudio = (formData) =>
  api.post('/transcribe', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  });

// ── NLP ──────────────────────────────────────────────────────────────────────
export const extractTasks = (transcript) =>
  api.post('/extract-tasks', { transcript });

// ── Tasks ─────────────────────────────────────────────────────────────────────
export const confirmTasks = (tasks) =>
  api.post('/confirm-tasks', { tasks });

export const getTasks = () => api.get('/tasks');

export const updateTaskStatus = (id, status) =>
  api.patch(`/tasks/${id}/status`, { status });

export const deleteTask = (id) => api.delete(`/tasks/${id}`);

// ── Health ────────────────────────────────────────────────────────────────────
export const healthCheck = () => api.get('/health');

export default api;
