import React, { useState } from 'react';
import RecordingPanel from './components/RecordingPanel';
import TranscriptDisplay from './components/TranscriptDisplay';
import TaskVerification from './components/TaskVerification';
import ReminderDashboard from './components/ReminderDashboard';
import './App.css';

const TABS = [
  { id: 'record',    label: '🎙️ Record',    icon: '🎙️' },
  { id: 'dashboard', label: '📋 Dashboard', icon: '📋' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('record');
  const [transcript, setTranscript] = useState('');
  const [extractedTasks, setExtractedTasks] = useState([]);
  const [confirmedTasks, setConfirmedTasks] = useState([]);
  const [isProcessing, setIsProcessing] = useState(false);

  const handleTranscript = (text) => {
    setTranscript(text);
    setExtractedTasks([]);
    setConfirmedTasks([]);
  };

  const handleTasksExtracted = (tasks) => {
    setExtractedTasks(tasks);
    setConfirmedTasks([]);
  };

  const handleTasksConfirmed = (confirmed) => {
    setConfirmedTasks(confirmed);
    // Give user a moment then switch to dashboard
    setTimeout(() => setActiveTab('dashboard'), 1500);
  };

  return (
    <div className="app">
      {/* ── Header ── */}
      <header className="app-header">
        <div className="header-inner">
          <div className="header-brand">
            <span className="header-logo" aria-hidden="true">🔒</span>
            <div>
              <h1 className="header-title">Remind<span className="accent">AI</span></h1>
              <p className="header-sub">Privacy-first · Local · Offline</p>
            </div>
          </div>
          <div className="header-badges">
            <span className="tech-badge">Whisper</span>
            <span className="tech-badge">spaCy</span>
            <span className="tech-badge">DistilBERT</span>
          </div>
        </div>
      </header>

      {/* ── Tab Navigation ── */}
      <nav className="tab-nav" role="tablist" aria-label="Main navigation">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            role="tab"
            className={`tab-btn ${activeTab === tab.id ? 'tab-btn--active' : ''}`}
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {/* ── Main Content ── */}
      <main className="app-main" role="tabpanel" aria-labelledby={`tab-${activeTab}`}>
        {activeTab === 'record' && (
          <div className="record-flow">
            <RecordingPanel
              onTranscript={handleTranscript}
              onProcessing={setIsProcessing}
            />

            {!isProcessing && transcript && (
              <TranscriptDisplay
                transcript={transcript}
                onTasksExtracted={handleTasksExtracted}
              />
            )}

            {extractedTasks.length > 0 && confirmedTasks.length === 0 && (
              <TaskVerification
                tasks={extractedTasks}
                onConfirmed={handleTasksConfirmed}
              />
            )}

            {confirmedTasks.length > 0 && (
              <div className="success-banner" role="status" aria-live="polite">
                <span className="success-icon">✅</span>
                <p>
                  <strong>{confirmedTasks.length} reminder{confirmedTasks.length !== 1 ? 's' : ''} scheduled!</strong>
                  {' '}Switching to Dashboard…
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'dashboard' && <ReminderDashboard />}
      </main>

      {/* ── Footer ── */}
      <footer className="app-footer">
        <p>All processing is local · No data leaves your device</p>
      </footer>
    </div>
  );
}
