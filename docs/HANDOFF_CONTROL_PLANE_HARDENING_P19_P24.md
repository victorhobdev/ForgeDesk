# Handoff Control Plane Hardening P19-P24

Data de referencia: 2026-05-18  
Repositorio: ForgeDesk  
Escopo: estado local atual do working tree, nao necessariamente o estado remoto.

## Objetivo

Este handoff registra o estado tecnico do ForgeDesk apos o fechamento de:

- P1-P18 - Control Plane Foundation;
- P19-P24 - Control Plane Hardening / Execution Readiness Preparation;
- auditoria e correcoes pos-auditoria de P19-P24.

Resumo curto:

```text
ForgeDesk hoje e Task Core / Control Plane.
ForgeDesk ainda nao possui Execution Plane real.
```

Este documento existe para impedir que proximos trabalhos tratem readiness, policy, registry ou execution strategy como execucao real.

## Estado Executivo Atual

Status atual:

```text
P1-P18: fechados como Control Plane Foundation.
P19-P24: fechados como Control Plane Hardening.
Runtime ativo: Task Core / Control Plane.
Execution Plane: inexistente.
Agentes reais: inexistentes.
Git operacional: inexistente.
Filas/workers/scheduler: inexistentes.
```

O runtime ativo registra:

- projetos;
- tasks;
- briefing;
- task blocks;
- task execution plan como planejamento;
- gate decisions como historico/auditoria;
- gate states como estado vigente de gate;
- task context como read model consolidado;
- task events como trilha operacional leve;
- idempotency records para validadores sensiveis;
- permission preview read-only;
- provider/agent registry skeleton read-only;
- health e diagnostics read-only.

O runtime ativo nao:

- executa codigo;
- altera arquivos de projeto;
- roda comandos;
- opera Git;
- cria branch, commit, push ou PR;
- inicia agente;
- cria job;
- cria fila;
- dispara worker;
- agenda scheduler;
- faz review automatico real;
- entrega feature ao usuario.

## Validacao Final Conhecida

Validacao conhecida apos P19-P24 e correcoes pos-auditoria:

```text
python -m pytest              -> 174 passed
pnpm --dir frontend test      -> 5 passed
pnpm --dir frontend build     -> sucesso
```

Observacao conhecida:

- `pytest` ainda pode emitir warning de configuracao do `pytest-asyncio` sobre `asyncio_default_fixture_loop_scope` unset.
- Esse warning nao indica falha de teste no estado atual.

## Leitura Obrigatoria Para Continuidade

Antes de iniciar o proximo milestone, ler:

- `docs/FORGEDESK_PRODUCT_SPEC.md`
- `docs/HANDOFF_CONTROL_PLANE_FOUNDATION_P1_P18.md`
- `docs/HANDOFF_CONTROL_PLANE_HARDENING_P19_P24.md`
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`
- `docs/TASK_CONTEXT_CONTRACT.md`
- `docs/CURRENT_STATE.md`
- `docs/PERMISSION_SAFETY_POLICY.md`
- `docs/PROVIDER_AGENT_REGISTRY.md`
- `docs/OPERATIONS_OBSERVABILITY.md`
- `README.md`
- codigo ativo em `backend/app/models/`
- codigo ativo em `backend/app/schemas/`
- codigo ativo em `backend/app/services/`
- rotas em `backend/app/api/routes/`
- migrations em `backend/app/db/migrations/versions/`
- testes em `backend/tests/`
- frontend em `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, `frontend/src/app/page.tsx`, `frontend/src/components/task-core-panel.tsx`
- testes frontend em `frontend/tests/`

## P19 - Lifecycle Hardening / Planning State Contract

P19 fechou a ambiguidade principal do lifecycle de planejamento sem criar execution plane.

Fechado:

- `docs/CURRENT_STATE.md` foi restaurado/atualizado como documento operacional vivo.
- `Task.status` permanece macroestado.
- Nao foram adicionados `decomposition_ready`, `strategy_ready` ou `planning_ready` persistidos.
- Granularidade fina de planejamento vem de `GateState`, `TaskContext.active_gates` e `TaskContext.readiness`.
- `GateState` e a fonte vigente operacional entre gates.
- `GateDecision` permanece historico/auditoria.
- `readiness` e `TaskContext` permanecem informativos.
- UI passou a usar `taskContext.readiness` e `taskContext.active_gates` para habilitar strategy, sem depender de historico bruto de `gateDecisions`.
- Manual `qualification + continue` foi bloqueado/restrito; o fluxo oficial e `POST /tasks/{task_id}/qualify`.

Regra atual:

```text
Task.status = macroestado
GateState = fonte vigente operacional
GateDecision = historico/auditoria
TaskContext/readiness = leitura derivada
```

## P20 - Risk Gate Formal

P20 formalizou `risk` como gate de controle/seguranca, sem transformar risco em approval de execucao.

Fechado:

- `RiskValidationService` deterministico e limitado.
- Endpoint oficial:

```http
POST /tasks/{task_id}/risk/validate
```

- `risk/validate` cria `GateDecision` via factory.
- `risk/validate` usa `source_type = internal_validator`.
- `risk/validate` usa `source_name = risk_validation_service`.
- `risk/validate` salva `context_snapshot` e `context_snapshot_hash`.
- `risk/validate` atualiza `GateState` de `risk`.
- `risk/validate` registra `TaskEvent`.
- `risk/validate` respeita `Idempotency-Key` com hash semantico de contexto.
- `risk + continue` manual foi bloqueado.

O validador considera apenas artefatos ja registrados:

- `Briefing.risks`;
- `Briefing.assumptions`;
- `TaskExecutionPlan.risk_notes`;
- `TaskExecutionPlan.human_approval_required`.

Decisoes do risk gate:

- `ask_user` quando faltam dados de risco;
- `continue` quando ha sinal de risco registrado e sem bloqueio/humano;
- `needs_human` quando ha aprovacao humana, dados sensiveis ou risco alto;
- `blocked` quando ha indicio explicito de bloqueio/inviabilidade.

Regras que nao podem regredir:

- `risk + continue` nao e approval de execucao.
- `risk + continue` nao libera Execution Plane.
- `risk + continue` nao libera Git.
- `risk + continue` nao libera agente.
- `risk + continue` nao cria worker/job.
- `risk` nao substitui briefing, decomposition ou execution strategy.

## P21 - Execution Readiness Contract

P21 criou `execution_readiness` como checklist/read model informativo para futura execucao.

Fechado:

- `TaskContext.execution_readiness` existe no payload de `/context`.
- A leitura e derivada e read-only.
- Gates `superseded` nao contam.
- `GateState`/active gates vigentes sao a base da leitura.
- `execution_readiness` nao altera `Task.status`.
- `execution_readiness` nao cria `GateDecision`.
- `execution_readiness` nao cria `TaskEvent`.
- `execution_readiness` nao executa codigo.
- `execution_readiness` nao autoriza execucao.

Campos atuais:

- `is_candidate`;
- `missing_requirements`;
- `blocking_reasons`;
- `requires_human_approval`;
- `has_required_gates`;
- `has_policy_clearance`.

Requisitos considerados:

- briefing vigente com `continue`;
- decomposition vigente com `continue`;
- execution strategy vigente com `continue`;
- risk vigente com `continue`;
- execution plan existente;
- nenhum gate vigente bloqueado, perguntando ao usuario ou exigindo humano;
- `human_approval_required = false` no execution plan.

Contrato critico:

```text
execution_readiness.is_candidate = true
```

significa apenas que a Task e candidata informativa para uma futura camada de execucao. Ainda falta approval, policy operacional e Execution Plane real.

## P22 - Permission / Safety Policy

P22 criou um esqueleto avaliativo de policy/safety para acoes futuras, sem executar nenhuma acao.

Fechado:

- documento `docs/PERMISSION_SAFETY_POLICY.md`;
- `PermissionPolicyService`;
- schemas de permission preview;
- endpoint read-only:

```http
POST /tasks/{task_id}/permission/preview
```

Classes de acao futuras reconhecidas:

- `read_only`;
- `write_project_files`;
- `run_tests`;
- `run_commands`;
- `git_branch`;
- `git_commit`;
- `git_push`;
- `deploy`.

Decisoes possiveis:

- `allowed_for_planning`;
- `requires_human_approval`;
- `blocked`;
- `out_of_scope`.

Estado atual:

- somente `read_only` retorna `allowed_for_planning`;
- isso ainda significa planejamento, nao runtime operacional;
- acoes destrutivas exigem approval/gate/service futuro;
- readiness nao concede permissao;
- `execution_readiness.is_candidate = true` nao altera a decisao da policy;
- `uses_execution_readiness_as_authority` permanece `false`.

O preview nao:

- executa comando;
- escreve arquivo;
- opera Git;
- chama agente;
- chama provider;
- cria `TaskEvent`;
- cria `GateDecision`;
- cria `GateState`;
- altera `Task.status`.

## P23 - Provider & Agent Registry Skeleton

P23 criou registry de providers e papeis de agentes futuros como catalogo/contrato, nao runtime.

Fechado:

- documento `docs/PROVIDER_AGENT_REGISTRY.md`;
- schemas de registry;
- `ProviderAgentRegistryService`;
- rotas read-only:

```http
GET /registry/providers
GET /registry/agent-roles
```

Provider registrado:

- `omniroute`;
- uso atual: apenas qualification oficial;
- retorno com booleans seguros, sem URL, API key, headers, prompt, payload bruto ou segredo.

Roles conceituais registrados:

- `control_agent`;
- `reviewer`;
- `future_execution_agent`.

Estado dos roles:

- `enabled = false`;
- `runtime_enabled = false`;
- execution role com `status = disabled`;
- `future_agent` continua apenas categoria/source futura;
- nenhum role executa nada;
- nenhum role concede permissao.

O registry nao:

- chama provider;
- chama agente;
- executa role;
- cria job;
- cria worker;
- agenda scheduler;
- opera Git;
- substitui permission policy;
- valida `TaskExecutionPlan.required_agent_roles` nesta fase.

## P24 - Observability / Operations Hardening

P24 endureceu observabilidade operacional minima do Control Plane.

Fechado:

- `/health` preserva contrato basico de status geral e banco.
- `/diagnostics` existe como endpoint read-only.
- `/diagnostics` retorna ambiente, status de banco, flags seguras de provider e capabilities runtime.
- Capabilities runtime aparecem explicitamente desabilitadas:

```json
{
  "agents_runtime": false,
  "execution_runtime": false,
  "git_runtime": false,
  "workers": false,
  "scheduler": false
}
```

Logs operacionais seguros cobertos:

- `gate_decision_created`;
- `idempotency_conflict`;
- `qualification_provider_failure`.

Sanitizacao pos-auditoria:

- falhas de banco em `/health` e `/diagnostics` retornam detalhe seguro:

```json
{
  "detail": "database_unavailable"
}
```

- nao retornar `str(exc)` bruto;
- nao expor API key;
- nao expor DSN;
- nao expor host;
- nao expor URL;
- nao expor username/password;
- nao expor headers;
- nao expor prompt;
- nao expor SQL;
- nao expor payload bruto;
- nao expor snapshots grandes.

Observability continua nao substituindo:

- `GateState`;
- `GateDecision`;
- `TaskContext`;
- `TaskEvent`;
- Permission / Safety Policy.

## Endpoints Atuais Relevantes

Health e diagnostics:

- `GET /health`
- `GET /diagnostics`

Registry:

- `GET /registry/providers`
- `GET /registry/agent-roles`

Projects:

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

Risk:

- `POST /tasks/{task_id}/risk/validate`

Permission preview:

- `POST /tasks/{task_id}/permission/preview`

Gates, context and events:

- `POST /tasks/{task_id}/gate-decisions`
- `GET /tasks/{task_id}/gate-decisions`
- `GET /tasks/{task_id}/context`
- `GET /tasks/{task_id}/events`

## Contratos Que Nao Podem Regressar

Estes contratos sao bloqueadores para qualquer milestone futuro:

- `readiness` e informativo.
- `execution_readiness` e informativo.
- `GateState` e a fonte vigente operacional.
- `GateDecision` e historico/auditoria.
- `TaskEvent` nao e fila.
- Registry nao e runtime.
- Permission policy nao executa.
- Diagnostics nao vaza segredo.
- `risk + continue` nao e execution approval.
- `TaskExecutionPlan` nao e execucao.
- Execution Strategy Gate nao e autorizacao para executar.
- `context_snapshot_hash` e auditoria, nao permissao.
- `Idempotency-Key` so replaya com hash semantico equivalente.
- UI nao e fonte de autoridade.
- Historico bruto de gates nao libera acao se o gate vigente estiver ausente/stale/superseded.

## O Que Ainda Nao Existe

Ainda nao existe:

- Execution Plane;
- agentes reais;
- execucao de codigo;
- shell runner;
- Git operacional;
- branch;
- commit;
- push;
- pull request;
- filas;
- workers;
- scheduler;
- deploy;
- review automatico real;
- delivery;
- rollback;
- sandbox real;
- approval operacional de execucao;
- auth/autorizacao completa;
- RBAC;
- secrets manager;
- memoria vetorial;
- runtime multiagente.

## Arquivos Criticos Atuais

Backend models:

- `backend/app/models/project.py`
- `backend/app/models/task.py`
- `backend/app/models/briefing.py`
- `backend/app/models/task_block.py`
- `backend/app/models/task_execution_plan.py`
- `backend/app/models/gate_decision.py`
- `backend/app/models/gate_state.py`
- `backend/app/models/task_event.py`
- `backend/app/models/idempotency_record.py`

Backend schemas:

- `backend/app/schemas/project.py`
- `backend/app/schemas/task.py`
- `backend/app/schemas/registry.py`
- `backend/app/schemas/health.py`
- `backend/app/schemas/common.py`

Backend services:

- `backend/app/services/task_service.py`
- `backend/app/services/task_context_service.py`
- `backend/app/services/task_qualification_service.py`
- `backend/app/services/qualification_provider.py`
- `backend/app/services/gate_decision_factory.py`
- `backend/app/services/briefing_validation_service.py`
- `backend/app/services/decomposition_validation_service.py`
- `backend/app/services/execution_strategy_validation_service.py`
- `backend/app/services/risk_validation_service.py`
- `backend/app/services/permission_policy_service.py`
- `backend/app/services/provider_agent_registry_service.py`
- `backend/app/services/project_service.py`
- `backend/app/services/path_service.py`

Backend routes:

- `backend/app/api/router.py`
- `backend/app/api/routes/projects.py`
- `backend/app/api/routes/tasks.py`
- `backend/app/api/routes/registry.py`
- `backend/app/api/routes/health.py`

Migrations:

- `backend/app/db/migrations/versions/0001_initial_schema.py`
- `backend/app/db/migrations/versions/0002_task_briefing_gate_core.py`
- `backend/app/db/migrations/versions/0003_ready_for_briefing_status.py`
- `backend/app/db/migrations/versions/0004_task_blocks_decomposition_gate.py`
- `backend/app/db/migrations/versions/0005_task_execution_plan_strategy_gate.py`
- `backend/app/db/migrations/versions/0006_gate_decision_status.py`
- `backend/app/db/migrations/versions/0007_gate_decision_context_snapshot.py`
- `backend/app/db/migrations/versions/0008_gate_decision_context_snapshot_hash.py`
- `backend/app/db/migrations/versions/0009_gate_decision_source_metadata.py`
- `backend/app/db/migrations/versions/0010_artifact_revisions.py`
- `backend/app/db/migrations/versions/0011_gate_states.py`
- `backend/app/db/migrations/versions/0012_task_events.py`
- `backend/app/db/migrations/versions/0013_idempotency_records.py`

Backend tests:

- `backend/tests/integration/test_task_core_api.py`
- `backend/tests/integration/test_health_api.py`
- `backend/tests/integration/test_registry_api.py`
- `backend/tests/integration/test_initial_schema.py`
- `backend/tests/integration/test_consolidation_report_readiness_alignment.py`
- `backend/tests/unit/test_backend_schemas.py`
- `backend/tests/unit/test_database_contracts.py`
- `backend/tests/unit/test_gate_decision_factory.py`
- `backend/tests/unit/test_permission_policy_service.py`
- `backend/tests/unit/test_provider_agent_registry_service.py`
- `backend/tests/unit/test_qualification_provider.py`
- `backend/tests/unit/test_task_context_snapshot_hash.py`

Frontend:

- `frontend/src/lib/types.ts`
- `frontend/src/lib/api.ts`
- `frontend/src/app/page.tsx`
- `frontend/src/components/project-panel.tsx`
- `frontend/src/components/task-core-panel.tsx`
- `frontend/tests/all.test.cjs`
- `frontend/tests/run-tests.cjs`

Docs:

- `docs/FORGEDESK_PRODUCT_SPEC.md`
- `docs/HANDOFF_CONTROL_PLANE_FOUNDATION_P1_P18.md`
- `docs/HANDOFF_CONTROL_PLANE_HARDENING_P19_P24.md`
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`
- `docs/TASK_CONTEXT_CONTRACT.md`
- `docs/CURRENT_STATE.md`
- `docs/PERMISSION_SAFETY_POLICY.md`
- `docs/PROVIDER_AGENT_REGISTRY.md`
- `docs/OPERATIONS_OBSERVABILITY.md`
- `docs/PLAN_P19_P24_CONTROL_PLANE_HARDENING.md`
- `README.md`

## Riscos Atuais

Riscos tecnicos:

- worktree esta sujo, com muitas alteracoes modificadas, deletadas e untracked;
- nao ha auth/autorizacao completa;
- nao ha approval operacional real;
- nao ha sandbox;
- nao ha secrets manager;
- nao ha policy enforcement sobre runtime porque runtime ainda nao existe;
- testes backend usam fixture in-memory em varios cenarios, nao cobrindo todas as diferencas de PostgreSQL real;
- frontend API client ainda e minimo e nao cobre todos os endpoints de P20-P24;
- docs antigos fora do conjunto central podem ainda carregar linguagem de alvo futuro.

Riscos de produto:

- confundir `readiness` com permissao;
- confundir `execution_readiness` com autorizacao;
- confundir registry com runtime;
- confundir policy preview com enforcement;
- confundir `TaskExecutionPlan` com execucao;
- confundir Execution Strategy Gate com permissao para alterar codigo;
- implementar agentes antes de fechar approval/authority;
- implementar Git antes de fechar approval e auditoria operacional;
- reativar `legacy/` como atalho;
- tratar `future_agent` como source ativa antes de runtime formal.

## Marco Final De P19-P24

P19-P24 podem ser considerados fechados se as validacoes finais continuarem verdes:

```text
python -m pytest
pnpm --dir frontend test
pnpm --dir frontend build
```

Estado final pretendido:

```text
Control Plane endurecido.
Execution readiness preparada como contrato informativo.
Authority de execucao ainda nao existe.
```

## Proximo Milestone Recomendado

Nome sugerido:

```text
Milestone C - Execution Plane Design / Approval Foundation
```

Racional:

O proximo milestone nao deve comecar executando codigo. O sistema agora sabe planejar, registrar gates, calcular readiness informativa, classificar permissoes futuras e expor registry/diagnostics. O que ainda falta antes de qualquer runtime destrutivo e fechar autoridade:

- quem pode pedir execucao;
- qual gate aprova;
- qual contexto fica congelado;
- qual operacao sera criada;
- quais permissoes cada ferramenta exige;
- como revisar antes da primeira execucao real.

Portanto, Milestone C deve focar em contrato de Execution Plane, approval, operation model e dry-run. Execucao real deve continuar fora do escopo ate esses contratos estarem testados.

## Plano Inicial Milestone C

### P25 - Execution Plane Contract

Objetivo:

- Definir o contrato formal do futuro Execution Plane antes de qualquer runtime.

Escopo:

- documentar entidades conceituais do Execution Plane;
- separar `TaskExecutionPlan` de uma futura `ExecutionRequest`/`ExecutionOperation`;
- definir estados futuros sem persistir runtime destrutivo ainda;
- definir quais inputs viriam de `TaskContext`, `execution_readiness`, policy e approval;
- documentar relacao entre Task, approval, operation e review.

Fora de escopo:

- executar codigo;
- criar shell runner;
- operar Git;
- criar agente executor;
- criar fila/worker/scheduler;
- escrever arquivos.

Criterios de aceite:

- contrato documentado;
- nenhum endpoint executa nada;
- `TaskExecutionPlan` continua planejamento;
- readiness continua informativa;
- tests documentais/estaticos garantem que nao surgiu runtime destrutivo.

Testes esperados:

- docs citam explicitamente que Execution Plane ainda e contrato;
- schemas, se criados, rejeitam estados de runtime ativo como permissao automatica;
- static checks contra `subprocess`, Git write e worker runtime continuam verdes;
- `python -m pytest`, frontend test/build se frontend for alterado.

Riscos:

- introduzir nomes como `ready_for_execution` com autoridade real cedo demais;
- criar modelo que pareca runtime;
- deixar approval implícito.

### P26 - Approval Gate Formal

Objetivo:

- Formalizar um gate de approval operacional para execucao futura, sem executar.

Escopo:

- definir `approval` ou `execution_approval` como gate/contrato;
- decidir pre-condicoes: briefing, decomposition, execution strategy, risk, execution_readiness e policy preview;
- definir decisoes possiveis: `approved`, `needs_human`, `blocked`, `expired` ou equivalente;
- registrar que approval nao dispara runtime por si so;
- criar docs e possivelmente schemas/service avaliativo sem side effect destrutivo.

Fora de escopo:

- executor;
- agente;
- shell;
- Git;
- aprovacao multiusuario real;
- RBAC completo.

Criterios de aceite:

- approval e separado de readiness;
- `risk + continue` continua nao sendo approval;
- policy preview continua nao sendo approval;
- approval nao cria job nem execucao real;
- gates superseded invalidam eligibility de approval.

Testes esperados:

- approval false quando falta gate essencial;
- approval nao conta gates superseded;
- approval nao altera arquivos;
- approval nao chama Git/shell/provider runtime;
- backend tests passam.

Riscos:

- transformar approval em botao de executar;
- duplicar semantica de `execution_readiness`;
- confundir approval humano futuro com auth real.

### P27 - Execution Request / Operation Model

Objetivo:

- Modelar uma futura requisicao/operacao de execucao como artefato auditavel, ainda sem runtime.

Escopo:

- definir diferenca entre request, operation, attempt e result;
- definir campos seguros: task_id, approved_context_hash, requested_action_class, policy_decision, status inicial;
- definir estados nao destrutivos como `draft`, `requested`, `approved_for_planning`, `blocked`;
- criar read model ou schema minimo se necessario;
- garantir que nenhuma operation rode automaticamente.

Fora de escopo:

- worker;
- fila;
- shell runner;
- Git;
- agent runtime;
- logs de comandos reais.

Criterios de aceite:

- modelo nao executa;
- operation nao e TaskEvent;
- TaskEvent nao vira fila;
- Task.status nao entra em `executing`;
- docs descrevem como operation futura se liga ao approval.

Testes esperados:

- criar/preview de request, se existir, nao gera side effect destrutivo;
- estados de operation nao incluem `running` se nao houver runtime;
- nenhum endpoint novo chama provider/agent/shell/Git;
- backend tests passam.

Riscos:

- criar fila disfarçada;
- criar estado `running` sem executor real;
- misturar operation model com delivery/review.

### P28 - Dry-Run Execution Planner

Objetivo:

- Criar um dry-run planner que simula o plano de execucao como leitura/checklist, sem tocar no projeto.

Escopo:

- gerar preview de passos futuros a partir de TaskContext, policy e approval;
- listar ferramentas que seriam necessarias;
- listar permissao requerida por passo;
- listar blockers;
- congelar ou referenciar context hash se apropriado;
- retornar somente dados de planejamento.

Fora de escopo:

- executar passos;
- ler arquivos do projeto alem do contexto ja persistido;
- rodar testes;
- operar Git;
- chamar agente.

Criterios de aceite:

- dry-run nao cria execucao real;
- destructive actions aparecem como bloqueadas/requerem approval;
- readiness/policy/approval aparecem como inputs, nao autoridade unica;
- output e auditavel e deterministico.

Testes esperados:

- dry-run sem approval retorna blockers;
- dry-run com readiness incompleta retorna missing requirements;
- dry-run nao altera `Task.status`;
- dry-run nao cria GateDecision indevido;
- dry-run nao chama shell/Git/provider runtime.

Riscos:

- usuario interpretar dry-run como execucao;
- output virar plano prescritivo demais sem policy;
- duplicar TaskExecutionPlan.

### P29 - Tool Permission Matrix

Objetivo:

- Detalhar matriz de permissoes para ferramentas futuras antes de qualquer ferramenta operacional.

Escopo:

- mapear tool classes: file read, file write, test command, arbitrary command, Git read, Git write, network, deploy;
- relacionar cada classe a approval/policy/sandbox/logging exigidos;
- definir defaults conservadores;
- atualizar `PermissionPolicyService` apenas se for read-only e sem runtime.

Fora de escopo:

- implementar tools;
- criar shell;
- criar Git service operacional;
- criar sandbox;
- executar comandos.

Criterios de aceite:

- matriz documentada;
- acoes destrutivas nao sao permitidas por readiness sozinho;
- policy continua avaliativa;
- nenhum novo caminho executa tool.

Testes esperados:

- classes conhecidas classificadas;
- classes desconhecidas rejeitadas;
- destructive classes exigem approval;
- service nao contem chamadas a subprocess, shell, Git operacional ou provider.

Riscos:

- policy virar falsa sensacao de seguranca;
- permitir `run_tests` cedo demais;
- esquecer network/secrets como categorias de risco.

### P30 - Pre-Execution Review Checklist

Objetivo:

- Definir checklist formal antes da primeira execucao real futura.

Escopo:

- checklist de briefing, gates, risk, approval, policy, context hash, dry-run, sandbox, rollback e observability;
- endpoint/read model opcional para checklist, se seguro;
- UI opcional apenas informativa;
- docs de criterios para liberar um milestone futuro de execucao real.

Fora de escopo:

- executar;
- revisar diff real;
- aplicar fix;
- delivery;
- rollback operacional real.

Criterios de aceite:

- checklist deixa claro o que ainda bloqueia execucao real;
- checklist nao cria approval;
- checklist nao altera status para `executing`;
- checklist nao opera Git/shell/agente.

Testes esperados:

- checklist false quando falta approval;
- checklist false quando falta policy;
- checklist false quando falta sandbox/rollback definido;
- checklist true, se existir, ainda nao executa nada;
- backend tests e frontend test/build, se UI alterada.

Riscos:

- checklist virar autorizacao automatica;
- pular sandbox/rollback;
- abrir execution runtime antes de fechar autoridade.

## Regras Para Milestone C

Obrigatorio:

- nao executar codigo no comeco;
- nao operar Git;
- nao criar agente executor;
- nao criar worker/fila/scheduler;
- fechar authority antes de runtime;
- fechar approval antes de Git;
- comecar Execution Plane como contrato/modelo/readiness, nao runtime destrutivo.

Regra final:

```text
Antes de execucao, fechar authority.
Antes de Git, fechar approval.
Antes de agentes, fechar operation model.
```
