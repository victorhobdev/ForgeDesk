# Execution Request / Operation Model

Status: Milestone D - persistencia de intencao; Runtime Alpha read-only ativo  
Escopo: ForgeDesk / Task Core / Control Plane / execution intent persistence / Runtime Alpha  
Data de referencia: 2026-05-18

## Objetivo

Este documento define como uma intencao futura de execucao e registrada para
auditoria antes de existir executor.

Milestone D cria persistencia de intencao. Ele nao cria runtime. Nao ha fila,
worker, scheduler, shell runner, Git operacional, agente executor, attempt,
result, dispatch ou job.

Atualizacao Runtime Alpha: depois do Milestone D, o projeto adicionou
`ExecutionAttempt`, `ExecutionResult`, `ExecutionLog` e `ExecutionArtifact`
apenas para diagnostico `read_only` em sandbox. Continuam fora shell, Git, fila,
worker, scheduler, deploy e qualquer acao destrutiva.

## Entidades Persistidas Em Milestone D

### ExecutionApprovalRecord

Registro historico da avaliacao de `execution_approval` feita em um contexto
especifico. O payload da avaliacao, o snapshot e o hash sao imutaveis: eles
representam o que foi avaliado naquele momento.

Ele armazena:

- `task_id`;
- `project_id`;
- `requested_action_class`;
- `decision`;
- `approval_scope = planning_only`;
- `permission_decision`;
- `permission_policy_version`;
- `context_snapshot`;
- `context_snapshot_hash`;
- `missing_requirements`;
- `blocking_reasons`;
- `validity_status`;
- `source_type`;
- `source_name`;
- `source_metadata`;
- timestamps.

O snapshot/hash representa o mesmo `TaskContext` usado para permission preview,
approval eligibility e dry-run. O hash deve ser calculado com
`calculate_context_snapshot_hash`.

Um approval salvo nao e permissao viva de execucao. Ele registra apenas que,
naquele contexto/hash, a Task foi avaliada para planejamento. Todo approval deste
milestone tem escopo `planning_only`. O `validity_status` e mutavel e pode virar
`stale`; isso nao apaga nem reescreve a avaliacao historica.

### ExecutionRequest

Registro da intencao de preparar uma execucao futura.

Ele referencia:

- `task_id`;
- `project_id`;
- `execution_approval_record_id`;
- `requested_action_class`;
- `approved_context_hash`;
- `status`;
- `validity_status`;
- origem simples (`source_type`, `source_name`, `source_metadata`);
- timestamps.

`ExecutionRequest` nao e job, nao e fila, nao altera `Task.status` e nao chama
runtime.

### ExecutionOperation

Envelope planejado e auditavel da operacao futura.

Ele referencia a `ExecutionRequest`, o `ExecutionApprovalRecord`, a Task e o
Project. Ele congela o `approved_context_hash` e pode persistir snapshot/hash do
dry-run, desde que o dry-run venha do service read-only existente.

`ExecutionOperation` nao representa tentativa, resultado, execucao, dispatch,
lock, job ou status de worker.

## Entidades Reservadas Para Runtime Futuro

### ExecutionAttempt

Tentativa futura de runtime.

Attempt so pode existir quando houver executor real, sandbox, logging, rollback,
policy enforcement e decisao explicita de abrir um milestone de runtime.
Milestone D nao cria attempt. Runtime Alpha cria attempt somente apos preflight
current/read-only e nunca para contexto stale.

### ExecutionResult

Resultado futuro de um attempt.

Result tecnico nao aprova entrega sozinho. Mesmo quando uma execucao futura
terminar, a Task ainda devera passar por review contra briefing, plano, riscos e
criterios de aceite. Milestone D nao cria result. Runtime Alpha cria result
tecnico auditavel, sem aprovar entrega nem aplicar mudanca.

## Estados Nao-Runtime Permitidos

Estados permitidos para `ExecutionRequest` e `ExecutionOperation`:

- `draft`;
- `requested`;
- `approved_for_planning`;
- `blocked`;
- `cancelled`.

Esses estados nao executam nada e nao significam que existe worker, fila ou
agendamento.

## Estados Runtime Rejeitados

Estes estados sao reservados para milestone futuro e devem ser rejeitados por
model, schema e banco enquanto nao houver runtime:

- `queued`;
- `running`;
- `completed`;
- `failed`;
- `needs_review`.

Eles tambem nao devem entrar em `Task.status`.

## Validade E Staleness

Cada approval, request e operation possui `validity_status` separado:

- `current`;
- `stale`.

Mudancas relevantes no contexto da Task tornam registros atuais stale:

- alteracao de briefing;
- alteracao de task blocks;
- alteracao de execution plan;
- supersede de gate;
- novo gate current relevante.

O backend tambem deve recalcular o hash do `TaskContext` em todo GET. Se o banco
mostrar `current`, mas o hash atual divergir do `approved_context_hash`, a
resposta deve expor `effective_stale = true`.

## Endpoints Ativos

Milestone D expõe apenas endpoints noun-only:

```http
POST /tasks/{task_id}/execution-requests
GET /tasks/{task_id}/execution-requests
GET /execution-requests/{request_id}
POST /execution-requests/{request_id}/attempts
GET /execution-attempts/{attempt_id}
```

As respostas de execution intent devem declarar explicitamente:

- `calls_runtime = false`;
- `creates_attempt = false`;
- `creates_result = false`;
- `uses_shell = false`;
- `uses_git = false`;
- `uses_agents = false`;
- `uses_queue = false`.

Nao ha endpoint `/execute`, `/run`, `/dispatch` ou equivalente.

As rotas de attempt sao noun-only e executam apenas Runtime Alpha read-only.

## Relacao Com TaskEvent

`TaskEvent` continua trilha operacional/auditoria leve.

Execution intent nao transforma `TaskEvent` em fila. Uma operation persistida
continua sendo envelope de planejamento, nao mecanismo de execucao.

## Relacao Com Task.status

`Task.status` continua macroestado da Task.

Milestone D nao adiciona `executing`, `queued`, `running`, `completed` ou
`failed` a `Task.status`.

## Relacao Com Approval

`execution_approval` continua significando elegibilidade/aprovacao para
planejamento, nao autorizacao operacional para executar agora.

`ExecutionApprovalRecord` e snapshot historico da avaliacao. Se o contexto muda,
seu `validity_status` pode virar `stale`, mas o payload/snapshot/hash da
avaliacao original nao deve ser reescrito. Ele nao pode ser usado como permissao
viva.

## Relacao Com Dry-Run

Dry-run pode ser persistido como snapshot informativo em `ExecutionOperation`.
Isso nao transforma dry-run em execucao.

Todos os passos de dry-run permanecem `will_execute = false`.

## Regra Final

```text
ExecutionApprovalRecord audita uma avaliacao em um contexto/hash.
ExecutionRequest registra intencao.
ExecutionOperation registra envelope planejado.
ExecutionAttempt e ExecutionResult existem apenas no Runtime Alpha read-only.
Approval salvo e planning_only.
Permanecer current depende do contexto continuar igual.
Milestone D nao executa nada; Runtime Alpha executa somente diagnostico seguro.
```
