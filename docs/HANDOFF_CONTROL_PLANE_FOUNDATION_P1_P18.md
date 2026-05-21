# Handoff Control Plane Foundation P1-P18

Data de referencia: 2026-05-18  
Repositorio: ForgeDesk  
Escopo: estado local atual do working tree, nao necessariamente o estado remoto.

## Objetivo

Este handoff registra o marco real atual do ForgeDesk depois da fundacao de Control Plane P1-P18 e das correcoes pos-auditoria de P14-P18.

O objetivo e impedir que o proximo milestone, chat ou agente trate o projeto como se ja tivesse agentes reais, execucao de codigo, Git operacional, filas, workers ou scheduler.

Resumo curto:

```text
ForgeDesk hoje e um Task Core / Control Plane.
ForgeDesk ainda nao e uma plataforma multiagente completa.
```

## Leitura Obrigatoria Para Continuidade

Antes de abrir novo milestone, ler:

- `docs/HANDOFF_CONTROL_PLANE_FOUNDATION_P1_P18.md`
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`
- `docs/TASK_CONTEXT_CONTRACT.md`
- `HANDOFF_TECNICO.md`
- codigo ativo em `backend/app/models/`, `backend/app/schemas/`, `backend/app/services/`, `backend/app/api/routes/tasks.py`
- testes em `backend/tests/`
- frontend ativo em `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, `frontend/src/app/page.tsx`, `frontend/src/components/task-core-panel.tsx`

Aviso de workspace:

- `docs/CURRENT_STATE.md` aparece como deleted no `git status` no momento deste handoff.
- `docs/PLAN_P14_P18_CONTROL_PLANE_FOUNDATION.md` nao aparece no filesystem atual.
- Este handoff nao restaura esses arquivos; ele registra o estado real observado para continuidade.

## Estado Executivo

Status atual:

```text
P1-P18: fundacao de Control Plane concluida no working tree local.
P14-P18: auditados e corrigidos nos pontos bloqueantes conhecidos.
Runtime ativo: Task Core, nao Execution Plane.
```

Ultima validacao conhecida apos as correcoes pos-auditoria:

- `python -m pytest` -> `149 passed`
- `pnpm --dir frontend test` -> `4 passed`
- `pnpm --dir frontend build` -> sucesso

Esses comandos validaram backend, testes frontend e build Next apos C1, C2 e C3. Este handoff e uma mudanca documental.

## O Que Existe Agora

### Backend

Backend ativo:

- FastAPI app shell.
- Health route.
- Project routes.
- Task routes.
- Briefing routes.
- TaskBlock routes.
- TaskExecutionPlan routes.
- GateDecision routes.
- Task Context route.
- Task Events route.

Entidades/modelos ativos:

- `Project`
- `Task`
- `Briefing`
- `TaskBlock`
- `TaskExecutionPlan`
- `GateDecision`
- `GateState`
- `TaskEvent`
- `IdempotencyRecord`

Services centrais:

- `TaskService`
- `TaskQualificationService`
- `BriefingValidationService`
- `DecompositionValidationService`
- `ExecutionStrategyValidationService`
- `TaskContextService`
- `GateDecisionFactory`
- `OmniRouteQualificationClient`

### Frontend

Frontend ativo:

- Next.js App Router.
- Tela principal em `frontend/src/app/page.tsx`.
- Painel de projetos.
- Painel Task Core.
- API client para Project, Task, Briefing, Blocks, ExecutionPlan, GateDecision, Context e Events.
- Tipos TypeScript alinhados ao backend atual.

O frontend mostra:

- projeto selecionado;
- lista de tasks;
- briefing;
- task blocks;
- execution plan;
- gate decisions;
- active gates;
- superseded gates;
- context/readiness;
- revisions;
- context snapshot hash;
- eventos da task.

A UI nao deve sugerir que existe execucao real.

## Fluxo Real Atual

Fluxo implementado:

```text
Project
  -> Task
  -> Qualification Gate
  -> Briefing
  -> Briefing Validation Gate
  -> TaskBlocks
  -> Decomposition Validation Gate
  -> TaskExecutionPlan
  -> Execution Strategy Validation Gate
  -> Context/Event visibility
```

Esse fluxo:

- registra e valida planejamento;
- cria historico de decisoes;
- mantem estado vigente de gates;
- registra eventos de mudanca;
- preserva snapshots de contexto em validadores oficiais.

Esse fluxo nao:

- executa agentes;
- executa codigo;
- altera arquivos de projeto;
- opera Git;
- cria branch, commit, push ou PR;
- agenda jobs;
- cria fila;
- dispara worker;
- faz review automatico real;
- entrega feature implementada.

## Endpoints Ativos Principais

Projetos:

- `GET /projects`
- `POST /projects`
- `GET /projects/{project_id}`

Tasks:

- `POST /projects/{project_id}/tasks`
- `GET /projects/{project_id}/tasks`
- `GET /tasks/{task_id}`

Qualification:

- `POST /tasks/{task_id}/qualify`

Briefing:

- `POST /tasks/{task_id}/briefing`
- `PUT /tasks/{task_id}/briefing`
- `GET /tasks/{task_id}/briefing`
- `POST /tasks/{task_id}/briefing/validate`

Decomposition:

- `POST /tasks/{task_id}/blocks`
- `GET /tasks/{task_id}/blocks`
- `POST /tasks/{task_id}/decomposition/validate`

Execution strategy planning:

- `POST /tasks/{task_id}/execution-plan`
- `PUT /tasks/{task_id}/execution-plan`
- `GET /tasks/{task_id}/execution-plan`
- `POST /tasks/{task_id}/execution-strategy/validate`

Gates, context and events:

- `POST /tasks/{task_id}/gate-decisions`
- `GET /tasks/{task_id}/gate-decisions`
- `GET /tasks/{task_id}/context`
- `GET /tasks/{task_id}/events`

## Migrations Atuais

Cadeia observada:

- `0001_initial_schema`
- `0002_task_briefing_gate_core`
- `0003_ready_for_briefing_status`
- `0004_task_blocks_decomposition_gate`
- `0005_task_execution_plan_strategy_gate`
- `0006_gate_decision_status`
- `0007_gate_decision_context_snapshot`
- `0008_gate_decision_context_snapshot_hash`
- `0009_gate_decision_source_metadata`
- `0010_artifact_revisions`
- `0011_gate_states`
- `0012_task_events`
- `0013_idempotency_records`

Marco P14:

- `0010_artifact_revisions` parte de `down_revision = "0009_gate_decision_source_metadata"`.
- adiciona `revision` minima em `briefings`, `task_blocks` e `task_execution_plans`.

## O Que Foi Fechado

### GateDecision Factory / P13

Estado:

- Criacao de `GateDecision` centralizada em `backend/app/services/gate_decision_factory.py`.
- `TaskService` usa a factory nos fluxos oficiais.
- `GateDecision(...)` nao deve ser criado diretamente no backend ativo fora da factory, salvo fixtures/testes controlados.

Campos atuais relevantes:

- `status`
- `superseded_at`
- `superseded_reason`
- `context_snapshot`
- `context_snapshot_hash`
- `source_type`
- `source_name`
- `source_metadata`

### P14 - Artifact Revision Groundwork

Fechado:

- `Briefing.revision`
- `TaskBlock.revision`
- `TaskExecutionPlan.revision`
- revisions nas respostas/schemas/frontend.
- revisions aparecem no contexto e na UI.
- updates sem mudanca relevante preservam revision.
- updates com mudanca relevante incrementam revision e invalidam gates dependentes.

Limite:

- nao ha historico completo de revisoes.
- `context_snapshot_hash` nao substitui versionamento completo.

### P15 - GateState Formal

Fechado:

- `GateState` existe.
- `GateState` registra estado vigente por `task_id + gate`.
- `GateState.current_decision_id` aponta para a `GateDecision` vigente.
- supersede limpa o estado vigente do gate correspondente.
- `/context` usa `GateState` como fonte preferencial.
- pre-condicoes operacionais entre gates usam `GateState`.

Regra atual:

```text
GateState = fonte vigente operacional.
GateDecision = historico/auditoria.
GateDecision.status = estado historico/invalidação, nao autorizacao unica.
```

### P16 - Audit/Event Log de Mudancas

Fechado:

- `TaskEvent` existe.
- eventos sao gravados para criacao/edicao relevante de artefatos, criacao/supersede de GateDecision e mudancas relevantes de `Task.status`.
- endpoint `GET /tasks/{task_id}/events` existe.
- frontend consome e exibe eventos.

Regra atual:

- eventos complementam `GateDecision`;
- eventos nao substituem snapshot;
- eventos nao substituem historico completo de gate.

### P17 - Idempotencia e Concurrency Basica por Task

Fechado:

- `IdempotencyRecord` existe.
- endpoints sensiveis aceitam `Idempotency-Key` opcional.
- validators usam hash semantico de contexto relevante.
- reuso da mesma key no mesmo contexto faz replay valido.
- reuso da mesma key apos mudanca relevante retorna `409`.
- idempotency record apontando para GateDecision stale/superseded nao gera replay valido.
- services usam lock transacional basico por Task via `with_for_update` onde aplicavel.

Hash semantico dos validators considera:

- `task_id`;
- operacao;
- artifact ids;
- artifact revisions;
- campos relevantes do artefato;
- gate vigente necessario ao passo, via contexto/GateState quando aplicavel.

Limite:

- isso e concorrencia basica, nao orquestracao distribuida.
- nao ha fila, worker, scheduler ou lock distribuido.

### P18 - UI/Context/Gate Visibility Minima

Fechado:

- frontend consome `/tasks/{task_id}/context`.
- frontend consome `/tasks/{task_id}/events`.
- frontend distingue gates ativos e superseded.
- frontend mostra revisions, `source_type`, `source_name`, `context_snapshot_hash` e `superseded_reason` quando disponiveis.
- readiness e exibido como informativo.
- UI nao deve tratar readiness como permissao de execucao.

## Contratos Que Nao Podem Regressar

### Readiness

`readiness` e informativo.

Nao e autorizacao operacional.

Nao permite:

- executar codigo;
- operar Git;
- iniciar agente;
- rodar worker;
- tratar task como entregue.

### GateState vs GateDecision

Nao usar `GateDecision.status == "active"` como unica fonte de autorizacao operacional quando houver `GateState`.

Uso correto:

- `GateState` define vigente.
- `GateDecision` preserva historico/auditoria.
- `/gate-decisions` retorna historico completo.
- `/context` retorna leitura consolidada atual.

### Idempotency-Key

`Idempotency-Key` so replaya quando contexto relevante e equivalente.

Se a key foi usada em contexto diferente:

```text
409 conflict
```

Nao criar silenciosamente nova decisao com a mesma key.
Nao devolver gate antigo superseded/stale.

### Artifact Revisions

Revisions atuais sao minimas:

- incrementam em mudanca relevante;
- nao incrementam em no-op;
- aparecem no contexto/UI;
- ajudam a identificar obsolescencia de GateDecision.

Nao assumir que ja existe historico completo de artifact versions.

### Eventos

Eventos sao trilha operacional.

Nao usar eventos como:

- fonte unica de estado vigente;
- substituto de GateDecision;
- substituto de snapshot;
- fila de execucao.

## O Que Ainda Nao Existe

Nao existe:

- agentes reais;
- runtime de execucao;
- execucao coordenada;
- execução de codigo;
- Git operacional;
- commit/push/branch/PR;
- filas;
- workers;
- scheduler;
- review automatico real;
- delivery;
- memoria vetorial;
- autenticacao/autorizacao completa;
- RiskValidationService formal;
- briefing automatico por IA;
- decomposer agent real;
- planner agent real;
- executor agent real;
- approval gate operacional de execucao;
- `ready_for_execution` real com autoridade para executar.

Qualquer proximo milestone deve respeitar isso.

## Arquivos Criticos Do Estado Atual

Backend:

- `backend/app/api/routes/tasks.py`
- `backend/app/models/briefing.py`
- `backend/app/models/gate_decision.py`
- `backend/app/models/gate_state.py`
- `backend/app/models/idempotency_record.py`
- `backend/app/models/task.py`
- `backend/app/models/task_block.py`
- `backend/app/models/task_event.py`
- `backend/app/models/task_execution_plan.py`
- `backend/app/schemas/task.py`
- `backend/app/services/task_service.py`
- `backend/app/services/task_context_service.py`
- `backend/app/services/gate_decision_factory.py`
- `backend/app/services/briefing_validation_service.py`
- `backend/app/services/decomposition_validation_service.py`
- `backend/app/services/execution_strategy_validation_service.py`
- `backend/app/services/task_qualification_service.py`
- `backend/app/services/qualification_provider.py`

Migrations:

- `backend/app/db/migrations/versions/0010_artifact_revisions.py`
- `backend/app/db/migrations/versions/0011_gate_states.py`
- `backend/app/db/migrations/versions/0012_task_events.py`
- `backend/app/db/migrations/versions/0013_idempotency_records.py`

Frontend:

- `frontend/src/lib/types.ts`
- `frontend/src/lib/api.ts`
- `frontend/src/app/page.tsx`
- `frontend/src/components/task-core-panel.tsx`
- `frontend/tests/all.test.cjs`

Tests:

- `backend/tests/integration/test_task_core_api.py`
- `backend/tests/unit/test_gate_decision_factory.py`
- `backend/tests/unit/test_task_context_snapshot_hash.py`
- `backend/tests/unit/test_qualification_provider.py`

## Riscos Atuais

Riscos tecnicos:

- worktree esta sujo e contem muitos arquivos modificados/untracked/deleted;
- `docs/CURRENT_STATE.md` aparece deletado no estado local;
- docs antigos ainda podem descrever alvo futuro como se fosse runtime ativo;
- testes backend usam bastante fixture in-memory, que nao cobre todas as diferencas de PostgreSQL real;
- nao ha autenticacao;
- nao ha policy operacional para execucao futura;
- nao ha Risk Gate formal;
- `Task.status` ainda fica em `briefing_ready` mesmo apos decomposition/strategy gates; GateState carrega a distincao vigente.

Riscos de produto:

- confundir TaskExecutionPlan com execucao;
- confundir Execution Strategy Gate com autorizacao de executar;
- reativar `legacy/` como atalho;
- introduzir agentes antes de fechar estado/approval/review;
- tratar UI como fonte de autoridade;
- tratar readiness como permissao.

## Regras Para O Proximo Milestone

Nao fazer:

- nao implementar agentes reais;
- nao implementar execucao de codigo;
- nao implementar Git operacional;
- nao implementar filas/workers/scheduler;
- nao reativar `legacy/`;
- nao usar readiness como autorizacao;
- nao usar GateDecision historico como unico estado vigente;
- nao expandir para multiagente antes de fechar lifecycle/policy.

Fazer:

- manter mudancas pequenas, verificaveis e reversiveis;
- preservar testes verdes;
- atualizar docs quando contrato mudar;
- adicionar tests antes/depois para todo ajuste de estado/gate;
- continuar tratando ForgeDesk como Control Plane.

## Proximo Milestone Recomendado

Recomendacao:

```text
P19 - Lifecycle Hardening / Planning State Contract
```

Objetivo:

Fechar as ambiguidades restantes do ciclo de vida de planejamento sem implementar execucao.

Escopo sugerido:

1. Decidir se `Task.status` deve continuar em `briefing_ready` depois de decomposition/strategy ou se deve introduzir estados formais como `decomposition_ready` e `strategy_ready`.
2. Garantir que services, context, UI e docs concordem sobre o estado atual de planejamento.
3. Revisar gates manuais restantes, especialmente `qualification + continue`, para evitar bypass sem provider/service oficial.
4. Formalizar o papel do `risk` gate: manter manual restrito ou criar `RiskValidationService` minimo.
5. Revalidar migrations/constraints para proteger bypasses que hoje dependem apenas de service.
6. Manter `ready_for_execution` fora de escopo ate existir approval/policy de execucao.

Critério de aceite sugerido:

- nenhuma transicao de planejamento depende de inferencia ambigua;
- context/readiness/service/UI concordam;
- GateState segue fonte vigente;
- GateDecision segue historico;
- manual gate bypass protegido;
- `python -m pytest`, `pnpm --dir frontend test` e `pnpm --dir frontend build` verdes.

## Marco Final

O ForgeDesk esta pronto para abrir um novo milestone de hardening do Control Plane.

Ele ainda nao esta pronto para abrir milestone de Execution Plane.

Regra final para continuidade:

```text
Antes de agentes, fechar lifecycle.
Antes de execucao, fechar authority.
Antes de Git, fechar approval e auditoria operacional.
```
