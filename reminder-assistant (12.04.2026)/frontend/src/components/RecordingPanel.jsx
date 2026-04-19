import React, { useState, useEffect, useRef } from 'react';
import { transcribeAudio } from '../services/api';

const formatDuration = (seconds) => {
  const m = String(Math.floor(seconds / 60)).padStart(2, '0');
  const s = String(seconds % 60).padStart(2, '0');
  return `${m}:${s}`;
};

export default function RecordingPanel({ onTranscript, onProcessing }) {
  const [state, setState] = useState('idle'); // idle | recording | processing | error
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState('');
  const timerRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);

  useEffect(() => {
    return () => {
      clearInterval(timerRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  const handleStartRecording = async () => {
    setError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];

      // Pick a supported MIME type
      const mimeType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg']
        .find((t) => MediaRecorder.isTypeSupported(t)) || '';

      const mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : {});
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };

      mediaRecorder.start(100); // collect in 100 ms chunks
      setState('recording');
      setDuration(0);
      timerRef.current = setInterval(() => setDuration((d) => d + 1), 1000);
    } catch (err) {
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setError('Microphone access denied. Please allow microphone access in your browser.');
      } else if (err.name === 'NotFoundError') {
        setError('No microphone found. Please connect a microphone and try again.');
      } else {
        setError(`Could not access microphone: ${err.message}`);
      }
      setState('error');
    }
  };

  const handleStopRecording = () => {
    clearInterval(timerRef.current);
    setState('processing');
    onProcessing(true);

    const mediaRecorder = mediaRecorderRef.current;

    mediaRecorder.onstop = async () => {
      try {
        const mimeType = mediaRecorder.mimeType || 'audio/webm';
        const blob = new Blob(chunksRef.current, { type: mimeType });
        const ext = mimeType.includes('ogg') ? 'ogg' : 'webm';

        const formData = new FormData();
        formData.append('file', blob, `recording.${ext}`);

        const res = await transcribeAudio(formData);
        onTranscript(res.data.transcript);
        setState('idle');
      } catch (err) {
        const msg = err.response?.data?.detail || err.message || '';
        if (err.code === 'ERR_NETWORK' || err.code === 'ECONNREFUSED') {
          setError('Could not connect to backend. Is the server running on port 8000?');
        } else {
          setError(`Transcription failed: ${msg || 'Check backend logs.'}`);
        }
        setState('error');
      } finally {
        onProcessing(false);
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
        }
      }
    };

    mediaRecorder.stop();
  };

  const isRecording = state === 'recording';
  const isProcessing = state === 'processing';

  return (
    <div className="recording-panel">
      <div className="recording-panel__header">
        <h2>Voice Recording</h2>
        <p className="subtitle">
          Speak naturally — describe your tasks and commitments
        </p>
      </div>

      <div className="recording-panel__center">
        <button
          className={`mic-button ${isRecording ? 'mic-button--active' : ''} ${isProcessing ? 'mic-button--processing' : ''}`}
          onClick={isRecording ? handleStopRecording : handleStartRecording}
          disabled={isProcessing}
          aria-label={isRecording ? 'Stop recording' : 'Start recording'}
          id="mic-button"
        >
          {isProcessing ? (
            <span className="spinner" aria-hidden="true" />
          ) : (
            <svg viewBox="0 0 24 24" fill="currentColor" width="48" height="48" aria-hidden="true">
              <path d="M12 1a4 4 0 0 1 4 4v7a4 4 0 1 1-8 0V5a4 4 0 0 1 4-4zm0 2a2 2 0 0 0-2 2v7a2 2 0 1 0 4 0V5a2 2 0 0 0-2-2zm-7 9h2a5 5 0 0 0 10 0h2a7 7 0 0 1-6 6.92V21h3v2H8v-2h3v-2.08A7 7 0 0 1 5 12z"/>
            </svg>
          )}
        </button>

        <div className="recording-status">
          {isRecording && (
            <div className="recording-indicator">
              <span className="pulse-dot" aria-hidden="true" />
              <span className="recording-label">Recording · {formatDuration(duration)}</span>
            </div>
          )}
          {isProcessing && (
            <p className="processing-label">Transcribing with Whisper…</p>
          )}
          {state === 'idle' && (
            <p className="idle-label">Click the mic to start recording</p>
          )}
        </div>
      </div>

      {error && <p className="error-message" role="alert">{error}</p>}

      <div className="recording-panel__tip">
        <span className="tip-icon">💡</span>
        <span>Try: <em>"I need to call the doctor tomorrow at 3 PM and submit the report by Friday"</em></span>
      </div>
    </div>
  );
}
