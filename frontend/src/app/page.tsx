'use client';

import React, { useEffect, useState } from 'react';

import { ChatPanel } from '@/components/chat-panel';
import { ExecutionPanel } from '@/components/execution-panel';
import { GitPanel } from '@/components/git-panel';
import { ProjectPanel } from '@/components/project-panel';
import { apiClient } from '@/lib/api';
import type {
  AskResponse,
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
  const [chatActionError, setChatActionError] = useState<string | null>(null);
  const [executionActionError, setExecutionActionError] = useState<string | null>(null);
  const [gitActionError, setGitActionError] = useState<string | null>(null);

  useEffect(() => {
    void loadHealth();
    void loadProjects();
  }, []);

  useEffect(() => {
    setSelectedChatId(null);
    setSelectedExecutionId(null);
    setMessages(createLoadable<Message[]>([]));
    setExecutions(createLoadable<Execution[]>([]));
    setGitStatus(createLoadable<GitStatusResponse | null>(null));
    setGitDiff(createLoadable<GitDiffResponse | null>(null));
    setGitCommandResult(null);

    if (selectedProjectId) {
      void loadChats(selectedProjectId);
      void loadGit(selectedProjectId);
      return;
    }

    setChats(createLoadable<Chat[]>([]));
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
    setChatActionError(null);
    setExecutionActionError(null);
    setGitActionError(null);

    try {
      const project = await apiClient.createProject(input);
      await loadProjects(project.id);
    } catch (error) {
      setChatActionError(getErrorMessage(error));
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
    setChatActionError(null);

    try {
      const chat = await apiClient.createChat(projectId, input);
      await loadChats(projectId, chat.id);
    } catch (error) {
      setChatActionError(getErrorMessage(error));
    }
  }

  async function handleAsk(chatId: string, input: CreateAskInput): Promise<AskResponse> {
    setChatActionError(null);

    try {
      const response = await apiClient.ask(chatId, input);
      await loadMessages(chatId);
      return response;
    } catch (error) {
      const message = getErrorMessage(error);
      setChatActionError(message);
      throw error;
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
    setChatActionError(null);
    setExecutionActionError(null);

    try {
      const response = await apiClient.createMessage(chatId, input);
      await loadMessages(chatId);

      if (input.create_execution || response.execution) {
        await loadExecutions(chatId, response.execution?.id ?? null);
      }
    } catch (error) {
      const message = getErrorMessage(error);

      if (input.create_execution) {
        setExecutionActionError(message);
        return;
      }

      setChatActionError(message);
    }
  }

  async function handleRefreshExecution(executionId: string) {
    if (!selectedChatId) {
      return;
    }

    setExecutionActionError(null);

    try {
      await apiClient.refreshExecution(executionId);
      await loadExecutions(selectedChatId, executionId);
    } catch (error) {
      setExecutionActionError(getErrorMessage(error));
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
    setGitActionError(null);

    try {
      const result = await apiClient.commitGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setGitActionError(getErrorMessage(error));
    }
  }

  async function handlePullRebase(projectId: string, input: GitPullRebaseInput) {
    setGitActionError(null);

    try {
      const result = await apiClient.pullRebaseGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setGitActionError(getErrorMessage(error));
    }
  }

  async function handlePush(projectId: string, input: GitPushInput) {
    setGitActionError(null);

    try {
      const result = await apiClient.pushGit(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setGitActionError(getErrorMessage(error));
    }
  }

  async function handleCreatePullRequest(projectId: string, input: GitCreatePrInput) {
    setGitActionError(null);

    try {
      const result = await apiClient.createPullRequest(projectId, input);
      setGitCommandResult(result);
      await loadGit(projectId);
    } catch (error) {
      setGitActionError(getErrorMessage(error));
    }
  }

  const selectedProject = projects.data.find((project) => project.id === selectedProjectId) || null;
  const selectedChat = chats.data.find((chat) => chat.id === selectedChatId) || null;
  const combinedExecutionError = executionActionError || executions.error;
  const combinedGitError = gitActionError || gitStatus.error || gitDiff.error;
  const composerModeLabel = selectedChat ? 'Ask (default) or Build' : 'Ask (default)';
  const healthSummary = health.isLoading
    ? 'Loading...'
    : health.error
      ? health.error
      : health.data
        ? `${health.data.status} (db: ${health.data.database.status}, swe-af: ${health.data.swe_af.status})`
        : 'Unavailable';

  return (
    <main className="app-shell">
      <div className="app-shell__inner">
        <header className="app-shell__header">
          <div>
            <h1 className="app-shell__title">ForgeDesk Operator Console</h1>
            <p className="app-shell__lead">
              Manage local projects, chats, safe-run executions, and backend-mediated Git actions from a single orchestration page.
            </p>
          </div>

          <div className="shell-card shell-card--banner">
            <div className="shell-banner">
              <h2 className="shell-banner__title">Desktop workflow shell</h2>
              <p className="shell-banner__body">
                Follow the operator flow: <strong>Projects</strong> → <strong>Chats</strong> → <strong>Write a message</strong> → <strong>Ask</strong> or <strong>Build</strong> → <strong>Observe status/result</strong> → <strong>Executions</strong> → <strong>Git</strong>.
              </p>
              <div className="status-pill" aria-label={`Health ${healthSummary}`}>
                Health: {healthSummary}
              </div>
            </div>
          </div>
          {health.error ? <p role="alert" className="shell-alert">{health.error}</p> : null}
        </header>

        <section className="workflow-grid" aria-label="Workflow steps">
          <div className="shell-card workflow-step">
            <h2 className="workflow-step__title">1. Projects</h2>
            <p className="workflow-step__copy">Select or create a project that maps to a Compose-safe repository path.</p>
          </div>
          <div className="shell-card workflow-step">
            <h2 className="workflow-step__title">2. Chats</h2>
            <p className="workflow-step__copy">Choose the active chat, then Write a message for the current workflow step.</p>
          </div>
          <div className="shell-card workflow-step">
            <h2 className="workflow-step__title">3. Ask or Build</h2>
            <p className="workflow-step__copy">Use Ask for read-only guidance or Build to start a safe-run execution and Observe status/result.</p>
          </div>
        </section>

        <section className="context-grid" aria-label="Active workflow context">
          <div className="shell-card context-card">
            <span className="context-card__label">Selected project</span>
            <p className="context-card__value">
              {selectedProject ? selectedProject.name : 'No project selected.'}
              <span className="context-card__subtle">
                {selectedProject ? selectedProject.host_path : 'Choose a project to load chats, executions, and Git data.'}
              </span>
            </p>
          </div>
          <div className="shell-card context-card">
            <span className="context-card__label">Selected chat</span>
            <p className="context-card__value">
              {selectedChat ? selectedChat.title : 'No chat selected.'}
              <span className="context-card__subtle">
                {selectedChat ? 'Conversation timeline and composer stay scoped to this chat.' : 'Create or select a chat before sending Ask or Build requests.'}
              </span>
            </p>
          </div>
          <div className="shell-card context-card">
            <span className="context-card__label">Current composer mode</span>
            <p className="context-card__value">
              {composerModeLabel}
              <span className="context-card__subtle">Ask is the default mode. Build starts a safe_run execution.</span>
            </p>
          </div>
        </section>

        <section className="desktop-shell" aria-label="Three area desktop console shell">
          <div className="desktop-shell__column desktop-shell__column--left">
            <ProjectPanel
              projects={projects.data}
              selectedProjectId={selectedProjectId}
              isLoading={projects.isLoading}
              error={projects.error}
              onSelectProject={(projectId) => setSelectedProjectId(projectId)}
              onCreateProject={handleCreateProject}
            />

            <ChatPanel
              projectId={selectedProjectId}
              projectName={selectedProject?.name ?? null}
              chats={chats.data}
              selectedChatId={selectedChatId}
              selectedChatTitle={selectedChat?.title ?? null}
              messages={[]}
              isLoadingChats={chats.isLoading}
              isLoadingMessages={false}
              error={chatActionError || chats.error}
              onSelectChat={(chatId) => setSelectedChatId(chatId)}
              onCreateChat={handleCreateChat}
              onCreateMessage={handleCreateMessage}
              showChatManagement
              showConversation={false}
            />
          </div>

          <div className="desktop-shell__column desktop-shell__column--center">
            <div className="shell-card shell-empty">
              <h2 className="shell-empty__title">Write a message</h2>
              <p className="shell-empty__copy">
                Step 3: compose the next request in the selected chat. Ask stays read-only and Build explicitly hands work to a safe-run execution.
              </p>
            </div>
            <ChatPanel
              projectId={selectedProjectId}
              projectName={selectedProject?.name ?? null}
              chats={chats.data}
              selectedChatId={selectedChatId}
              selectedChatTitle={selectedChat?.title ?? null}
              messages={messages.data}
              isLoadingChats={false}
              isLoadingMessages={messages.isLoading}
              error={chatActionError || messages.error}
              onSelectChat={(chatId) => setSelectedChatId(chatId)}
              onCreateChat={handleCreateChat}
              onCreateMessage={handleCreateMessage}
              onAsk={handleAsk}
              showChatManagement={false}
              showConversation
            />
            {!selectedChat ? (
              <div className="shell-card shell-empty">
                <h2 className="shell-empty__title">Observe status/result</h2>
                <p className="shell-empty__copy">Select a chat to inspect the conversation timeline and review Ask or Build outcomes.</p>
              </div>
            ) : null}
          </div>

          <div className="desktop-shell__column desktop-shell__column--right">
            <div className="shell-card shell-empty">
              <h2 className="shell-empty__title">Observe status/result</h2>
              <p className="shell-empty__copy">Track execution progress in Executions and review repository changes in Git without losing the active chat context.</p>
            </div>
            <ExecutionPanel
              executions={executions.data}
              selectedExecutionId={selectedExecutionId}
              isLoading={executions.isLoading}
              error={combinedExecutionError}
              onSelectExecution={(executionId) => setSelectedExecutionId(executionId)}
              onRefreshExecution={handleRefreshExecution}
            />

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
        </section>

        <footer className="app-shell__footer">
          <small>
            Selected project: {selectedProject ? `${selectedProject.name} (${selectedProject.host_path})` : 'none'} · Selected chat: {selectedChat ? selectedChat.title : 'none'}
          </small>
        </footer>
      </div>
    </main>
  );
}
