import React, { useState, useEffect } from 'react';
import { extractTasks } from '../services/api';

export default function TranscriptDisplay({ transcript, onTasksExtracted }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (!transcript) return null;

  const handleExtract = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await extractTasks(transcript);
      onTasksExtracted(res.data.tasks, transcript);
    } catch (err) {
      setError('Task extraction failed. Check backend logs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let mounted = true;
    if (transcript) {
      handleExtract().then(() => {
        if (!mounted) return;
      });
    }
    return () => { mounted = false; };
  }, [transcript]);

  // Split transcript into sentences for highlighting
  const sentences = transcript
    .split(/(?<=[.!?])\s+/)
    .filter((s) => s.trim().length > 0);

  return (
    <div className="transcript-display">
      <div className="transcript-display__header">
        <h3>Transcript</h3>
        <span className="badge badge--blue">{sentences.length} sentence{sentences.length !== 1 ? 's' : ''}</span>
      </div>

      <div className="transcript-body" role="region" aria-label="Transcript">
        {sentences.map((sentence, i) => (
          <span
            key={i}
            className="transcript-sentence"
            title={sentence}
          >
            {sentence}{' '}
          </span>
        ))}
      </div>

      {error && <p className="error-message" role="alert">{error}</p>}

      <button
        id="extract-tasks-btn"
        className="btn btn--primary btn--large"
        onClick={handleExtract}
        disabled={loading}
        aria-busy={loading}
      >
        {loading ? (
          <>
            <span className="spinner spinner--small" aria-hidden="true" />
            Analysing…
          </>
        ) : (
          <>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20" aria-hidden="true">
              <path d="M9 11l3 3L22 4"/>
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
            </svg>
            Extract Tasks
          </>
        )}
      </button>
    </div>
  );
}
