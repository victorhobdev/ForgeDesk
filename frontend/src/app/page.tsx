'use client';

import React, { useEffect, useState } from 'react';

import { ChatPanel } from '@/components/chat-panel';
import { ExecutionPanel } from '@/components/execution-panel';
import { GitPanel } from '@/components/git-panel';
import { ProjectPanel } from '@/components/project-panel';
import { apiClient } from '@/lib/api';
import type {
  Chat,
  CreateAskInput,
  CreateChatInput,
  CreateMessageInput,
  CreateProjectInput,
  Execution,
  GitCommandResponse,
  GitCommitInput,
  GitCreatePrInput,
  GitDiffResponse,
  GitPullRebaseInput,
  GitPushInput,
  GitStatusResponse,
  HealthResponse,
  Message,
  Project,
} from '@/lib/types';

type Loadable<T> = {
  data: T;
  isLoading: boolean;
  error: string | null;
};

function createLoadable<T>(data: T): Loadable<T> {
  return {
    data,
    isLoading: false,
    error: null,
  };
}

function getErrorMessage(error: unknown): string {
  if (error instanceof Error && error.message) {
    return error.message;
  }

  return 'Request failed.';
}

export default function HomePage() {
  const [health, setHealth] = useState<Loadable<HealthResponse | null>>(createLoadable<HealthResponse | null>(null));
  const [projects, setProjects] = useState<Loadable<Project[]>>(createLoadable<Project[]>([]));
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [chats, setChats] = useState<Loadable<Chat[]>>(createLoadable<Chat[]>([]));
  const [selectedChatId, setSelectedChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Loadable<Message[]>>(createLoadable<Message[]>([]));
  const [executions, setExecutions] = useState<Loadable<Execution[]>>(createLoadable<Execution[]>([]));
  const [selectedExecutionId, setSelectedExecutionId] = useState<string | null>(null);
  const [gitStatus, setGitStatus] = useState<Loadable<GitStatusResponse | null>>(createLoadable<GitStatusResponse | null>(null));
  const [gitDiff, setGitDiff] = useState<Loadable<GitDiffResponse | null>>(createLoadable<GitDiffResponse | null>(null));
  const [gitCommandResult, setGitCommandResult] = useState<GitCommandResponse | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    void loadHealth();
    void loadProjects();
  }, []);

  useEffect(() => {
    if (selectedProjectId) {
      void loadChats(selectedProjectId);
      void loadGit(selectedProjectId);
      return;
    }

    setChats(createLoadable<Chat[]>([]));
    setMessages(createLoadable<Message[]>([]));
    setExecutions(createLoadable<Execution[]>([]));
    setGitStatus(createLoadable<GitStatusResponse | null>(null));
    setGitDiff(createLoadable<GitDiffResponse | null>(null));
    setSelectedChatId(null);
    setSelectedExecutionId(null);
    setGitCommandResult(null);
  }, [selectedProjectId]);

  useEffect(() => {
    if (selectedChatId) {
      void loadMessages(selectedChatId);
      void loadExecutions(selectedChatId);
      return;
    }

    setMessages(createLoadable<Message[]>([]));
    setExecutions(createLoadable<Execution[]>([]));
    setSelectedExecutionId(null);
  }, [selectedChatId]);

  async function loadHealth() {
    setHealth((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getHealth();
      setHealth({ data: response, isLoading: false, error: null });
    } catch (error) {
      setHealth({ data: null, isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadProjects(nextSelectedProjectId?: string | null) {
    setProjects((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listProjects();
      setProjects({ data: response, isLoading: false, error: null });

      const selectedId = nextSelectedProjectId ?? selectedProjectId;
      const hasSelectedProject = selectedId ? response.some((project) => project.id === selectedId) : false;
      const resolvedProjectId = hasSelectedProject ? selectedId : response[0]?.id ?? null;
      setSelectedProjectId(resolvedProjectId);
    } catch (error) {
      setProjects({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function handleCreateProject(input: CreateProjectInput) {
    setActionError(null);

    try {
      const project = await apiClient.createProject(input);
      await loadProjects(project.id);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function loadChats(projectId: string, nextSelectedChatId?: string | null) {
    setChats((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listChats(projectId);
      setChats({ data: response, isLoading: false, error: null });

      const selectedId = nextSelectedChatId ?? selectedChatId;
      const hasSelectedChat = selectedId ? response.some((chat) => chat.id === selectedId) : false;
      const resolvedChatId = hasSelectedChat ? selectedId : response[0]?.id ?? null;
      setSelectedChatId(resolvedChatId);
    } catch (error) {
      setChats({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function handleCreateChat(projectId: string, input: CreateChatInput) {
    setActionError(null);

    try {
      const chat = await apiClient.createChat(projectId, input);
      await loadChats(projectId, chat.id);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function loadMessages(chatId: string) {
    setMessages((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listMessages(chatId);
      setMessages({ data: response, isLoading: false, error: null });
    } catch (error) {
      setMessages({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadExecutions(chatId: string, nextSelectedExecutionId?: string | null) {
    setExecutions((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listChatExecutions(chatId);
      setExecutions({ data: response, isLoading: false, error: null });

      const selectedId = nextSelectedExecutionId ?? selectedExecutionId;
      const hasSelectedExecution = selectedId ? response.some((execution) => execution.id === selectedId) : false;
      const resolvedExecutionId = hasSelectedExecution ? selectedId : response[0]?.id ?? null;
      setSelectedExecutionId(resolvedExecutionId);
    } catch (error) {
      setExecutions({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function handleCreateMessage(chatId: string, input: CreateMessageInput) {
    setActionError(null);

    try {
      const response = await apiClient.createMessage(chatId, input);
      await loadMessages(chatId);

      if (input.create_execution || response.execution) {
        await loadExecutions(chatId, response.execution?.id ?? null);
      }
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function handleAsk(chatId: string, input: CreateAskInput) {
    setActionError(null);

    try {
      await apiClient.ask(chatId, input);
      await loadMessages(chatId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function handleRefreshExecution(executionId: string) {
    if (!selectedChatId) {
      return;
    }

    setActionError(null);

    try {
      await apiClient.refreshExecution(executionId);
      await loadExecutions(selectedChatId, executionId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function loadGit(projectId: string) {
    setGitStatus((current) => ({ ...current, isLoading: true, error: null }));
    setGitDiff((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const [status, diff] = await Promise.all([apiClient.getGitStatus(projectId), apiClient.getGitDiff(projectId)]);
      setGitStatus({ data: status, isLoading: false, error: null });
      setGitDiff({ data: diff, isLoading: false, error: null });
    } catch (error) {
      const message = getErrorMessage(error);
      setGitStatus({ data: null, isLoading: false, error: message });
      setGitDiff({ data: null, isLoading: false, error: message });
    }
  }

  async function handleCommit(projectId: string, input: GitCommitInput) {
    setActionError(null);

    try {
      const result = await apiClient.commitGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function handlePullRebase(projectId: string, input: GitPullRebaseInput) {
    setActionError(null);

    try {
      const result = await apiClient.pullRebaseGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function handlePush(projectId: string, input: GitPushInput) {
    setActionError(null);

    try {
      const result = await apiClient.pushGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  async function handleCreatePullRequest(projectId: string, input: GitCreatePrInput) {
    setActionError(null);

    try {
      const result = await apiClient.createPullRequest(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setActionError(getErrorMessage(error));
    }
  }

  const selectedProject = projects.data.find((project) => project.id === selectedProjectId) || null;
  const combinedGitError = actionError || gitStatus.error || gitDiff.error;

  return (
    <main style={{ background: '#f6f8fa', minHeight: '100vh', color: '#1f2328' }}>
      <div style={{ maxWidth: '1400px', margin: '0 auto', padding: '2rem 1rem 3rem' }}>
        <header style={{ marginBottom: '1.5rem' }}>
          <h1 style={{ marginBottom: '0.5rem' }}>ForgeDesk Operator Console</h1>
          <p style={{ margin: 0, maxWidth: '70ch', color: '#57606a' }}>
            Manage local projects, chats, safe-run executions, and backend-mediated Git actions from a single orchestration page.
          </p>
          <div style={{ marginTop: '1rem', padding: '0.75rem 1rem', background: '#ffffff', border: '1px solid #d0d7de', borderRadius: '12px' }}>
            <strong>Health:</strong>{' '}
            {health.isLoading ? 'Loading...' : health.error ? health.error : health.data ? `${health.data.status} (db: ${health.data.database.status}, swe-af: ${health.data.swe_af.status})` : 'Unavailable'}
          </div>
          {actionError ? <p role="alert" style={{ marginTop: '0.75rem' }}>{actionError}</p> : null}
        </header>

        <div style={{ display: 'grid', gap: '1rem' }}>
          <ProjectPanel
            projects={projects.data}
            selectedProjectId={selectedProjectId}
            isLoading={projects.isLoading}
            error={projects.error}
            onSelectProject={(projectId) => setSelectedProjectId(projectId)}
            onCreateProject={handleCreateProject}
          />

          <div style={{ display: 'grid', gap: '1rem', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))' }}>
            <ChatPanel
              projectId={selectedProjectId}
              chats={chats.data}
              selectedChatId={selectedChatId}
              messages={messages.data}
              isLoadingChats={chats.isLoading}
              isLoadingMessages={messages.isLoading}
              error={chats.error || messages.error}
              onSelectChat={(chatId) => setSelectedChatId(chatId)}
              onCreateChat={handleCreateChat}
              onCreateMessage={handleCreateMessage}
              onAsk={handleAsk}
            />

            <ExecutionPanel
              executions={executions.data}
              selectedExecutionId={selectedExecutionId}
              isLoading={executions.isLoading}
              error={executions.error}
              onSelectExecution={(executionId) => setSelectedExecutionId(executionId)}
              onRefreshExecution={handleRefreshExecution}
            />
          </div>

          <GitPanel
            projectId={selectedProjectId}
            status={gitStatus.data}
            diff={gitDiff.data}
            commandResult={gitCommandResult}
            isLoading={gitStatus.isLoading || gitDiff.isLoading}
            error={combinedGitError}
            onRefresh={loadGit}
            onCommit={handleCommit}
            onPullRebase={handlePullRebase}
            onPush={handlePush}
            onCreatePullRequest={handleCreatePullRequest}
          />
        </div>

        <footer style={{ marginTop: '1.5rem', color: '#57606a' }}>
          <small>
            Selected project: {selectedProject ? `${selectedProject.name} (${selectedProject.host_path})` : 'none'}
          </small>
        </footer>
      </div>
    </main>
  );
}
