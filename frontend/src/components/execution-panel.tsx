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

const panelStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '12px',
  padding: '1rem',
  backgroundColor: '#ffffff',
};

const detailCardStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '10px',
  padding: '0.75rem',
};

const stateCopy: Record<'empty' | 'active' | 'success' | 'failure', string> = {
  empty: 'No executions yet. Ask replies appear in the conversation, not here.',
  active: 'Build in progress.',
  success: 'Build completed successfully.',
  failure: 'Build finished with a failure state.',
};

export function getExecutionDisplayState(status: string | null): 'empty' | 'active' | 'success' | 'failure' {
  if (!status) {
    return 'empty';
  }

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

export function ExecutionPanel({
  executions,
  selectedExecutionId,
  isLoading,
  error,
  onSelectExecution,
  onRefreshExecution,
}: ExecutionPanelProps) {
  const selectedExecution = executions.find((execution) => execution.id === selectedExecutionId) || executions[0] || null;
  const displayState = getExecutionDisplayState(selectedExecution?.status ?? null);

  return (
    <section style={panelStyle} aria-labelledby="execution-panel-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h2 id="execution-panel-heading" style={{ margin: 0 }}>Executions</h2>
          <p style={{ margin: '0.35rem 0 0', color: '#57606a' }}>Track the latest safe-run execution. No executions yet means Ask stayed read-only or Build has not been started. Ask replies appear in the conversation timeline instead of this panel.</p>
        </div>
        {isLoading ? <span>Loading executions...</span> : null}
      </div>

      {error ? <p role="alert">{error}</p> : null}

      <div style={{ ...detailCardStyle, marginTop: '1rem', backgroundColor: '#f6f8fa' }}>
        <p style={{ margin: 0 }}><strong>Build state:</strong> {stateCopy[displayState]}</p>
      </div>

      <div style={{ display: 'grid', gap: '1rem', gridTemplateColumns: 'minmax(0, 0.9fr) minmax(0, 1.1fr)', marginTop: '1rem' }}>
        <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: '0.5rem' }}>
          {executions.map((execution, index) => (
            <li key={execution.id}>
              <button
                type="button"
                onClick={() => onSelectExecution(execution.id)}
                aria-pressed={selectedExecution?.id === execution.id}
                style={{
                  width: '100%',
                  textAlign: 'left',
                  border: selectedExecution?.id === execution.id ? '2px solid #1a7f37' : '1px solid #d0d7de',
                  borderRadius: '10px',
                  padding: '0.75rem',
                  background: index === 0 ? '#eefbf3' : '#f6f8fa',
                }}
              >
                <strong>{execution.status}</strong>
                <div>{execution.goal}</div>
                <small>{execution.mode}</small>
              </button>
            </li>
          ))}
        </ul>

        <div style={detailCardStyle}>
          {selectedExecution ? (
            <>
              <h3 style={{ marginTop: 0 }}>Selected execution</h3>
              <p><strong>Status:</strong> {selectedExecution.status}</p>
              <p><strong>Build state:</strong> {stateCopy[displayState]}</p>
              <p><strong>Model:</strong> {selectedExecution.model}</p>
              <p><strong>Goal:</strong> {selectedExecution.goal}</p>
              <p><strong>Started:</strong> {selectedExecution.started_at || 'Not started'}</p>
              <p><strong>Finished:</strong> {selectedExecution.finished_at || 'Not finished'}</p>
              <p><strong>Summary:</strong> {selectedExecution.final_summary || 'No summary yet.'}</p>
              <p><strong>Error:</strong> {selectedExecution.error_message || 'None'}</p>
              <button type="button" onClick={() => onRefreshExecution(selectedExecution.id)}>
                Refresh execution
              </button>
            </>
          ) : (
            <>
              <p>No executions yet.</p>
              <p>{stateCopy.empty}</p>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
