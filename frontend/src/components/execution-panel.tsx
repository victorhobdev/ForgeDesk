import React from 'react';

import type { Execution } from '@/lib/types';

export interface ExecutionPanelProps {
  executions: Execution[];
  selectedExecutionId: string | null;
  isLoading: boolean;
  error: string | null;
  onSelectExecution: (executionId: string) => void;
  onRefreshExecution: (executionId: string) => Promise<void>;
}

export function getExecutionDisplayState(status: string | null): 'empty' | 'active' | 'success' | 'failure' {
  if (!status) return 'empty';
  switch (status) {
    case 'created':
    case 'submitted':
    case 'queued':
    case 'running':
      return 'active';
    case 'completed':
    case 'succeeded':
      return 'success';
    case 'failed':
    case 'cancelled':
    case 'unknown':
    default:
      return 'failure';
  }
}

function stateToTag(state: string): { label: string; cls: string; icon: string } {
  switch (state) {
    case 'active': return { label: 'Running', cls: 'status-tag--running', icon: '⟳' };
    case 'success': return { label: 'Succeeded', cls: 'status-tag--success', icon: '✓' };
    case 'failure': return { label: 'Failed', cls: 'status-tag--failed', icon: '⊘' };
    default: return { label: 'Idle', cls: 'status-tag--idle', icon: '○' };
  }
}

function recentIcon(status: string): { icon: string; cls: string } {
  const state = getExecutionDisplayState(status);
  switch (state) {
    case 'active': return { icon: '⟳', cls: 'exec__recent-icon exec__recent-icon--running' };
    case 'success': return { icon: '✓', cls: 'exec__recent-icon exec__recent-icon--success' };
    case 'failure': return { icon: '⊘', cls: 'exec__recent-icon exec__recent-icon--failed' };
    default: return { icon: '○', cls: 'exec__recent-icon' };
  }
}

export function ExecutionPanel({
  executions,
  selectedExecutionId,
  isLoading,
  error,
  onSelectExecution,
  onRefreshExecution,
}: ExecutionPanelProps) {
  const selected = executions.find((e) => e.id === selectedExecutionId) || executions[0] || null;
  const displayState = getExecutionDisplayState(selected?.status ?? null);
  const tag = stateToTag(displayState);
  const cardCls = displayState === 'failure' ? ' exec__status-card--failed'
    : displayState === 'success' ? ' exec__status-card--success'
    : displayState === 'active' ? ' exec__status-card--running' : '';

  return (
    <div className="panel exec-inspector" aria-labelledby="exec-heading">
      <div className="panel__header">
        <h2 id="exec-heading" className="panel__title">Executions</h2>
      </div>

      {error ? <p className="error-text">{error}</p> : null}
      {isLoading ? <p className="loading-text">Loading…</p> : null}

      <div className={`exec__status-card${cardCls}`}>
        <div className="exec__row">
          <span style={{ fontSize: 14, fontWeight: 700, color: '#e1e4ea' }}>Run Status</span>
          <span className={`status-tag ${tag.cls}`}><span>{tag.icon}</span> <span>{tag.label}</span></span>
        </div>
        {selected ? (
          <div className="exec__row" style={{ marginTop: 4 }}>
            <span className="exec__label">Status:</span>
            <span className="exec__value">{selected.status}</span>
          </div>
        ) : null}

        {selected ? (
          <>
            <div className="exec__row" style={{ marginTop: 6 }}>
              <span className="exec__label">Model:</span>
              <span className="exec__value">{selected.model || '—'}</span>
            </div>
            <div className="exec__row">
              <span className="exec__label">Goal:</span>
              <span className="exec__value">{selected.goal || '—'}</span>
            </div>

            {selected.final_summary ? (
              <p className="exec__summary-text">{selected.final_summary}</p>
            ) : null}

            {selected.error_message ? (
              <div className="exec__error-block" role="alert">
                {selected.error_message}
              </div>
            ) : null}

            <button
              type="button"
              className="git__btn"
              style={{ marginTop: 8 }}
              onClick={() => onRefreshExecution(selected.id)}
            >
              ↻ Refresh execution
            </button>
          </>
        ) : (
          <p className="loading-text" style={{ marginTop: 4 }}>No executions yet.</p>
        )}
      </div>

      {executions.length > 0 ? (
        <>
          <div className="exec__recent-title">Recent Runs</div>
          <ul className="exec__recent-list">
            {executions.slice(0, 5).map((ex) => {
              const ri = recentIcon(ex.status);
              return (
                <li
                  key={ex.id}
                  className="exec__recent-item"
                  onClick={() => onSelectExecution(ex.id)}
                >
                  <span className={ri.cls}>{ri.icon}</span>
                  <span>{ex.status}</span>
                  <span> – {ex.goal ? ex.goal.slice(0, 40) : 'no goal'}</span>
                </li>
              );
            })}
          </ul>
        </>
      ) : null}
    </div>
  );
}
