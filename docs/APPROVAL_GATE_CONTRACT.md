# Approval Gate Contract

Status: contrato P26  
Escopo: ForgeDesk / Task Core / Control Plane / approval foundation  
Data de referencia: 2026-05-18

## Objetivo

Este documento formaliza o approval operacional futuro antes de qualquer
execucao real.

O nome canonico do gate futuro e:

```text
execution_approval
```

No P26, `execution_approval` e contrato e eligibility preview. Ele nao executa,
nao cria job, nao cria fila, nao cria worker, nao cria scheduler, nao cria
ExecutionOperation, nao opera Git, nao chama agente e nao altera arquivos.

## Pergunta Que O Gate Responde

`execution_approval` responde:

```text
A Task pode ser considerada elegivel para preparar uma operacao futura?
```

Ele nao responde:

```text
Execute agora.
```

## Separacoes Obrigatorias

Approval operacional e separado de:

- `readiness`;
- `execution_readiness`;
- `risk + continue`;
- permission preview;
- `TaskExecutionPlan.human_approval_required = false`;
- UI;
- registry de agentes;
- runtime de execucao.

Nenhum desses elementos sozinho concede approval.

## Decisoes Conceituais

Decisoes futuras do gate:

- `approved_for_planning`: pode preparar uma request/operation futura, sem executar.
- `not_eligible`: faltam gates, contexto ou artefatos vigentes.
- `needs_human`: ha decisao humana ou policy exigindo aprovacao.
- `blocked`: ha blocker de gate, risk, policy ou escopo.
- `expired`: approval futuro ficou obsoleto por mudanca de contexto.

No P26, apenas eligibility preview existe no backend. Nao ha persistencia de
approval real e nao ha endpoint HTTP de approval.

## Preconditions De Eligibility

Para ser elegivel, todos estes sinais devem ser vigentes:

- briefing gate com `continue`;
- decomposition gate com `continue`;
- execution strategy gate com `continue`;
- risk gate com `continue`;
- `execution_readiness.is_candidate = true`;
- policy preview compativel para a action class avaliada;
- nenhum gate essencial em `ask_user`, `needs_human` ou `blocked`;
- nenhum gate essencial apenas em historico `superseded`.

Gates `superseded` sao historico e invalidam eligibility quando nao ha gate
vigente equivalente. Historico de `GateDecision` nao substitui `GateState`.

## Relacao Com Policy

Permission preview continua avaliativo.

Se a policy retorna `blocked` ou `out_of_scope`, approval deve ser bloqueado.
Se a policy retorna `requires_human_approval`, approval deve exigir humano e nao
virar permissao automatica.

`allowed_for_planning` significa apenas que a classe de acao pode participar do
planejamento. Nao significa runtime operacional.

## Relacao Com Risk

`risk + continue` nao e approval de execucao.

Risk e uma precondition. Approval depende de risk vigente, mas risk vigente nao
substitui approval.

Se risk exige humano, bloqueia ou foi superseded, eligibility deve ser false.

## Relacao Com execution_readiness

`execution_readiness` e input informativo.

Approval pode consultar `execution_readiness`, mas nao pode usa-lo como
autoridade unica. Mesmo quando `execution_readiness.is_candidate = true`, a
policy, gates vigentes e approval continuam separados.

## Service Avaliativo P26

P26 adiciona um service avaliativo:

```text
ExecutionApprovalPolicyService
```

Ele retorna eligibility de planning. Ele nao persiste approval, nao cria
`GateDecision`, nao cria `TaskEvent`, nao cria `Task.status = executing`, nao
cria operation e nao chama runtime externo.

Campos materiais retornados pelo service:

- `gate = execution_approval`;
- `decision`;
- `eligible`;
- `missing_requirements`;
- `blocking_reasons`;
- `permission_decision`;
- `execution_readiness_candidate`;
- `uses_execution_readiness_as_authority = false`;
- `creates_execution = false`;
- `creates_operation = false`;
- `creates_job = false`.

## Relacao Com Operation Model

O P27 documenta o modelo futuro de request/operation em
`docs/EXECUTION_OPERATION_MODEL.md`.

Enquanto approval existir apenas como eligibility preview, request e operation
tambem permanecem conceituais. Approval nao cria operation automaticamente.

## Relacao Com Dry-Run

O P28 define dry-run em `docs/DRY_RUN_EXECUTION_PLANNER.md`.

Dry-run usa approval como input. Approval nao e substituido por dry-run, e
dry-run sem approval vigente deve retornar blocker.

## Fora De Escopo

P26 nao implementa:

- executor;
- agente;
- shell;
- Git operacional;
- approval multiusuario real;
- RBAC completo;
- endpoint de approval;
- approval persistido;
- execution request;
- execution operation;
- tentativa runtime;
- execucao automatica apos approval.

## Regra Final

```text
Approval pode tornar uma Task elegivel para preparar planejamento operacional futuro.
Approval nao executa.
Approval nao cria operation automaticamente.
Approval nao substitui policy.
Approval nao substitui gates vigentes.
Approval nao usa readiness como autoridade unica.
```
