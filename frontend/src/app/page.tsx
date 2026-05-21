'use client';

import { useEffect, useState } from 'react';

import { ProjectPanel } from '@/components/project-panel';
import { TaskCorePanel, TaskDetailPanel } from '@/components/task-core-panel';
import { apiClient } from '@/lib/api';
import type {
  Briefing,
  CreateBriefingInput,
  CreateGateDecisionInput,
  CreateProjectInput,
  CreateTaskBlockInput,
  CreateTaskExecutionPlanInput,
  CreateTaskInput,
  GateDecision,
  GuidedDeliveryFlow,
  GovernedDeliveryLineage,
  HealthResponse,
  Project,
  Task,
  TaskBlock,
  TaskContext,
  TaskEvent,
  TaskExecutionPlan,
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
  const [tasks, setTasks] = useState<Loadable<Task[]>>(createLoadable<Task[]>([]));
  const [briefing, setBriefing] = useState<Loadable<Briefing | null>>(createLoadable<Briefing | null>(null));
  const [taskBlocks, setTaskBlocks] = useState<Loadable<TaskBlock[]>>(createLoadable<TaskBlock[]>([]));
  const [executionPlan, setExecutionPlan] = useState<Loadable<TaskExecutionPlan | null>>(
    createLoadable<TaskExecutionPlan | null>(null),
  );
  const [gateDecisions, setGateDecisions] = useState<Loadable<GateDecision[]>>(createLoadable<GateDecision[]>([]));
  const [taskContext, setTaskContext] = useState<Loadable<TaskContext | null>>(createLoadable<TaskContext | null>(null));
  const [taskEvents, setTaskEvents] = useState<Loadable<TaskEvent[]>>(createLoadable<TaskEvent[]>([]));
  const [governedDeliveryLineage, setGovernedDeliveryLineage] = useState<Loadable<GovernedDeliveryLineage | null>>(
    createLoadable<GovernedDeliveryLineage | null>(null),
  );
  const [guidedDeliveryFlow, setGuidedDeliveryFlow] = useState<Loadable<GuidedDeliveryFlow | null>>(
    createLoadable<GuidedDeliveryFlow | null>(null),
  );
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [projectActionError, setProjectActionError] = useState<string | null>(null);
  const [taskActionError, setTaskActionError] = useState<string | null>(null);
  const [briefingActionError, setBriefingActionError] = useState<string | null>(null);
  const [taskBlockActionError, setTaskBlockActionError] = useState<string | null>(null);
  const [executionPlanActionError, setExecutionPlanActionError] = useState<string | null>(null);
  const [gateDecisionActionError, setGateDecisionActionError] = useState<string | null>(null);

  useEffect(() => {
    void loadHealth();
    void loadProjects();
  }, []);

  useEffect(() => {
    if (!selectedProjectId) {
      setTasks(createLoadable<Task[]>([]));
      setSelectedTaskId(null);
      return;
    }

    void loadTasks(selectedProjectId);
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedTaskId) {
      setBriefing(createLoadable<Briefing | null>(null));
      setTaskBlocks(createLoadable<TaskBlock[]>([]));
      setExecutionPlan(createLoadable<TaskExecutionPlan | null>(null));
      setGateDecisions(createLoadable<GateDecision[]>([]));
      setTaskContext(createLoadable<TaskContext | null>(null));
      setTaskEvents(createLoadable<TaskEvent[]>([]));
      setGovernedDeliveryLineage(createLoadable<GovernedDeliveryLineage | null>(null));
      setGuidedDeliveryFlow(createLoadable<GuidedDeliveryFlow | null>(null));
      return;
    }

    void loadBriefing(selectedTaskId);
    void loadTaskBlocks(selectedTaskId);
    void loadExecutionPlan(selectedTaskId);
    void loadGateDecisions(selectedTaskId);
    void loadTaskContext(selectedTaskId);
    void loadTaskEvents(selectedTaskId);
    void loadGovernedDeliveryLineage(selectedTaskId);
    void loadGuidedDeliveryFlow(selectedTaskId);
  }, [selectedTaskId]);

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
      setSelectedProjectId(hasSelectedProject ? selectedId : response[0]?.id ?? null);
    } catch (error) {
      setProjects({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadTasks(projectId: string, nextSelectedTaskId?: string | null) {
    setTasks((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listTasks(projectId);
      setTasks({ data: response, isLoading: false, error: null });

      const selectedId = nextSelectedTaskId ?? selectedTaskId;
      const hasSelectedTask = selectedId ? response.some((task) => task.id === selectedId) : false;
      setSelectedTaskId(hasSelectedTask ? selectedId : response[0]?.id ?? null);
    } catch (error) {
      setTasks({ data: [], isLoading: false, error: getErrorMessage(error) });
      setSelectedTaskId(null);
    }
  }

  async function loadBriefing(taskId: string) {
    setBriefing((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getBriefing(taskId);
      setBriefing({ data: response, isLoading: false, error: null });
    } catch (error) {
      const status = typeof error === 'object' && error && 'status' in error ? error.status : null;
      setBriefing({
        data: null,
        isLoading: false,
        error: status === 404 ? null : getErrorMessage(error),
      });
    }
  }

  async function loadGateDecisions(taskId: string) {
    setGateDecisions((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listGateDecisions(taskId);
      setGateDecisions({ data: response, isLoading: false, error: null });
    } catch (error) {
      setGateDecisions({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadTaskContext(taskId: string) {
    setTaskContext((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getTaskContext(taskId);
      setTaskContext({ data: response, isLoading: false, error: null });
    } catch (error) {
      setTaskContext({ data: null, isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadTaskEvents(taskId: string) {
    setTaskEvents((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listTaskEvents(taskId);
      setTaskEvents({ data: response, isLoading: false, error: null });
    } catch (error) {
      setTaskEvents({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadGovernedDeliveryLineage(taskId: string) {
    setGovernedDeliveryLineage((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getGovernedDeliveryLineage(taskId);
      setGovernedDeliveryLineage({ data: response, isLoading: false, error: null });
    } catch (error) {
      setGovernedDeliveryLineage({ data: null, isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadGuidedDeliveryFlow(taskId: string) {
    setGuidedDeliveryFlow((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getGuidedDeliveryFlow(taskId);
      setGuidedDeliveryFlow({ data: response, isLoading: false, error: null });
    } catch (error) {
      setGuidedDeliveryFlow({ data: null, isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadTaskBlocks(taskId: string) {
    setTaskBlocks((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.listTaskBlocks(taskId);
      setTaskBlocks({ data: response, isLoading: false, error: null });
    } catch (error) {
      setTaskBlocks({ data: [], isLoading: false, error: getErrorMessage(error) });
    }
  }

  async function loadExecutionPlan(taskId: string) {
    setExecutionPlan((current) => ({ ...current, isLoading: true, error: null }));

    try {
      const response = await apiClient.getExecutionPlan(taskId);
      setExecutionPlan({ data: response, isLoading: false, error: null });
    } catch (error) {
      const status = typeof error === 'object' && error && 'status' in error ? error.status : null;
      setExecutionPlan({
        data: null,
        isLoading: false,
        error: status === 404 ? null : getErrorMessage(error),
      });
    }
  }

  async function refreshTask(taskId: string) {
    const task = await apiClient.getTask(taskId);
    setTasks((current) => ({
      ...current,
      data: current.data.map((candidate) => candidate.id === task.id ? task : candidate),
    }));
  }

  async function refreshTaskVisibility(taskId: string) {
    await Promise.all([
      loadTaskContext(taskId),
      loadTaskEvents(taskId),
      loadGovernedDeliveryLineage(taskId),
      loadGuidedDeliveryFlow(taskId),
    ]);
  }

  async function handleCreateProject(input: CreateProjectInput) {
    setProjectActionError(null);

    try {
      const project = await apiClient.createProject(input);
      await loadProjects(project.id);
    } catch (error) {
      setProjectActionError(getErrorMessage(error));
    }
  }

  async function handleCreateTask(input: CreateTaskInput) {
    if (!selectedProjectId) return;
    setTaskActionError(null);

    try {
      const task = await apiClient.createTask(selectedProjectId, input);
      await loadTasks(selectedProjectId, task.id);
    } catch (error) {
      setTaskActionError(getErrorMessage(error));
    }
  }

  async function handleCreateBriefing(input: CreateBriefingInput) {
    if (!selectedTaskId) return;
    setBriefingActionError(null);

    try {
      const createdBriefing = await apiClient.createBriefing(selectedTaskId, input);
      setBriefing({ data: createdBriefing, isLoading: false, error: null });
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setBriefingActionError(getErrorMessage(error));
    }
  }

  async function handleUpdateBriefing(input: CreateBriefingInput) {
    if (!selectedTaskId) return;
    setBriefingActionError(null);

    try {
      const updatedBriefing = await apiClient.updateBriefing(selectedTaskId, input);
      setBriefing({ data: updatedBriefing, isLoading: false, error: null });
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setBriefingActionError(getErrorMessage(error));
    }
  }

  async function handleValidateBriefing() {
    if (!selectedTaskId) return;
    setGateDecisionActionError(null);

    try {
      const result = await apiClient.validateBriefing(selectedTaskId);
      setTasks((current) => ({
        ...current,
        data: current.data.map((task) => task.id === result.task.id ? result.task : task),
      }));
      await loadGateDecisions(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setGateDecisionActionError(getErrorMessage(error));
    }
  }

  async function handleCreateTaskBlock(input: CreateTaskBlockInput) {
    if (!selectedTaskId) return;
    setTaskBlockActionError(null);

    try {
      await apiClient.createTaskBlock(selectedTaskId, input);
      await loadTaskBlocks(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setTaskBlockActionError(getErrorMessage(error));
    }
  }

  async function handleValidateDecomposition() {
    if (!selectedTaskId) return;
    setGateDecisionActionError(null);

    try {
      const result = await apiClient.validateDecomposition(selectedTaskId);
      setTasks((current) => ({
        ...current,
        data: current.data.map((task) => task.id === result.task.id ? result.task : task),
      }));
      await loadGateDecisions(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setGateDecisionActionError(getErrorMessage(error));
    }
  }

  async function handleCreateExecutionPlan(input: CreateTaskExecutionPlanInput) {
    if (!selectedTaskId) return;
    setExecutionPlanActionError(null);

    try {
      const createdExecutionPlan = await apiClient.createExecutionPlan(selectedTaskId, input);
      setExecutionPlan({ data: createdExecutionPlan, isLoading: false, error: null });
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setExecutionPlanActionError(getErrorMessage(error));
    }
  }

  async function handleUpdateExecutionPlan(input: CreateTaskExecutionPlanInput) {
    if (!selectedTaskId) return;
    setExecutionPlanActionError(null);

    try {
      const updatedExecutionPlan = await apiClient.updateExecutionPlan(selectedTaskId, input);
      setExecutionPlan({ data: updatedExecutionPlan, isLoading: false, error: null });
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setExecutionPlanActionError(getErrorMessage(error));
    }
  }

  async function handleValidateExecutionStrategy() {
    if (!selectedTaskId) return;
    setGateDecisionActionError(null);

    try {
      const result = await apiClient.validateExecutionStrategy(selectedTaskId);
      setTasks((current) => ({
        ...current,
        data: current.data.map((task) => task.id === result.task.id ? result.task : task),
      }));
      await loadGateDecisions(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setGateDecisionActionError(getErrorMessage(error));
    }
  }

  async function handleCreateGateDecision(input: CreateGateDecisionInput) {
    if (!selectedTaskId) return;
    setGateDecisionActionError(null);

    try {
      await apiClient.createGateDecision(selectedTaskId, input);
      await loadGateDecisions(selectedTaskId);
      await refreshTask(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setGateDecisionActionError(getErrorMessage(error));
    }
  }

  async function handleQualifyTask() {
    if (!selectedTaskId) return;
    setGateDecisionActionError(null);

    try {
      const result = await apiClient.qualifyTask(selectedTaskId);
      setTasks((current) => ({
        ...current,
        data: current.data.map((task) => task.id === result.task.id ? result.task : task),
      }));
      await loadGateDecisions(selectedTaskId);
      await refreshTaskVisibility(selectedTaskId);
    } catch (error) {
      setGateDecisionActionError(getErrorMessage(error));
    }
  }

  async function handleRefreshGuidedDeliveryFlow() {
    if (!selectedTaskId) return;
    await loadGuidedDeliveryFlow(selectedTaskId);
  }

  async function handleRefreshRemotePrStatus(remotePrId: string) {
    if (!selectedTaskId) return;

    await apiClient.refreshRemotePullRequestStatus(remotePrId);
    await refreshTaskVisibility(selectedTaskId);
  }

  const dbStatus = health.data?.database.status ?? (health.isLoading ? '...' : '?');
  const apiStatus = health.data ? 'ok' : (health.isLoading ? '...' : (health.error ? 'error' : '?'));

  function badgeCls(status: string) {
    if (status === 'ok') return 'badge badge--ok';
    if (status === 'error') return 'badge badge--error';
    return 'badge badge--neutral';
  }

  const selectedProject = selectedProjectId
    ? projects.data.find((project) => project.id === selectedProjectId) ?? null
    : null;
  const selectedTask = selectedTaskId
    ? tasks.data.find((task) => task.id === selectedTaskId) ?? null
    : null;

  return (
    <main className="app-shell">
      <div className="topbar">
        <span className="topbar__brand">ForgeDesk</span>
        <span className="topbar__sep" />
        <div className="topbar__badges">
          <span className={badgeCls(dbStatus)}>DB: {dbStatus.toUpperCase()}</span>
          <span className={badgeCls(apiStatus)}>API: {apiStatus.toUpperCase()}</span>
        </div>
      </div>

      <div className="subbar">
        <h1 className="subbar__title">ForgeDesk Task Core</h1>
        <span>Task Core ativo. Runtime Alpha e delivery local governado estão em modo controlado.</span>
      </div>

      <div className="desktop">
        <div className="col col--left">
          <ProjectPanel
            projects={projects.data}
            selectedProjectId={selectedProjectId}
            isLoading={projects.isLoading}
            error={projectActionError || projects.error}
            onSelectProject={(projectId) => setSelectedProjectId(projectId)}
            onCreateProject={handleCreateProject}
          />
        </div>

        <div className="col col--center">
          <TaskCorePanel
            project={selectedProject}
            tasks={tasks.data}
            selectedTaskId={selectedTaskId}
            isLoading={tasks.isLoading}
            error={taskActionError || tasks.error}
            onSelectTask={(taskId) => setSelectedTaskId(taskId)}
            onCreateTask={handleCreateTask}
          />
        </div>

        <div className="col col--right">
          <TaskDetailPanel
            task={selectedTask}
            briefing={briefing.data}
            taskBlocks={taskBlocks.data}
            executionPlan={executionPlan.data}
            gateDecisions={gateDecisions.data}
            taskContext={taskContext.data}
            taskEvents={taskEvents.data}
            governedDeliveryLineage={governedDeliveryLineage.data}
            guidedDeliveryFlow={guidedDeliveryFlow.data}
            isBriefingLoading={briefing.isLoading}
            isTaskBlocksLoading={taskBlocks.isLoading}
            isExecutionPlanLoading={executionPlan.isLoading}
            isGateDecisionsLoading={gateDecisions.isLoading}
            isTaskContextLoading={taskContext.isLoading}
            isTaskEventsLoading={taskEvents.isLoading}
            isGovernedDeliveryLineageLoading={governedDeliveryLineage.isLoading}
            isGuidedDeliveryFlowLoading={guidedDeliveryFlow.isLoading}
            briefingError={briefingActionError || briefing.error}
            taskBlockError={taskBlockActionError || taskBlocks.error}
            executionPlanError={executionPlanActionError || executionPlan.error}
            gateDecisionError={gateDecisionActionError || gateDecisions.error}
            taskContextError={taskContext.error}
            taskEventsError={taskEvents.error}
            governedDeliveryLineageError={governedDeliveryLineage.error}
            guidedDeliveryFlowError={guidedDeliveryFlow.error}
            onQualifyTask={handleQualifyTask}
            onCreateBriefing={handleCreateBriefing}
            onUpdateBriefing={handleUpdateBriefing}
            onValidateBriefing={handleValidateBriefing}
            onCreateTaskBlock={handleCreateTaskBlock}
            onValidateDecomposition={handleValidateDecomposition}
            onCreateExecutionPlan={handleCreateExecutionPlan}
            onUpdateExecutionPlan={handleUpdateExecutionPlan}
            onValidateExecutionStrategy={handleValidateExecutionStrategy}
            onCreateGateDecision={handleCreateGateDecision}
            onRefreshGuidedDeliveryFlow={handleRefreshGuidedDeliveryFlow}
            onRefreshRemotePrStatus={handleRefreshRemotePrStatus}
          />
        </div>
      </div>
    </main>
  );
}
