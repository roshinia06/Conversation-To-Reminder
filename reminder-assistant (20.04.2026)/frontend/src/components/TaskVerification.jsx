import React, { useState } from 'react';
import { confirmTasks } from '../services/api';

const ConfidenceBadge = ({ score }) => {
  const pct = Math.round(score * 100);
  const cls =
    pct >= 85 ? 'badge--green' : pct >= 75 ? 'badge--yellow' : 'badge--red';
  return <span className={`badge ${cls}`}>{pct}% confidence</span>;
};

export default function TaskVerification({ tasks, onConfirmed }) {
  const [taskList, setTaskList] = useState(
    tasks.map((t) => ({
      ...t,
      approved: false,
      dismissed: false,
      editedName: t.task_name,
      editedDatetime: t.due_datetime || '',
    }))
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  if (!tasks || tasks.length === 0) return null;

  const update = (index, patch) => {
    setTaskList((prev) =>
      prev.map((t, i) => (i === index ? { ...t, ...patch } : t))
    );
  };

  const approvedTasks = taskList.filter((t) => t.approved && !t.dismissed);

  const handleConfirm = async () => {
    if (approvedTasks.length === 0) {
      setError('Please approve at least one task.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const payload = approvedTasks.map((t) => ({
        task_name: t.editedName,
        due_datetime: t.editedDatetime || null,
        confidence: t.confidence,
      }));
      const res = await confirmTasks(payload);
      onConfirmed(res.data.created);
    } catch (err) {
      setError('Failed to save tasks. Check backend logs.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="task-verification">
      <div className="task-verification__header">
        <h3>Extracted Tasks</h3>
        <span className="subtitle">Review and edit before confirming</span>
      </div>

      <div className="task-cards">
        {taskList.map((task, i) => (
          <div
            key={i}
            className={`task-card ${task.approved ? 'task-card--approved' : ''} ${task.dismissed ? 'task-card--dismissed' : ''}`}
            id={`task-card-${i}`}
          >
            <div className="task-card__top">
              <ConfidenceBadge score={task.confidence} />
              <div className="task-card__actions">
                <button
                  id={`approve-task-${i}`}
                  className={`icon-btn icon-btn--approve ${task.approved ? 'icon-btn--active' : ''}`}
                  onClick={() => update(i, { approved: !task.approved, dismissed: false })}
                  aria-label="Approve task"
                  title="Approve"
                  disabled={task.dismissed}
                >
                  ✓
                </button>
                <button
                  id={`dismiss-task-${i}`}
                  className={`icon-btn icon-btn--dismiss ${task.dismissed ? 'icon-btn--active' : ''}`}
                  onClick={() => update(i, { dismissed: !task.dismissed, approved: false })}
                  aria-label="Dismiss task"
                  title="Dismiss"
                >
                  ✕
                </button>
              </div>
            </div>

            <div className="task-card__body">
              <label className="task-label" htmlFor={`task-name-${i}`}>
                Task
              </label>
              <input
                id={`task-name-${i}`}
                className="task-input"
                type="text"
                value={task.editedName}
                onChange={(e) => update(i, { editedName: e.target.value })}
                disabled={task.dismissed}
              />

              <label className="task-label" htmlFor={`task-dt-${i}`}>
                Due Date &amp; Time
              </label>
              <input
                id={`task-dt-${i}`}
                className="task-input"
                type="datetime-local"
                value={
                  task.editedDatetime
                    ? task.editedDatetime.slice(0, 16)
                    : ''
                }
                onChange={(e) =>
                  update(i, { editedDatetime: e.target.value })
                }
                disabled={task.dismissed}
              />
            </div>

            {task.sentence && (
              <p className="task-card__source">
                <span className="source-label">Source:</span>{' '}
                <em>"{task.sentence}"</em>
              </p>
            )}
          </div>
        ))}
      </div>

      {error && <p className="error-message" role="alert">{error}</p>}

      <div className="task-verification__footer">
        <span className="approved-count">
          {approvedTasks.length} of {taskList.length} approved
        </span>
        <button
          id="confirm-tasks-btn"
          className="btn btn--primary btn--large"
          onClick={handleConfirm}
          disabled={saving || approvedTasks.length === 0}
          aria-busy={saving}
        >
          {saving ? (
            <>
              <span className="spinner spinner--small" aria-hidden="true" />
              Saving…
            </>
          ) : (
            <>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20" aria-hidden="true">
                <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>
                <polyline points="17 21 17 13 7 13 7 21"/>
                <polyline points="7 3 7 8 15 8"/>
              </svg>
              Confirm &amp; Schedule Reminders
            </>
          )}
        </button>
      </div>
    </div>
  );
}
