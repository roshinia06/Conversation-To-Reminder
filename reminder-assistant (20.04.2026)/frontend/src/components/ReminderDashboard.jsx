import React, { useState, useEffect, useCallback, useRef } from 'react';
import { getTasks, deleteTask, updateTaskStatus } from '../services/api';

const STATUS_CONFIG = {
  pending:   { label: 'Pending',   cls: 'badge--yellow' },
  completed: { label: 'Completed', cls: 'badge--green'  },
  dismissed: { label: 'Dismissed', cls: 'badge--grey'   },
};

const formatDateTime = (iso) => {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  } catch {
    return iso;
  }
};

const ConfidencePill = ({ score }) => {
  const pct = Math.round((score || 0) * 100);
  const cls = pct >= 85 ? 'badge--green' : pct >= 75 ? 'badge--yellow' : 'badge--grey';
  return <span className={`badge ${cls}`}>{pct}%</span>;
};

/** Returns true if the task due time is within the last 10 minutes and task is still pending */
function isRecentlyDue(task) {
  if (task.status !== 'pending' || !task.due_datetime) return false;
  const due = new Date(task.due_datetime);
  const now = new Date();
  const diffMs = now - due;
  return diffMs >= 0 && diffMs <= 10 * 60 * 1000; // within 10 min past due
}

export default function ReminderDashboard() {
  const [tasks, setTasks]         = useState([]);
  const [loading, setLoading]     = useState(true);
  const [error, setError]         = useState('');
  const [filter, setFilter]       = useState('all');
  const [dueBanner, setDueBanner] = useState(null); // { id, task_name }
  const prevTasksRef              = useRef([]);

  /* ─── Fetch tasks ──────────────────────────────────────────────── */
  const fetchTasks = useCallback(async () => {
    try {
      const res = await getTasks();
      const incoming = res.data.tasks;

      // Detect newly-due tasks (were pending before, now recently due)
      const prevIds = new Set(prevTasksRef.current.map(t => t.id));
      const nowDue = incoming.find(
        t => isRecentlyDue(t) && (
          !prevIds.has(t.id) ||
          prevTasksRef.current.find(p => p.id === t.id)?.status === 'pending'
        )
      );
      if (nowDue) setDueBanner({ id: nowDue.id, task_name: nowDue.task_name });

      prevTasksRef.current = incoming;
      setTasks(incoming);
      setError('');
    } catch {
      setError('Failed to fetch tasks from backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTasks();
    // Poll every 10 s so dashboard stays fresh without hammering the server
    const interval = setInterval(fetchTasks, 10000);
    return () => clearInterval(interval);
  }, [fetchTasks]);

  /* ─── Actions ──────────────────────────────────────────────────── */
  const handleDelete = async (id) => {
    if (!window.confirm('Delete this task permanently?')) return;
    try {
      await deleteTask(id);
      setTasks((prev) => prev.filter((t) => t.id !== id));
      if (dueBanner?.id === id) setDueBanner(null);
    } catch {
      alert('Failed to delete task.');
    }
  };

  const handleStatusChange = async (id, status) => {
    try {
      await updateTaskStatus(id, status);
      setTasks((prev) =>
        prev.map((t) => (t.id === id ? { ...t, status } : t))
      );
      if (dueBanner?.id === id) setDueBanner(null);
    } catch {
      alert('Failed to update status.');
    }
  };

  const handleComplete = async (id) => {
    await handleStatusChange(id, 'completed');
  };

  const dismissBanner = () => setDueBanner(null);

  /* ─── Filter ────────────────────────────────────────────────────── */
  const filtered =
    filter === 'all' ? tasks : tasks.filter((t) => t.status === filter);

  return (
    <div className="dashboard">
      {/* ── Due-now banner ────────────────────────────────────────── */}
      {dueBanner && (
        <div className="due-banner" role="alert" aria-live="assertive">
          <span className="due-banner__icon">🔔</span>
          <div className="due-banner__body">
            <strong>Reminder due now!</strong>
            <span className="due-banner__name">{dueBanner.task_name}</span>
          </div>
          <div className="due-banner__actions">
            <button
              id={`banner-complete-${dueBanner.id}`}
              className="due-banner__btn due-banner__btn--done"
              onClick={() => handleComplete(dueBanner.id)}
              aria-label="Mark as done"
            >
              ✓ Done
            </button>
            <button
              id="banner-dismiss"
              className="due-banner__btn due-banner__btn--dismiss"
              onClick={dismissBanner}
              aria-label="Dismiss banner"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {/* ── Header ───────────────────────────────────────────────── */}
      <div className="dashboard__header">
        <div>
          <h2>Reminder Dashboard</h2>
          <p className="subtitle">All scheduled and past reminders</p>
        </div>
        <div className="dashboard__meta">
          <span className="task-count">{tasks.length} total task{tasks.length !== 1 ? 's' : ''}</span>
          <button
            id="refresh-tasks-btn"
            className="btn btn--ghost btn--small"
            onClick={fetchTasks}
            aria-label="Refresh tasks"
          >
            ↻ Refresh
          </button>
        </div>
      </div>

      {/* Filter tabs */}
      <div className="filter-tabs" role="tablist">
        {['all', 'pending', 'completed', 'dismissed'].map((f) => (
          <button
            key={f}
            role="tab"
            id={`filter-${f}`}
            className={`filter-tab ${filter === f ? 'filter-tab--active' : ''}`}
            onClick={() => setFilter(f)}
            aria-selected={filter === f}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
            {f === 'pending' && tasks.filter(t => t.status === 'pending').length > 0 && (
              <span className="filter-badge">
                {tasks.filter(t => t.status === 'pending').length}
              </span>
            )}
          </button>
        ))}
      </div>

      {error && <p className="error-message" role="alert">{error}</p>}

      {loading ? (
        <div className="dashboard__loading">
          <span className="spinner" aria-label="Loading tasks" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="dashboard__empty">
          <div className="empty-icon">📋</div>
          <p>No {filter !== 'all' ? filter : ''} tasks found.</p>
          <p className="subtitle">Record and confirm tasks using the Record tab.</p>
        </div>
      ) : (
        <div className="task-table-wrap">
          <table className="task-table" aria-label="Tasks">
            <thead>
              <tr>
                <th>Task</th>
                <th>Due Date</th>
                <th>Confidence</th>
                <th>Status</th>
                <th>Created</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((task) => {
                const scfg = STATUS_CONFIG[task.status] || STATUS_CONFIG.pending;
                const isDue = isRecentlyDue(task);
                return (
                  <tr
                    key={task.id}
                    className={`task-row task-row--${task.status}${isDue ? ' task-row--due-now' : ''}`}
                  >
                    <td className="task-row__name">
                      {isDue && <span className="due-pulse" title="Due now!" aria-label="Due now">🔔 </span>}
                      {task.task_name}
                    </td>
                    <td>{formatDateTime(task.due_datetime)}</td>
                    <td><ConfidencePill score={task.confidence} /></td>
                    <td>
                      <span className={`badge ${scfg.cls}`}>{scfg.label}</span>
                    </td>
                    <td className="task-row__created">{formatDateTime(task.created_at)}</td>
                    <td>
                      <div className="row-actions">
                        {task.status === 'pending' && (
                          <>
                            <button
                              id={`complete-task-${task.id}`}
                              className={`icon-btn icon-btn--approve${isDue ? ' icon-btn--pulse' : ''}`}
                              title="Mark complete"
                              onClick={() => handleStatusChange(task.id, 'completed')}
                              aria-label="Mark complete"
                            >✓</button>
                            <button
                              id={`dismiss-task-${task.id}`}
                              className="icon-btn icon-btn--dismiss"
                              title="Dismiss"
                              onClick={() => handleStatusChange(task.id, 'dismissed')}
                              aria-label="Dismiss task"
                            >✕</button>
                          </>
                        )}
                        <button
                          id={`delete-task-${task.id}`}
                          className="icon-btn icon-btn--delete"
                          title="Delete permanently"
                          onClick={() => handleDelete(task.id)}
                          aria-label="Delete task"
                        >🗑</button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
