import React, { useState } from 'react';

import type {
  GitCommandResponse,
  GitCommitInput,
  GitCreatePrInput,
  GitDiffResponse,
  GitPullRebaseInput,
  GitPushInput,
  GitStatusResponse,
} from '@/lib/types';

export interface GitPanelProps {
  projectId: string | null;
  status: GitStatusResponse | null;
  diff: GitDiffResponse | null;
  commandResult: GitCommandResponse | null;
  isLoading: boolean;
  error: string | null;
  onRefresh: (projectId: string) => Promise<void>;
  onCommit: (projectId: string, input: GitCommitInput) => Promise<void>;
  onPullRebase: (projectId: string, input: GitPullRebaseInput) => Promise<void>;
  onPush: (projectId: string, input: GitPushInput) => Promise<void>;
  onCreatePullRequest: (projectId: string, input: GitCreatePrInput) => Promise<void>;
}

const panelStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '12px',
  padding: '1rem',
  backgroundColor: '#ffffff',
};

const inputStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '8px',
  padding: '0.6rem 0.75rem',
  font: 'inherit',
};

const outputStyle = {
  whiteSpace: 'pre-wrap' as const,
  overflowX: 'auto' as const,
  background: '#f6f8fa',
  padding: '0.75rem',
  borderRadius: '8px',
  border: '1px solid #d8dee4',
};

export function GitPanel({
  projectId,
  status,
  diff,
  commandResult,
  isLoading,
  error,
  onRefresh,
  onCommit,
  onPullRebase,
  onPush,
  onCreatePullRequest,
}: GitPanelProps) {
  const [commitMessage, setCommitMessage] = useState('');
  const [prTitle, setPrTitle] = useState('');
  const [prBody, setPrBody] = useState('');
  const [prBase, setPrBase] = useState('');
  const [commitConfirm, setCommitConfirm] = useState(false);
  const [pullConfirm, setPullConfirm] = useState(false);
  const [pushConfirm, setPushConfirm] = useState(false);
  const [prConfirm, setPrConfirm] = useState(false);
  const isDisabled = !projectId || isLoading;
  const hasDiff = Boolean(diff?.diff.trim());
  const commandOutput = [commandResult?.stdout, commandResult?.stderr].filter(Boolean).join('\n\n').trim();

  return (
    <section style={panelStyle} aria-labelledby="git-panel-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h2 id="git-panel-heading" style={{ margin: 0 }}>Git</h2>
          <p style={{ margin: '0.35rem 0 0', color: '#57606a' }}>Load repository status and diff, then request backend Git operations with explicit confirmation.</p>
        </div>
        <button type="button" disabled={!projectId || isLoading} onClick={() => projectId ? onRefresh(projectId) : Promise.resolve()}>
          {isLoading ? 'Loading...' : 'Refresh Git'}
        </button>
      </div>

      {error ? <p role="alert">{error}</p> : null}
      {!projectId ? <p>Select a project to inspect Git state.</p> : null}

      <div style={{ display: 'grid', gap: '1rem', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', marginTop: '1rem' }}>
        <div>
          <h3 style={{ marginTop: 0 }}>Status</h3>
          {status ? (
            <>
              <p><strong>Branch:</strong> {status.branch || 'unknown'}</p>
              <p><strong>Upstream:</strong> {status.upstream || 'none'}</p>
              <p><strong>Summary:</strong> {status.short_text || 'clean'}</p>
              {status.files.length ? (
                <ul style={{ paddingLeft: '1.25rem' }}>
                  {status.files.map((file) => (
                    <li key={file.path}>{file.index_status}{file.worktree_status} {file.path}</li>
                  ))}
                </ul>
              ) : (
                <p>Working tree is clean.</p>
              )}
            </>
          ) : (
            <p>No Git status loaded yet.</p>
          )}
        </div>

        <div>
          <h3 style={{ marginTop: 0 }}>Diff</h3>
          <p>{hasDiff ? (diff?.stat || 'Diff available.') : 'No diff is available for the selected project.'}</p>
          <pre style={outputStyle}>
            {hasDiff ? diff?.diff : 'No diff is available for the selected project.'}
          </pre>
        </div>
      </div>

      <div style={{ display: 'grid', gap: '1rem', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', marginTop: '1rem' }}>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!projectId) {
              return;
            }

            if (!commitConfirm) {
              return;
            }

            void onCommit(projectId, { message: commitMessage, confirm: commitConfirm }).then(() => {
              setCommitMessage('');
              setCommitConfirm(false);
            });
          }}
        >
          <h3 style={{ marginTop: 0 }}>Commit</h3>
          <label style={{ display: 'grid', gap: '0.25rem' }}>
            <span>Commit message</span>
            <input style={inputStyle} value={commitMessage} onChange={(event) => setCommitMessage(event.target.value)} required disabled={isDisabled} />
          </label>
          <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', margin: '0.75rem 0' }}>
            <input type="checkbox" checked={commitConfirm} onChange={(event) => setCommitConfirm(event.target.checked)} disabled={isDisabled} />
            <span>I confirm this will run git commit in the selected repository</span>
          </label>
          <button type="submit" disabled={isDisabled || !commitConfirm}>Run commit</button>
        </form>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!projectId) {
              return;
            }

            if (!pullConfirm) {
              return;
            }

            void onPullRebase(projectId, { confirm: pullConfirm }).then(() => setPullConfirm(false));
          }}
        >
          <h3 style={{ marginTop: 0 }}>Pull rebase</h3>
          <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', margin: '0.75rem 0' }}>
            <input type="checkbox" checked={pullConfirm} onChange={(event) => setPullConfirm(event.target.checked)} disabled={isDisabled} />
            <span>I confirm this will run git pull --rebase</span>
          </label>
          <button type="submit" disabled={isDisabled || !pullConfirm}>Run pull --rebase</button>
        </form>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!projectId) {
              return;
            }

            if (!pushConfirm) {
              return;
            }

            void onPush(projectId, { confirm: pushConfirm }).then(() => setPushConfirm(false));
          }}
        >
          <h3 style={{ marginTop: 0 }}>Push</h3>
          <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', margin: '0.75rem 0' }}>
            <input type="checkbox" checked={pushConfirm} onChange={(event) => setPushConfirm(event.target.checked)} disabled={isDisabled} />
            <span>I confirm this will run git push</span>
          </label>
          <button type="submit" disabled={isDisabled || !pushConfirm}>Run push</button>
        </form>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!projectId) {
              return;
            }

            if (!prConfirm) {
              return;
            }

            void onCreatePullRequest(projectId, {
              title: prTitle,
              body: prBody,
              base: prBase || null,
              confirm: prConfirm,
            }).then(() => {
              setPrTitle('');
              setPrBody('');
              setPrBase('');
              setPrConfirm(false);
            });
          }}
        >
          <h3 style={{ marginTop: 0 }}>Create PR</h3>
          <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
            <span>PR title</span>
            <input style={inputStyle} value={prTitle} onChange={(event) => setPrTitle(event.target.value)} required disabled={isDisabled} />
          </label>
          <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
            <span>PR body</span>
            <textarea style={{ ...inputStyle, minHeight: '5rem' }} value={prBody} onChange={(event) => setPrBody(event.target.value)} required disabled={isDisabled} />
          </label>
          <label style={{ display: 'grid', gap: '0.25rem' }}>
            <span>Base branch (optional)</span>
            <input style={inputStyle} value={prBase} onChange={(event) => setPrBase(event.target.value)} disabled={isDisabled} />
          </label>
          <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', margin: '0.75rem 0' }}>
            <input type="checkbox" checked={prConfirm} onChange={(event) => setPrConfirm(event.target.checked)} disabled={isDisabled} />
            <span>I confirm this will run gh pr create</span>
          </label>
          <button type="submit" disabled={isDisabled || !prConfirm}>Run PR create</button>
        </form>
      </div>

      {commandResult ? (
        <div style={{ marginTop: '1rem', border: '1px solid #d0d7de', borderRadius: '10px', padding: '0.75rem' }}>
          <h3 style={{ marginTop: 0 }}>Last command result</h3>
          <p><strong>Operation:</strong> {commandResult.operation}</p>
          <p><strong>Command:</strong> {commandResult.command.join(' ')}</p>
          <p><strong>Return code:</strong> {commandResult.returncode}</p>
          <p><strong>Commit:</strong> {commandResult.commit_hash || 'n/a'}</p>
          <p><strong>PR URL:</strong> {commandResult.pr_url || 'n/a'}</p>
          <h4 style={{ marginBottom: '0.5rem' }}>Command output</h4>
          <pre style={outputStyle}>{commandOutput || 'No command output.'}</pre>
        </div>
      ) : (
        <div style={{ marginTop: '1rem', border: '1px solid #d0d7de', borderRadius: '10px', padding: '0.75rem' }}>
          <h3 style={{ marginTop: 0 }}>Last command result</h3>
          <p>No Git command has been run in this session.</p>
        </div>
      )}
    </section>
  );
}
