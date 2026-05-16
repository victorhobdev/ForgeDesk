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

/* ===== Workflow step calculation ===== */
function computeActiveStep(
  selectedProject: Project | null,
  selectedChat: Chat | null,
  executions: Execution[],
): number {
  if (!selectedProject) return 0;
  if (!selectedChat) return 1;
  if (executions.length === 0) return 2;
  const latest = executions[0];
  if (!latest) return 2;
  const status = latest.status;
  if (status === 'running' || status === 'submitted' || status === 'queued' || status === 'created') return 3;
  if (status === 'completed' || status === 'succeeded') return 4;
  return 3;
}

const STEPS = ['Project', 'Chat', 'Compose', 'Execute', 'Review', 'Git'];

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

  /* Health badges */
  const dbStatus = health.data?.database.status ?? (health.isLoading ? '…' : '?');
  const sweStatus = health.data?.swe_af.status ?? (health.isLoading ? '…' : '?');
  const apiStatus = health.data ? 'ok' : (health.isLoading ? '…' : (health.error ? 'error' : '?'));

  function badgeCls(s: string) {
    if (s === 'ok') return 'badge badge--ok';
    if (s === 'error') return 'badge badge--error';
    return 'badge badge--neutral';
  }

  const activeStep = computeActiveStep(selectedProject, selectedChat, executions.data);

  return (
    <main className="app-shell">
      {/* ===== TOP BAR ===== */}
      <div className="topbar">
        <span className="topbar__brand">ForgeDesk</span>
        <span className="topbar__sep" />
        <div className="topbar__badges">
          <span className={badgeCls(dbStatus)}>DB: {dbStatus.toUpperCase()}</span>
          <span className={badgeCls(sweStatus)}>SWE-AF: {sweStatus.toUpperCase()}</span>
          <span className={badgeCls(apiStatus)}>API: {apiStatus.toUpperCase()}</span>
        </div>
        <div className="topbar__pills">
          {selectedProject ? (
            <span className="pill pill--active">{selectedProject.name}</span>
          ) : null}
          {selectedChat ? (
            <span className="pill pill--active">{selectedChat.title}</span>
          ) : null}
        </div>
        <span className="topbar__sep" />
        <div className="topbar__operator">
          <div className="topbar__avatar">OP</div>
          <span>Operator-01</span>
        </div>
      </div>

      {/* ===== SUBTITLE BAR ===== */}
      <div className="subbar">
        <h1 className="subbar__title">ForgeDesk Operator Console</h1>
        <span>Orchestrate projects, chats, safe-runs, and Git operations</span>
      </div>

      {/* ===== WORKFLOW STEPPER ===== */}
      <div className="stepper" aria-label="Workflow steps">
        {STEPS.map((step, i) => {
          const cls = i < activeStep ? 'stepper__step stepper__step--done'
            : i === activeStep ? 'stepper__step stepper__step--active'
            : 'stepper__step stepper__step--future';
          return (
            <React.Fragment key={step}>
              {i > 0 ? <span className="stepper__arrow">▸</span> : null}
              <span className={cls}>
                <span className="stepper__dot" />
                {step}
              </span>
            </React.Fragment>
          );
        })}
      </div>

      {/* ===== 3-COLUMN DESKTOP ===== */}
      <div className="desktop">
        {/* LEFT SIDEBAR */}
        <div className="col col--left">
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

        {/* CENTER: CONVERSATION + COMPOSER */}
        <div className="col col--center">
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
        </div>

        {/* RIGHT INSPECTORS */}
        <div className="col col--right">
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
      </div>
    </main>
  );
}
