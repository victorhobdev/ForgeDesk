import React, { useState } from 'react';

import type {
  Briefing,
  BriefingStatus,
  CreateBriefingInput,
  CreateGateDecisionInput,
  CreateTaskBlockInput,
  CreateTaskExecutionPlanInput,
  CreateTaskInput,
  GateDecision,
  GateDecisionValue,
  GateName,
  GuidedDeliveryFlow,
  GuidedDeliveryFlowAction,
  GovernedDeliveryLineage,
  Project,
  Task,
  TaskBlock,
  TaskContext,
  TaskEvent,
  TaskExecutionPlan,
  TaskExecutionPlanStatus,
} from '@/lib/types';

const briefingStatuses: BriefingStatus[] = ['draft', 'ready', 'approved', 'needs_revision'];
const executionPlanStatuses: TaskExecutionPlanStatus[] = ['draft', 'ready', 'needs_revision', 'blocked'];
const manualGates: GateName[] = ['qualification', 'briefing', 'risk'];
const contextGateNames: GateName[] = ['qualification', 'briefing', 'risk', 'decomposition', 'execution_strategy'];
const gateDecisionValues: GateDecisionValue[] = ['continue', 'ask_user', 'needs_human', 'blocked'];

export interface TaskCorePanelProps {
  project: Project | null;
  tasks: Task[];
  selectedTaskId: string | null;
  isLoading: boolean;
  error: string | null;
  onSelectTask: (taskId: string) => void;
  onCreateTask: (input: CreateTaskInput) => Promise<void>;
}

export function TaskCorePanel({
  project,
  tasks,
  selectedTaskId,
  isLoading,
  error,
  onSelectTask,
  onCreateTask,
}: TaskCorePanelProps) {
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [originalRequest, setOriginalRequest] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      await onCreateTask({ title, original_request: originalRequest });
      setTitle('');
      setOriginalRequest('');
      setShowForm(false);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="panel" aria-labelledby="task-core-heading">
      <div className="panel__header">
        <h2 id="task-core-heading" className="panel__title">Task Core</h2>
        <button
          type="button"
          className="panel__add-btn"
          onClick={() => setShowForm(!showForm)}
          aria-label="Add task"
          disabled={!project}
        >
          {showForm ? '-' : '+'}
        </button>
      </div>

      <p className="loading-text">Task Core ativo. Runtime Alpha e delivery local governado estão em modo controlado.</p>

      {!project ? <p className="loading-text">Select a project to create tasks.</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      {showForm && project ? (
        <form onSubmit={handleSubmit} className="inline-form">
          <input
            className="inline-form__input"
            aria-label="Task title"
            placeholder="Task title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            required
          />
          <textarea
            className="inline-form__input"
            aria-label="Original request"
            placeholder="Original request"
            value={originalRequest}
            onChange={(event) => setOriginalRequest(event.target.value)}
            rows={4}
            required
          />
          <button type="submit" className="inline-form__submit" disabled={isSubmitting}>
            {isSubmitting ? 'Creating...' : 'Create task'}
          </button>
        </form>
      ) : null}

      {isLoading ? <p className="loading-text">Loading...</p> : null}

      <ul className="item-list">
        {tasks.map((task) => (
          <li key={task.id}>
            <button
              type="button"
              onClick={() => onSelectTask(task.id)}
              aria-pressed={selectedTaskId === task.id}
              className={`item-btn${selectedTaskId === task.id ? ' item-btn--selected' : ''}`}
            >
              <span>
                <span className="item-btn__text">{task.title}</span>
                <span className="item-btn__sub">{task.status}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>

      {!isLoading && project && tasks.length === 0 ? <p className="loading-text">No tasks yet.</p> : null}
    </div>
  );
}

export interface TaskDetailPanelProps {
  task: Task | null;
  briefing: Briefing | null;
  taskBlocks: TaskBlock[];
  executionPlan: TaskExecutionPlan | null;
  gateDecisions: GateDecision[];
  taskContext: TaskContext | null;
  taskEvents: TaskEvent[];
  governedDeliveryLineage: GovernedDeliveryLineage | null;
  guidedDeliveryFlow: GuidedDeliveryFlow | null;
  isBriefingLoading: boolean;
  isTaskBlocksLoading: boolean;
  isExecutionPlanLoading: boolean;
  isGateDecisionsLoading: boolean;
  isTaskContextLoading: boolean;
  isTaskEventsLoading: boolean;
  isGovernedDeliveryLineageLoading: boolean;
  isGuidedDeliveryFlowLoading: boolean;
  briefingError: string | null;
  taskBlockError: string | null;
  executionPlanError: string | null;
  gateDecisionError: string | null;
  taskContextError: string | null;
  taskEventsError: string | null;
  governedDeliveryLineageError: string | null;
  guidedDeliveryFlowError: string | null;
  onQualifyTask: () => Promise<void>;
  onCreateBriefing: (input: CreateBriefingInput) => Promise<void>;
  onUpdateBriefing: (input: CreateBriefingInput) => Promise<void>;
  onValidateBriefing: () => Promise<void>;
  onCreateTaskBlock: (input: CreateTaskBlockInput) => Promise<void>;
  onValidateDecomposition: () => Promise<void>;
  onCreateExecutionPlan: (input: CreateTaskExecutionPlanInput) => Promise<void>;
  onUpdateExecutionPlan: (input: CreateTaskExecutionPlanInput) => Promise<void>;
  onValidateExecutionStrategy: () => Promise<void>;
  onCreateGateDecision: (input: CreateGateDecisionInput) => Promise<void>;
  onRefreshGuidedDeliveryFlow: () => Promise<void>;
  onRefreshRemotePrStatus: (remotePrId: string) => Promise<void>;
}

export function TaskDetailPanel({
  task,
  briefing,
  taskBlocks,
  executionPlan,
  gateDecisions,
  taskContext,
  taskEvents,
  governedDeliveryLineage,
  guidedDeliveryFlow,
  isBriefingLoading,
  isTaskBlocksLoading,
  isExecutionPlanLoading,
  isGateDecisionsLoading,
  isTaskContextLoading,
  isTaskEventsLoading,
  isGovernedDeliveryLineageLoading,
  isGuidedDeliveryFlowLoading,
  briefingError,
  taskBlockError,
  executionPlanError,
  gateDecisionError,
  taskContextError,
  taskEventsError,
  governedDeliveryLineageError,
  guidedDeliveryFlowError,
  onQualifyTask,
  onCreateBriefing,
  onUpdateBriefing,
  onValidateBriefing,
  onCreateTaskBlock,
  onValidateDecomposition,
  onCreateExecutionPlan,
  onUpdateExecutionPlan,
  onValidateExecutionStrategy,
  onCreateGateDecision,
  onRefreshGuidedDeliveryFlow,
  onRefreshRemotePrStatus,
}: TaskDetailPanelProps) {
  const [isQualifying, setIsQualifying] = useState(false);
  const [isValidatingBriefing, setIsValidatingBriefing] = useState(false);
  const [isValidatingDecomposition, setIsValidatingDecomposition] = useState(false);
  const [isValidatingExecutionStrategy, setIsValidatingExecutionStrategy] = useState(false);

  if (!task) {
    return (
      <div className="panel" aria-labelledby="task-detail-heading">
        <div className="panel__header">
          <h2 id="task-detail-heading" className="panel__title">Task Detail</h2>
        </div>
        <p className="loading-text">Select a task to inspect the core records.</p>
      </div>
    );
  }

  return (
    <>
      <div className="panel" aria-labelledby="task-detail-heading">
        <div className="panel__header">
          <h2 id="task-detail-heading" className="panel__title">Task Detail</h2>
          <span className="status-chip">{task.status}</span>
        </div>
        <h3 className="detail-title">{task.title}</h3>
        <p className="detail-copy">{task.original_request}</p>
        <button
          type="button"
          className="inline-form__submit mt-2"
          disabled={isQualifying}
          onClick={async () => {
            setIsQualifying(true);
            try {
              await onQualifyTask();
            } finally {
              setIsQualifying(false);
            }
          }}
        >
          {isQualifying ? 'Qualifying...' : 'Qualify Task'}
        </button>
      </div>

      <TaskContextSection
        taskContext={taskContext}
        isLoading={isTaskContextLoading}
        error={taskContextError}
      />

      <BriefingSection
        briefing={briefing}
        isLoading={isBriefingLoading}
        error={briefingError}
        onCreateBriefing={onCreateBriefing}
        onUpdateBriefing={onUpdateBriefing}
        onValidateBriefing={async () => {
          setIsValidatingBriefing(true);
          try {
            await onValidateBriefing();
          } finally {
            setIsValidatingBriefing(false);
          }
        }}
        isValidatingBriefing={isValidatingBriefing}
      />

      <TaskBlockSection
        task={task}
        taskBlocks={taskBlocks}
        isLoading={isTaskBlocksLoading}
        error={taskBlockError}
        onCreateTaskBlock={onCreateTaskBlock}
        onValidateDecomposition={async () => {
          setIsValidatingDecomposition(true);
          try {
            await onValidateDecomposition();
          } finally {
            setIsValidatingDecomposition(false);
          }
        }}
        isValidatingDecomposition={isValidatingDecomposition}
      />

      <ExecutionStrategySection
        task={task}
        executionPlan={executionPlan}
        taskContext={taskContext}
        isLoading={isExecutionPlanLoading}
        error={executionPlanError}
        onCreateExecutionPlan={onCreateExecutionPlan}
        onUpdateExecutionPlan={onUpdateExecutionPlan}
        onValidateExecutionStrategy={async () => {
          setIsValidatingExecutionStrategy(true);
          try {
            await onValidateExecutionStrategy();
          } finally {
            setIsValidatingExecutionStrategy(false);
          }
        }}
        isValidatingExecutionStrategy={isValidatingExecutionStrategy}
      />

      <GateDecisionSection
        gateDecisions={gateDecisions}
        isLoading={isGateDecisionsLoading}
        error={gateDecisionError}
        onCreateGateDecision={onCreateGateDecision}
      />

      <TaskEventSection
        taskEvents={taskEvents}
        isLoading={isTaskEventsLoading}
        error={taskEventsError}
      />

      <GovernedDeliveryLineageSection
        lineage={governedDeliveryLineage}
        isLoading={isGovernedDeliveryLineageLoading}
        error={governedDeliveryLineageError}
      />

      <GuidedDeliveryFlowSection
        flow={guidedDeliveryFlow}
        isLoading={isGuidedDeliveryFlowLoading}
        error={guidedDeliveryFlowError}
        onRefreshFlow={onRefreshGuidedDeliveryFlow}
        onRefreshRemotePrStatus={onRefreshRemotePrStatus}
      />
    </>
  );
}

function TaskContextSection({
  taskContext,
  isLoading,
  error,
}: {
  taskContext: TaskContext | null;
  isLoading: boolean;
  error: string | null;
}) {
  const readiness = taskContext?.readiness;
  const executionReadiness = taskContext?.execution_readiness;
  const taskBlockRevisions = taskContext?.task_blocks
    .map((block) => `${block.title || 'Untitled block'} r${block.revision}`)
    .join(', ');

  return (
    <div className="panel" aria-labelledby="task-context-heading">
      <div className="panel__header">
        <h2 id="task-context-heading" className="panel__title">Task Context</h2>
        <span className="status-chip">read model</span>
      </div>

      <p className="loading-text">Readiness is a read-only signal, not permission to execute destructive work.</p>
      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      {readiness ? (
        <div className="field-list">
          <ReadOnlyField label="Context Readiness: briefing exists" value={formatBoolean(readiness.has_briefing)} />
          <ReadOnlyField
            label="Context Readiness: briefing continue"
            value={formatBoolean(readiness.has_active_briefing_continue)}
          />
          <ReadOnlyField label="Context Readiness: task blocks exist" value={formatBoolean(readiness.has_task_blocks)} />
          <ReadOnlyField
            label="Context Readiness: decomposition continue"
            value={formatBoolean(readiness.has_active_decomposition_continue)}
          />
          <ReadOnlyField
            label="Context Readiness: execution plan exists"
            value={formatBoolean(readiness.has_execution_plan)}
          />
          <ReadOnlyField
            label="Context Readiness: strategy continue"
            value={formatBoolean(readiness.has_active_execution_strategy_continue)}
          />
          <ReadOnlyField
            label="Briefing revision"
            value={taskContext?.briefing ? `r${taskContext.briefing.revision}` : '-'}
          />
          <ReadOnlyField label="TaskBlock revisions" value={taskBlockRevisions || '-'} />
          <ReadOnlyField
            label="ExecutionPlan revision"
            value={taskContext?.execution_plan ? `r${taskContext.execution_plan.revision}` : '-'}
          />
        </div>
      ) : null}

      {executionReadiness ? (
        <div className="field-list mt-2">
          <ReadOnlyField
            label="Execution readiness: candidate"
            value={formatBoolean(executionReadiness.is_candidate)}
          />
          <ReadOnlyField
            label="Execution readiness: required gates"
            value={formatBoolean(executionReadiness.has_required_gates)}
          />
          <ReadOnlyField
            label="Execution readiness: human approval"
            value={formatBoolean(executionReadiness.requires_human_approval)}
          />
          <ReadOnlyField
            label="Execution readiness: policy clearance"
            value={formatBoolean(executionReadiness.has_policy_clearance)}
          />
          <ReadOnlyField
            label="Execution readiness: missing"
            value={executionReadiness.missing_requirements.join(', ') || '-'}
          />
          <ReadOnlyField
            label="Execution readiness: blockers"
            value={executionReadiness.blocking_reasons.join(', ') || '-'}
          />
        </div>
      ) : null}

      <h3 className="detail-title mt-2">Active Gates</h3>
      <ul className="item-list item-list--spaced">
        {contextGateNames.map((gate) => {
          const activeGate = taskContext?.active_gates[gate] ?? null;
          const supersededCount = taskContext?.superseded_gates_summary[gate] ?? 0;

          return (
            <li key={gate} className={`decision-item${activeGate ? ' decision-item--active' : ''}`}>
              <span className="status-chip">{gate}</span>
              {activeGate ? (
                <>
                  <strong>{activeGate.decision}</strong>
                  <span className="item-btn__sub">active gate decision</span>
                  <span className="item-btn__sub">
                    Source: {activeGate.source_type}{activeGate.source_name ? ` / ${activeGate.source_name}` : ''}
                  </span>
                  {activeGate.context_snapshot_hash ? (
                    <span className="item-btn__sub">Snapshot hash: {activeGate.context_snapshot_hash}</span>
                  ) : null}
                </>
              ) : (
                <span>No active gate</span>
              )}
              <span className="item-btn__sub">Superseded gates: {supersededCount}</span>
            </li>
          );
        })}
      </ul>

      {!taskContext && !isLoading ? <p className="loading-text">No context loaded.</p> : null}
    </div>
  );
}

function BriefingSection({
  briefing,
  isLoading,
  error,
  onCreateBriefing,
  onUpdateBriefing,
  onValidateBriefing,
  isValidatingBriefing,
}: {
  briefing: Briefing | null;
  isLoading: boolean;
  error: string | null;
  onCreateBriefing: (input: CreateBriefingInput) => Promise<void>;
  onUpdateBriefing: (input: CreateBriefingInput) => Promise<void>;
  onValidateBriefing: () => Promise<void>;
  isValidatingBriefing: boolean;
}) {
  const [form, setForm] = useState<CreateBriefingInput>({
    objective: '',
    included_scope: '',
    excluded_scope: '',
    affected_users: '',
    expected_flow: '',
    rules_and_exceptions: '',
    integrations: '',
    acceptance_criteria: '',
    open_questions: '',
    assumptions: '',
    risks: '',
    status: 'draft',
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  function formFromBriefing(value: Briefing): CreateBriefingInput {
    return {
      objective: value.objective,
      included_scope: value.included_scope,
      excluded_scope: value.excluded_scope,
      affected_users: value.affected_users,
      expected_flow: value.expected_flow,
      rules_and_exceptions: value.rules_and_exceptions,
      integrations: value.integrations,
      acceptance_criteria: value.acceptance_criteria,
      open_questions: value.open_questions,
      assumptions: value.assumptions,
      risks: value.risks,
      status: value.status,
    };
  }

  function updateField<K extends keyof CreateBriefingInput>(field: K, value: CreateBriefingInput[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      if (briefing) {
        await onUpdateBriefing(form);
        setIsEditing(false);
      } else {
        await onCreateBriefing(form);
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleEdit() {
    if (!briefing) return;
    setForm(formFromBriefing(briefing));
    setIsEditing(true);
  }

  return (
    <div className="panel" aria-labelledby="briefing-heading">
      <div className="panel__header">
        <h2 id="briefing-heading" className="panel__title">Briefing</h2>
        {briefing ? <span className="status-chip">{briefing.status}</span> : null}
      </div>

      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      {briefing && !isEditing ? (
        <div className="field-list">
          <ReadOnlyField label="Objective" value={briefing.objective} />
          <ReadOnlyField label="Included scope" value={briefing.included_scope} />
          <ReadOnlyField label="Excluded scope" value={briefing.excluded_scope} />
          <ReadOnlyField label="Acceptance criteria" value={briefing.acceptance_criteria} />
          <ReadOnlyField label="Open questions" value={briefing.open_questions} />
          <ReadOnlyField label="Risks" value={briefing.risks} />
          <button type="button" className="inline-form__submit" onClick={handleEdit}>
            Edit briefing
          </button>
          <button
            type="button"
            className="inline-form__submit"
            disabled={isValidatingBriefing}
            onClick={onValidateBriefing}
          >
            {isValidatingBriefing ? 'Validating...' : 'Validate Briefing'}
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="inline-form">
          <BriefingTextarea label="Objective" value={form.objective} onChange={(value) => updateField('objective', value)} />
          <BriefingTextarea label="Included scope" value={form.included_scope} onChange={(value) => updateField('included_scope', value)} />
          <BriefingTextarea label="Excluded scope" value={form.excluded_scope} onChange={(value) => updateField('excluded_scope', value)} />
          <BriefingTextarea label="Affected users" value={form.affected_users} onChange={(value) => updateField('affected_users', value)} />
          <BriefingTextarea label="Expected flow" value={form.expected_flow} onChange={(value) => updateField('expected_flow', value)} />
          <BriefingTextarea label="Rules and exceptions" value={form.rules_and_exceptions} onChange={(value) => updateField('rules_and_exceptions', value)} />
          <BriefingTextarea label="Integrations" value={form.integrations} onChange={(value) => updateField('integrations', value)} />
          <BriefingTextarea label="Acceptance criteria" value={form.acceptance_criteria} onChange={(value) => updateField('acceptance_criteria', value)} />
          <BriefingTextarea label="Open questions" value={form.open_questions} onChange={(value) => updateField('open_questions', value)} />
          <BriefingTextarea label="Assumptions" value={form.assumptions} onChange={(value) => updateField('assumptions', value)} />
          <BriefingTextarea label="Risks" value={form.risks} onChange={(value) => updateField('risks', value)} />
          <label className="inline-form__label">
            Status
            <select
              className="inline-form__input"
              value={form.status}
              onChange={(event) => updateField('status', event.target.value as BriefingStatus)}
            >
              {briefingStatuses.map((status) => (
                <option key={status} value={status}>{status}</option>
              ))}
            </select>
          </label>
          <button type="submit" className="inline-form__submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving...' : briefing ? 'Update briefing' : 'Save briefing'}
          </button>
          {!briefing ? (
            <button
              type="button"
              className="inline-form__submit"
              disabled={isValidatingBriefing}
              onClick={onValidateBriefing}
            >
              {isValidatingBriefing ? 'Validating...' : 'Validate Briefing'}
            </button>
          ) : null}
          {briefing ? (
            <button type="button" className="inline-form__submit" onClick={() => setIsEditing(false)}>
              Cancel edit
            </button>
          ) : null}
        </form>
      )}
    </div>
  );
}

function TaskBlockSection({
  task,
  taskBlocks,
  isLoading,
  error,
  onCreateTaskBlock,
  onValidateDecomposition,
  isValidatingDecomposition,
}: {
  task: Task;
  taskBlocks: TaskBlock[];
  isLoading: boolean;
  error: string | null;
  onCreateTaskBlock: (input: CreateTaskBlockInput) => Promise<void>;
  onValidateDecomposition: () => Promise<void>;
  isValidatingDecomposition: boolean;
}) {
  const [form, setForm] = useState<CreateTaskBlockInput>({
    title: '',
    description: '',
    area: '',
    order_index: 0,
    depends_on: '',
    acceptance_criteria: '',
    status: 'planned',
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const canPlanBlocks = task.status === 'briefing_ready';

  function updateField<K extends keyof CreateTaskBlockInput>(field: K, value: CreateTaskBlockInput[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      await onCreateTaskBlock(form);
      setForm({
        title: '',
        description: '',
        area: '',
        order_index: 0,
        depends_on: '',
        acceptance_criteria: '',
        status: 'planned',
      });
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="panel" aria-labelledby="decomposition-heading">
      <div className="panel__header">
        <h2 id="decomposition-heading" className="panel__title">Task Blocks</h2>
        <span className="status-chip">planning</span>
      </div>

      <p className="loading-text">TaskBlocks are planning artifacts only. They do not execute agents.</p>
      {!canPlanBlocks ? (
        <p className="loading-text">Validate the briefing before adding internal planning blocks.</p>
      ) : null}
      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}
      <p className="loading-text">
        Superseded gates are historical records. Snapshot hash is an audit reference, not a formal revision.
      </p>

      <form onSubmit={handleSubmit} className="inline-form">
        <input
          className="inline-form__input"
          aria-label="Block title"
          placeholder="Block title"
          value={form.title}
          onChange={(event) => updateField('title', event.target.value)}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <BriefingTextarea
          label="Description"
          value={form.description}
          onChange={(value) => updateField('description', value)}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <input
          className="inline-form__input"
          aria-label="Area"
          placeholder="Area"
          value={form.area}
          onChange={(event) => updateField('area', event.target.value)}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <input
          className="inline-form__input"
          aria-label="Order index"
          type="number"
          value={form.order_index}
          onChange={(event) => updateField('order_index', Number(event.target.value))}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <BriefingTextarea
          label="Depends on"
          value={form.depends_on}
          onChange={(value) => updateField('depends_on', value)}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <BriefingTextarea
          label="Acceptance criteria"
          value={form.acceptance_criteria}
          onChange={(value) => updateField('acceptance_criteria', value)}
          disabled={!canPlanBlocks || isSubmitting}
        />
        <label className="inline-form__label">
          Status
          <select
            className="inline-form__input"
            value={form.status}
            onChange={(event) => updateField('status', event.target.value as CreateTaskBlockInput['status'])}
            disabled={!canPlanBlocks || isSubmitting}
          >
            <option value="planned">planned</option>
            <option value="blocked">blocked</option>
            <option value="skipped">skipped</option>
          </select>
        </label>
        <button type="submit" className="inline-form__submit" disabled={!canPlanBlocks || isSubmitting}>
          {isSubmitting ? 'Saving...' : 'Save planning block'}
        </button>
      </form>

      <button
        type="button"
        className="inline-form__submit"
        disabled={!canPlanBlocks || isValidatingDecomposition}
        onClick={onValidateDecomposition}
      >
        {isValidatingDecomposition ? 'Validating...' : 'Validate Decomposition'}
      </button>

      <ul className="item-list item-list--spaced">
        {taskBlocks.map((block) => (
          <li key={block.id} className="decision-item">
            <span className="status-chip">{block.status}</span>
            <strong>{block.title || 'Untitled planning block'}</strong>
            <span>{block.description || 'No description recorded.'}</span>
            {block.area ? <span className="item-btn__sub">Area: {block.area}</span> : null}
            <span className="item-btn__sub">Order: {block.order_index}</span>
            {block.depends_on ? <span className="item-btn__sub">Depends on: {block.depends_on}</span> : null}
            {block.acceptance_criteria ? (
              <span className="item-btn__sub">Acceptance: {block.acceptance_criteria}</span>
            ) : null}
          </li>
        ))}
      </ul>

      {taskBlocks.length === 0 ? <p className="loading-text">No internal planning blocks recorded.</p> : null}
    </div>
  );
}

function ExecutionStrategySection({
  task,
  executionPlan,
  taskContext,
  isLoading,
  error,
  onCreateExecutionPlan,
  onUpdateExecutionPlan,
  onValidateExecutionStrategy,
  isValidatingExecutionStrategy,
}: {
  task: Task;
  executionPlan: TaskExecutionPlan | null;
  taskContext: TaskContext | null;
  isLoading: boolean;
  error: string | null;
  onCreateExecutionPlan: (input: CreateTaskExecutionPlanInput) => Promise<void>;
  onUpdateExecutionPlan: (input: CreateTaskExecutionPlanInput) => Promise<void>;
  onValidateExecutionStrategy: () => Promise<void>;
  isValidatingExecutionStrategy: boolean;
}) {
  const [form, setForm] = useState<CreateTaskExecutionPlanInput>({
    strategy_summary: '',
    required_agent_roles: '',
    block_order: '',
    risk_notes: '',
    human_approval_required: false,
    status: 'draft',
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const hasDecompositionContinue = Boolean(
    taskContext?.readiness.has_active_decomposition_continue
    && taskContext?.active_gates.decomposition?.decision === 'continue',
  );
  const hasCompletePlannedBlock = (taskContext?.task_blocks ?? []).some(
    (block) => (
      block.status === 'planned'
      && Boolean(block.title.trim())
      && Boolean(block.description.trim())
      && Boolean(block.acceptance_criteria.trim())
    ),
  );
  const canPlanStrategy = task.status === 'briefing_ready' && hasDecompositionContinue && hasCompletePlannedBlock;

  function formFromExecutionPlan(value: TaskExecutionPlan): CreateTaskExecutionPlanInput {
    return {
      strategy_summary: value.strategy_summary,
      required_agent_roles: value.required_agent_roles,
      block_order: value.block_order,
      risk_notes: value.risk_notes,
      human_approval_required: value.human_approval_required,
      status: value.status,
    };
  }

  function updateField<K extends keyof CreateTaskExecutionPlanInput>(
    field: K,
    value: CreateTaskExecutionPlanInput[K],
  ) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      if (executionPlan) {
        await onUpdateExecutionPlan(form);
        setIsEditing(false);
      } else {
        await onCreateExecutionPlan(form);
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleEdit() {
    if (!executionPlan) return;
    setForm(formFromExecutionPlan(executionPlan));
    setIsEditing(true);
  }

  return (
    <div className="panel" aria-labelledby="execution-strategy-heading">
      <div className="panel__header">
        <h2 id="execution-strategy-heading" className="panel__title">Coordination Strategy</h2>
        {executionPlan ? <span className="status-chip">{executionPlan.status}</span> : <span className="status-chip">planning</span>}
      </div>

      <p className="loading-text">Planning artifact only. This does not execute agents.</p>
      {!canPlanStrategy ? (
        <p className="loading-text">Validate briefing and decomposition before saving a coordination strategy.</p>
      ) : null}
      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      {executionPlan && !isEditing ? (
        <div className="field-list">
          <ReadOnlyField label="Strategy summary" value={executionPlan.strategy_summary} />
          <ReadOnlyField label="Required future roles" value={executionPlan.required_agent_roles} />
          <ReadOnlyField label="Block order" value={executionPlan.block_order} />
          <ReadOnlyField label="Risk notes" value={executionPlan.risk_notes} />
          <ReadOnlyField
            label="Human approval required"
            value={executionPlan.human_approval_required ? 'yes' : 'no'}
          />
          <button type="button" className="inline-form__submit" disabled={!canPlanStrategy} onClick={handleEdit}>
            Edit strategy plan
          </button>
          <button
            type="button"
            className="inline-form__submit"
            disabled={!canPlanStrategy || isValidatingExecutionStrategy}
            onClick={onValidateExecutionStrategy}
          >
            {isValidatingExecutionStrategy ? 'Validating...' : 'Validate Strategy'}
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="inline-form">
          <BriefingTextarea
            label="Strategy summary"
            value={form.strategy_summary}
            onChange={(value) => updateField('strategy_summary', value)}
            disabled={!canPlanStrategy || isSubmitting}
          />
          <BriefingTextarea
            label="Required future roles"
            value={form.required_agent_roles}
            onChange={(value) => updateField('required_agent_roles', value)}
            disabled={!canPlanStrategy || isSubmitting}
          />
          <BriefingTextarea
            label="Block order"
            value={form.block_order}
            onChange={(value) => updateField('block_order', value)}
            disabled={!canPlanStrategy || isSubmitting}
          />
          <BriefingTextarea
            label="Risk notes"
            value={form.risk_notes}
            onChange={(value) => updateField('risk_notes', value)}
            disabled={!canPlanStrategy || isSubmitting}
          />
          <label className="inline-form__label inline-form__check">
            <input
              type="checkbox"
              checked={form.human_approval_required}
              onChange={(event) => updateField('human_approval_required', event.target.checked)}
              disabled={!canPlanStrategy || isSubmitting}
            />
            Human approval required
          </label>
          <label className="inline-form__label">
            Status
            <select
              className="inline-form__input"
              value={form.status}
              onChange={(event) => updateField('status', event.target.value as TaskExecutionPlanStatus)}
              disabled={!canPlanStrategy || isSubmitting}
            >
              {executionPlanStatuses.map((status) => (
                <option key={status} value={status}>{status}</option>
              ))}
            </select>
          </label>
          <button type="submit" className="inline-form__submit" disabled={!canPlanStrategy || isSubmitting}>
            {isSubmitting ? 'Saving...' : executionPlan ? 'Update strategy plan' : 'Save strategy plan'}
          </button>
          {executionPlan ? (
            <button type="button" className="inline-form__submit" onClick={() => setIsEditing(false)}>
              Cancel edit
            </button>
          ) : null}
        </form>
      )}
    </div>
  );
}

function GateDecisionSection({
  gateDecisions,
  isLoading,
  error,
  onCreateGateDecision,
}: {
  gateDecisions: GateDecision[];
  isLoading: boolean;
  error: string | null;
  onCreateGateDecision: (input: CreateGateDecisionInput) => Promise<void>;
}) {
  const [form, setForm] = useState<CreateGateDecisionInput>({
    gate: 'qualification',
    decision: 'ask_user',
    reason: '',
    questions: '',
    evidence: '',
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  function updateField<K extends keyof CreateGateDecisionInput>(field: K, value: CreateGateDecisionInput[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function updateGate(gate: GateName) {
    setForm((current) => ({
      ...current,
      gate,
      decision: (gate === 'qualification' || gate === 'risk') && current.decision === 'continue'
        ? 'ask_user'
        : current.decision,
    }));
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      await onCreateGateDecision(form);
      setForm({
        gate: 'qualification',
        decision: 'ask_user',
        reason: '',
        questions: '',
        evidence: '',
      });
    } finally {
      setIsSubmitting(false);
    }
  }

  const availableGateDecisionValues = form.gate === 'qualification' || form.gate === 'risk'
    ? gateDecisionValues.filter((decision) => decision !== 'continue')
    : gateDecisionValues;

  return (
    <div className="panel" aria-labelledby="gate-decisions-heading">
      <div className="panel__header">
        <h2 id="gate-decisions-heading" className="panel__title">Gate Decisions</h2>
      </div>

      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      <form onSubmit={handleSubmit} className="inline-form">
        <div className="inline-form__row">
          <label className="inline-form__label">
            Gate
            <select className="inline-form__input" value={form.gate} onChange={(event) => updateGate(event.target.value as GateName)}>
              {manualGates.map((gate) => (
                <option key={gate} value={gate}>{gate}</option>
              ))}
            </select>
          </label>
          <label className="inline-form__label">
            Decision
            <select className="inline-form__input" value={form.decision} onChange={(event) => updateField('decision', event.target.value as GateDecisionValue)}>
              {availableGateDecisionValues.map((decision) => (
                <option key={decision} value={decision}>{decision}</option>
              ))}
            </select>
          </label>
        </div>
        <BriefingTextarea label="Reason" value={form.reason} onChange={(value) => updateField('reason', value)} />
        <BriefingTextarea label="Questions" value={form.questions} onChange={(value) => updateField('questions', value)} />
        <BriefingTextarea label="Evidence" value={form.evidence} onChange={(value) => updateField('evidence', value)} />
        <button type="submit" className="inline-form__submit" disabled={isSubmitting}>
          {isSubmitting ? 'Recording...' : 'Record gate decision'}
        </button>
      </form>

      <ul className="item-list item-list--spaced">
        {gateDecisions.map((gateDecision) => (
          <li key={gateDecision.id} className={`decision-item decision-item--${gateDecision.status}`}>
            <div className="decision-row">
              <span className="status-chip">{gateDecision.gate}</span>
              <span className="status-chip">{gateDecision.status}</span>
            </div>
            <strong>{gateDecision.decision}</strong>
            <span>{gateDecision.reason || 'No reason recorded.'}</span>
            {gateDecision.questions ? <span className="item-btn__sub">{gateDecision.questions}</span> : null}
            {gateDecision.evidence ? <span className="item-btn__sub">{gateDecision.evidence}</span> : null}
            <span className="item-btn__sub">
              Source: {gateDecision.source_type}{gateDecision.source_name ? ` / ${gateDecision.source_name}` : ''}
            </span>
            {gateDecision.superseded_reason ? (
              <span className="item-btn__sub">Superseded reason: {gateDecision.superseded_reason}</span>
            ) : null}
            {gateDecision.context_snapshot_hash ? (
              <span className="item-btn__sub">Snapshot hash: {gateDecision.context_snapshot_hash}</span>
            ) : null}
          </li>
        ))}
      </ul>

      {gateDecisions.length === 0 ? <p className="loading-text">No gate decisions yet.</p> : null}
    </div>
  );
}

function TaskEventSection({
  taskEvents,
  isLoading,
  error,
}: {
  taskEvents: TaskEvent[];
  isLoading: boolean;
  error: string | null;
}) {
  return (
    <div className="panel" aria-labelledby="task-events-heading">
      <div className="panel__header">
        <h2 id="task-events-heading" className="panel__title">Task Events</h2>
        <span className="status-chip">audit</span>
      </div>

      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      <ul className="item-list item-list--spaced">
        {taskEvents.map((taskEvent) => (
          <li key={taskEvent.id} className="decision-item">
            <div className="decision-row">
              <span className="status-chip">{taskEvent.event_type}</span>
              {taskEvent.source_type ? <span className="status-chip">{taskEvent.source_type}</span> : null}
            </div>
            <strong>{taskEvent.message}</strong>
            <span className="item-btn__sub">Created: {formatTimestamp(taskEvent.created_at)}</span>
            {taskEvent.entity_type ? (
              <span className="item-btn__sub">
                Entity: {taskEvent.entity_type}{taskEvent.entity_id ? ` / ${taskEvent.entity_id}` : ''}
              </span>
            ) : null}
            {taskEvent.source_name ? <span className="item-btn__sub">Source name: {taskEvent.source_name}</span> : null}
            {formatMetadata(taskEvent.metadata) ? (
              <span className="item-btn__sub">Metadata: {formatMetadata(taskEvent.metadata)}</span>
            ) : null}
          </li>
        ))}
      </ul>

      {taskEvents.length === 0 && !isLoading ? <p className="loading-text">No task events yet.</p> : null}
    </div>
  );
}

function GovernedDeliveryLineageSection({
  lineage,
  isLoading,
  error,
}: {
  lineage: GovernedDeliveryLineage | null;
  isLoading: boolean;
  error: string | null;
}) {
  const countsByKind = new Map<string, number>();
  for (const node of lineage?.nodes ?? []) {
    countsByKind.set(node.kind, (countsByKind.get(node.kind) ?? 0) + 1);
  }
  const recentNodes = (lineage?.nodes ?? []).slice(-12).reverse();

  return (
    <div className="panel" aria-labelledby="governed-delivery-lineage-heading">
      <div className="panel__header">
        <h2 id="governed-delivery-lineage-heading" className="panel__title">Governed Delivery</h2>
        <span className="status-chip">read-only</span>
      </div>

      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      {lineage ? (
        <>
          <div className="field-list">
            <ReadOnlyField label="Milestone" value={lineage.milestone_name} />
            <ReadOnlyField label="Context hash" value={lineage.current_context_hash} />
            <ReadOnlyField label="Nodes" value={String(lineage.nodes.length)} />
            <ReadOnlyField label="Links" value={String(lineage.links.length)} />
            <ReadOnlyField label="Remote actions" value={formatBoolean(lineage.remote_actions_enabled)} />
            <ReadOnlyField label="Command surface allowed" value={formatBoolean(lineage.shell_allowed)} />
            <ReadOnlyField label="Release surface allowed" value={formatBoolean(lineage.deploy_allowed)} />
            <ReadOnlyField label="Counts by kind" value={formatKindCounts(countsByKind)} />
          </div>

          <ul className="item-list item-list--spaced mt-2">
            {recentNodes.map((node) => (
              <li key={`${node.kind}-${node.id}`} className="decision-item">
                <div className="decision-row">
                  <span className="status-chip">{node.kind}</span>
                  <span className="status-chip">{node.status}</span>
                  {node.effective_stale === true ? <span className="status-chip">stale</span> : null}
                </div>
                <strong>{node.summary || node.id}</strong>
                {node.context_hash ? <span className="item-btn__sub">Context: {node.context_hash}</span> : null}
                {node.parent_ids.length > 0 ? (
                  <span className="item-btn__sub">Parents: {node.parent_ids.join(', ')}</span>
                ) : null}
                {node.created_at ? <span className="item-btn__sub">Created: {formatTimestamp(node.created_at)}</span> : null}
                {formatMetadata(node.metadata) ? (
                  <span className="item-btn__sub">Metadata: {formatMetadata(node.metadata)}</span>
                ) : null}
              </li>
            ))}
          </ul>
        </>
      ) : null}

      {!lineage && !isLoading ? <p className="loading-text">No governed delivery records loaded.</p> : null}
    </div>
  );
}

function GuidedDeliveryFlowSection({
  flow,
  isLoading,
  error,
  onRefreshFlow,
  onRefreshRemotePrStatus,
}: {
  flow: GuidedDeliveryFlow | null;
  isLoading: boolean;
  error: string | null;
  onRefreshFlow: () => Promise<void>;
  onRefreshRemotePrStatus: (remotePrId: string) => Promise<void>;
}) {
  const [isRefreshingFlow, setIsRefreshingFlow] = useState(false);
  const [isRefreshingRemoteStatus, setIsRefreshingRemoteStatus] = useState(false);
  const refreshRemoteStatus = flow?.available_actions.find((action) => action.id === 'refresh_remote_pr_status');
  const remotePrId = typeof flow?.references.remote_pr_id === 'string' ? flow.references.remote_pr_id : null;
  const stages = [
    'runtime',
    'patch_proposal',
    'patch_review',
    'patch_application',
    'local_checks',
    'git_delivery',
    'remote_pr_prepare',
    'remote_validation',
    'remote_push',
    'remote_pr_creation',
    'remote_pr_status',
    'remote_pr_monitoring',
  ];
  const currentIndex = flow ? stages.indexOf(flow.current_stage) : -1;

  async function handleRefreshFlow() {
    setIsRefreshingFlow(true);
    try {
      await onRefreshFlow();
    } finally {
      setIsRefreshingFlow(false);
    }
  }

  async function handleRefreshRemoteStatus() {
    if (!remotePrId) return;
    setIsRefreshingRemoteStatus(true);
    try {
      await onRefreshRemotePrStatus(remotePrId);
    } finally {
      setIsRefreshingRemoteStatus(false);
    }
  }

  return (
    <div className="panel" aria-labelledby="guided-delivery-flow-heading">
      <div className="panel__header">
        <h2 id="guided-delivery-flow-heading" className="panel__title">Guided Delivery Flow</h2>
        <span className="status-chip">guided</span>
      </div>

      {isLoading ? <p className="loading-text">Loading...</p> : null}
      {error ? <p className="error-text">{error}</p> : null}

      <button
        type="button"
        className="inline-form__submit"
        disabled={isRefreshingFlow}
        onClick={handleRefreshFlow}
      >
        {isRefreshingFlow ? 'Refreshing...' : 'Refresh guided flow'}
      </button>

      {flow ? (
        <>
          <div className="field-list mt-2">
            <ReadOnlyField label="Current stage" value={flow.current_stage} />
            <ReadOnlyField label="Next step" value={flow.recommended_step} />
            <ReadOnlyField label="Next action" value={flow.next_action} />
            <ReadOnlyField label="Autonomous agent status" value={flow.autonomous_agent_status || '-'} />
            <ReadOnlyField label="Autonomous agent provider" value={formatUnknown(flow.autonomous_agent_provider)} />
            <ReadOnlyField label="Provider dry-run" value={flow.autonomous_agent_provider_dry_run === null ? '-' : formatBoolean(flow.autonomous_agent_provider_dry_run)} />
            <ReadOnlyField label="Provider edits applied" value={flow.autonomous_agent_provider_edits_applied === null ? '-' : formatBoolean(flow.autonomous_agent_provider_edits_applied)} />
            <ReadOnlyField label="Autonomous agent iterations" value={flow.autonomous_agent_iterations ? String(flow.autonomous_agent_iterations) : '-'} />
            <ReadOnlyField label="PatchProposal status" value={flow.patch_proposal_status || '-'} />
            <ReadOnlyField label="PatchReview status" value={flow.patch_review_status || '-'} />
            <ReadOnlyField label="PatchApplication status" value={flow.patch_application_status || '-'} />
            <ReadOnlyField label="LocalCheckRun status" value={flow.local_check_status || '-'} />
            <ReadOnlyField label="GitDelivery status" value={flow.git_delivery_status || '-'} />
            <ReadOnlyField label="RemotePullRequest status" value={flow.remote_pr_status || '-'} />
            <ReadOnlyField label="Push status" value={flow.push_status || '-'} />
            <ReadOnlyField label="PR creation status" value={flow.pr_creation_status || '-'} />
            <ReadOnlyField label="Remote PR state" value={flow.pr_remote_state || '-'} />
            <ReadOnlyField label="Remote reviews" value={flow.pr_review_status || '-'} />
            <ReadOnlyField label="Remote checks" value={flow.pr_checks_status || '-'} />
            <ReadOnlyField label="Integration enabled" value={formatBoolean(flow.merge_enabled)} />
            <ReadOnlyField label="Release enabled" value={formatBoolean(flow.deploy_enabled)} />
            <ReadOnlyField label="Command surface enabled" value={formatBoolean(flow.shell_enabled)} />
            <ReadOnlyField label="Worker/scheduler enabled" value={formatBoolean(flow.worker_scheduler_enabled)} />
          </div>

          {flow.autonomous_agent_status ? (
            <div className="field-list mt-2">
              <ReadOnlyField label="Agent plan" value={formatUnknown(flow.autonomous_agent_plan)} />
              <ReadOnlyField label="Agent final result" value={formatUnknown(flow.autonomous_agent_final_result)} />
              <ReadOnlyField label="Agent file candidates" value={formatUnknown(flow.autonomous_agent_file_candidates)} />
              <ReadOnlyField label="Agent files changed" value={formatUnknown(flow.autonomous_agent_files_changed)} />
              <ReadOnlyField label="Agent commands" value={formatUnknown(flow.autonomous_agent_command_runs)} />
              <ReadOnlyField label="Agent retry decisions" value={formatUnknown(flow.autonomous_agent_retry_decisions)} />
              <ReadOnlyField label="Provider generated edits" value={formatUnknown(flow.autonomous_agent_provider_generated_edits)} />
              <ReadOnlyField label="Provider retry decisions" value={formatUnknown(flow.autonomous_agent_provider_retry_decisions)} />
              <ReadOnlyField label="Agent review" value={formatUnknown(flow.autonomous_agent_review)} />
            </div>
          ) : null}

          <ol className="item-list item-list--spaced mt-2">
            {stages.map((stage, index) => (
              <li key={stage} className="decision-item">
                <div className="decision-row">
                  <span className="status-chip">{index < currentIndex ? 'done' : index === currentIndex ? 'current' : 'pending'}</span>
                  <strong>{stage}</strong>
                </div>
              </li>
            ))}
          </ol>

          {flow.pr_url ? (
            <div className="field-list mt-2">
              <ReadOnlyField label="PR URL" value={flow.pr_url} />
              <ReadOnlyField label="PR number" value={flow.pr_number ? String(flow.pr_number) : '-'} />
            </div>
          ) : null}

          {refreshRemoteStatus?.enabled && remotePrId ? (
            <button
              type="button"
              className="inline-form__submit mt-2"
              disabled={isRefreshingRemoteStatus}
              onClick={handleRefreshRemoteStatus}
            >
              {isRefreshingRemoteStatus ? 'Refreshing remote status...' : 'Refresh remote PR status'}
            </button>
          ) : null}

          <FlowList title="Blockers" items={flow.blockers} emptyText="No blockers reported." />
          <FlowList title="Warnings" items={flow.warnings} emptyText="No warnings reported." />
          <ActionList title="Blocked actions" actions={flow.blocked_actions.filter(isVisibleGuidedAction)} />
          <FlowRefs title="Latest artifacts" refs={flow.artifact_refs} />
          <FlowRefs title="Latest logs" refs={flow.log_refs} />
          {flow.remote_status_snapshot ? (
            <ReadOnlyField label="Remote snapshot" value={formatUnknown(flow.remote_status_snapshot)} />
          ) : null}
        </>
      ) : null}

      {!flow && !isLoading ? <p className="loading-text">No guided delivery flow loaded.</p> : null}
    </div>
  );
}

function FlowList({ title, items, emptyText }: { title: string; items: string[]; emptyText: string }) {
  return (
    <>
      <h3 className="detail-title mt-2">{title}</h3>
      {items.length > 0 ? (
        <ul className="item-list item-list--spaced">
          {items.map((item) => (
            <li key={item} className="decision-item">{item}</li>
          ))}
        </ul>
      ) : (
        <p className="loading-text">{emptyText}</p>
      )}
    </>
  );
}

function ActionList({ title, actions }: { title: string; actions: GuidedDeliveryFlowAction[] }) {
  return (
    <>
      <h3 className="detail-title mt-2">{title}</h3>
      {actions.length > 0 ? (
        <ul className="item-list item-list--spaced">
          {actions.map((action) => (
            <li key={action.id} className="decision-item">
              <div className="decision-row">
                <span className="status-chip">{action.kind}</span>
                <span className="status-chip">{action.enabled ? 'available' : 'blocked'}</span>
              </div>
              <strong>{action.label}</strong>
              <span className="item-btn__sub">Reasons: {action.blocked_reasons.join(', ') || '-'}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="loading-text">No blocked actions reported.</p>
      )}
    </>
  );
}

function isVisibleGuidedAction(action: GuidedDeliveryFlowAction): boolean {
  return !['merge_remote_pr', 'deploy', 'free_shell', 'worker_scheduler'].includes(action.id);
}

function FlowRefs({ title, refs }: { title: string; refs: Array<{ id: string; kind?: string; name?: string; level?: string; message?: string; created_at: string }> }) {
  return (
    <>
      <h3 className="detail-title mt-2">{title}</h3>
      {refs.length > 0 ? (
        <ul className="item-list item-list--spaced">
          {refs.map((ref) => (
            <li key={ref.id} className="decision-item">
              <div className="decision-row">
                {ref.kind ? <span className="status-chip">{ref.kind}</span> : null}
                {ref.level ? <span className="status-chip">{ref.level}</span> : null}
              </div>
              <strong>{ref.name || ref.message || ref.id}</strong>
              <span className="item-btn__sub">Created: {formatTimestamp(ref.created_at)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="loading-text">No records loaded.</p>
      )}
    </>
  );
}

function BriefingTextarea({
  label,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <label className="inline-form__label">
      {label}
      <textarea
        className="inline-form__input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={2}
        disabled={disabled}
      />
    </label>
  );
}

function ReadOnlyField({ label, value }: { label: string; value: string }) {
  return (
    <div className="field-list__item">
      <span className="field-list__label">{label}</span>
      <span className="field-list__value">{value || '-'}</span>
    </div>
  );
}

function formatBoolean(value: boolean): string {
  return value ? 'yes' : 'no';
}

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

function formatMetadata(value: Record<string, unknown> | null): string {
  if (!value || Object.keys(value).length === 0) {
    return '';
  }

  return JSON.stringify(value) ?? '';
}

function formatUnknown(value: unknown): string {
  if (value === null || value === undefined) {
    return '-';
  }
  if (typeof value === 'string') {
    return value;
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value);
  }
  return JSON.stringify(value) ?? '';
}

function formatKindCounts(value: Map<string, number>): string {
  if (value.size === 0) {
    return '-';
  }

  return Array.from(value.entries())
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([kind, count]) => `${kind}: ${count}`)
    .join(', ');
}
