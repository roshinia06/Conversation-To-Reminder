import React, { useState, useEffect, useCallback } from 'react';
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

export default function ReminderDashboard() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');

  const fetchTasks = useCallback(async () => {
    try {
      const res = await getTasks();
      setTasks(res.data.tasks);
      setError('');
    } catch {
      setError('Failed to fetch tasks from backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTasks();
    const interval = setInterval(fetchTasks, 30000); // auto-refresh every 30 s
    return () => clearInterval(interval);
  }, [fetchTasks]);

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this task permanently?')) return;
    try {
      await deleteTask(id);
      setTasks((prev) => prev.filter((t) => t.id !== id));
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
    } catch {
      alert('Failed to update status.');
    }
  };

  const filtered =
    filter === 'all' ? tasks : tasks.filter((t) => t.status === filter);

  return (
    <div className="dashboard">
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
                return (
                  <tr key={task.id} className={`task-row task-row--${task.status}`}>
                    <td className="task-row__name">{task.task_name}</td>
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
                              className="icon-btn icon-btn--approve"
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
