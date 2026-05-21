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
  const [showDiff, setShowDiff] = useState(false);
  const [activeAction, setActiveAction] = useState<'commit' | 'pull' | 'push' | 'pr' | null>(null);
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
  const isDirty = status?.is_dirty ?? false;
  const changedCount = status?.files.length ?? 0;
  const branch = status?.branch || '—';

  return (
    <div className="panel git-inspector" aria-labelledby="git-heading">
      <div className="panel__header">
        <h2 id="git-heading" className="panel__title">Git</h2>
        <span className="git__branch-pill">⎇ {branch}</span>
      </div>

      {error ? <p role="alert" className="error-text">{error}</p> : null}
      {!projectId ? <p className="loading-text">Select a project to inspect Git state.</p> : null}

      <div className="git__header-row">
        <span className="git__info">{changedCount} changed file{changedCount !== 1 ? 's' : ''}</span>
        <span className={`git__state-tag ${isDirty ? 'git__state-tag--dirty' : 'git__state-tag--clean'}`}>
          {isDirty ? 'Dirty' : 'Clean'}
        </span>
      </div>

      {diff ? (
        <div className="exec__row">
          <span className="exec__label">Stat:</span>
          <span className="exec__value">{diff.stat}</span>
        </div>
      ) : null}

      <div className="git__actions">
        <div className="git__btn-row">
          <button type="button" className="git__btn" disabled={isDisabled} onClick={() => setShowDiff(!showDiff)}>
            View Diff
          </button>
          <button type="button" className="git__btn" disabled={isDisabled} onClick={() => projectId ? onRefresh(projectId) : undefined}>
            Refresh Git
          </button>
        </div>
        <div className="git__btn-row">
          <button type="button" className="git__btn git__btn--primary" disabled={isDisabled} onClick={() => setActiveAction(activeAction === 'commit' ? null : 'commit')}>
            Commit
          </button>
          <button type="button" className="git__btn" disabled={isDisabled} onClick={() => setActiveAction(activeAction === 'pull' ? null : 'pull')}>
            Pull
          </button>
          <button type="button" className="git__btn" disabled={isDisabled} onClick={() => setActiveAction(activeAction === 'push' ? null : 'push')}>
            Push
          </button>
          <button type="button" className="git__btn" disabled={isDisabled} onClick={() => setActiveAction(activeAction === 'pr' ? null : 'pr')}>
            PR
          </button>
        </div>
      </div>

      {/* Commit */}
      {activeAction === 'commit' ? <form className="git-commit-form" onSubmit={(e) => {
        e.preventDefault();
        if (!projectId || !commitConfirm) return;
        void onCommit(projectId, { message: commitMessage, confirm: commitConfirm }).then(() => {
          setCommitMessage('');
          setCommitConfirm(false);
          setActiveAction(null);
        });
      }}>
        <input className="git-commit-form__input" aria-label="Commit message" placeholder="Commit message" value={commitMessage} onChange={(e) => setCommitMessage(e.target.value)} required disabled={isDisabled} />
        <label className="git-commit-form__confirm">
          <input type="checkbox" checked={commitConfirm} onChange={(e) => setCommitConfirm(e.target.checked)} disabled={isDisabled} />
          I confirm this will run git commit in the selected repository
        </label>
        <button type="submit" className="git__btn git__btn--primary" disabled={isDisabled || !commitConfirm}>Run commit</button>
      </form> : null}

      {/* Pull rebase */}
      {activeAction === 'pull' ? <form className="git-commit-form" onSubmit={(e) => {
        e.preventDefault();
        if (!projectId || !pullConfirm) return;
        void onPullRebase(projectId, { confirm: pullConfirm }).then(() => {
          setPullConfirm(false);
          setActiveAction(null);
        });
      }}>
        <label className="git-commit-form__confirm">
          <input type="checkbox" checked={pullConfirm} onChange={(e) => setPullConfirm(e.target.checked)} disabled={isDisabled} />
          I confirm this will run git pull --rebase
        </label>
        <button type="submit" className="git__btn" disabled={isDisabled || !pullConfirm}>Run pull --rebase</button>
      </form> : null}

      {/* Push */}
      {activeAction === 'push' ? <form className="git-commit-form" onSubmit={(e) => {
        e.preventDefault();
        if (!projectId || !pushConfirm) return;
        void onPush(projectId, { confirm: pushConfirm }).then(() => {
          setPushConfirm(false);
          setActiveAction(null);
        });
      }}>
        <label className="git-commit-form__confirm">
          <input type="checkbox" checked={pushConfirm} onChange={(e) => setPushConfirm(e.target.checked)} disabled={isDisabled} />
          I confirm this will run git push
        </label>
        <button type="submit" className="git__btn" disabled={isDisabled || !pushConfirm}>Run push</button>
      </form> : null}

      {/* PR */}
      {activeAction === 'pr' ? <form className="git-commit-form" onSubmit={(e) => {
        e.preventDefault();
        if (!projectId || !prConfirm) return;
        void onCreatePullRequest(projectId, { title: prTitle, body: prBody, base: prBase || null, confirm: prConfirm }).then(() => {
          setPrTitle(''); setPrBody(''); setPrBase(''); setPrConfirm(false);
          setActiveAction(null);
        });
      }}>
        <input className="git-commit-form__input" aria-label="PR title" placeholder="PR title" value={prTitle} onChange={(e) => setPrTitle(e.target.value)} required disabled={isDisabled} />
        <textarea className="git-commit-form__input" aria-label="PR body" placeholder="PR body" value={prBody} onChange={(e) => setPrBody(e.target.value)} required disabled={isDisabled} rows={2} />
        <input className="git-commit-form__input" placeholder="Base branch (optional)" value={prBase} onChange={(e) => setPrBase(e.target.value)} disabled={isDisabled} />
        <label className="git-commit-form__confirm">
          <input type="checkbox" checked={prConfirm} onChange={(e) => setPrConfirm(e.target.checked)} disabled={isDisabled} />
          I confirm this will run gh pr create
        </label>
        <button type="submit" className="git__btn git__btn--primary" disabled={isDisabled || !prConfirm}>Run PR create</button>
      </form> : null}

      {/* Command result */}
      {commandResult ? (
        <div style={{ marginTop: 8, fontSize: 11, color: commandResult.returncode === 0 ? '#3fb950' : '#f85149' }}>
          {commandResult.operation}: {commandResult.returncode === 0 ? 'OK' : `exit ${commandResult.returncode}`}
        </div>
      ) : null}

      {/* Diff overlay */}
      {showDiff ? (
        <div className="diff-overlay" onClick={() => setShowDiff(false)}>
          <div className="diff-modal" onClick={(e) => e.stopPropagation()}>
            <div className="diff-modal__header">
              <span className="diff-modal__title">Diff — {diff?.stat || 'no stat'}</span>
              <button className="diff-modal__close" onClick={() => setShowDiff(false)}>✕</button>
            </div>
            <div className="diff-modal__body">
              <pre className="diff-modal__pre">{hasDiff ? diff?.diff : 'No diff available.'}</pre>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
