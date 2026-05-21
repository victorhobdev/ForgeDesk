# PLAN P25-P30 - Execution Plane Design / Approval Foundation

Status: plano de execucao proposto  
Escopo: ForgeDesk / Task Core / Control Plane / Execution Plane Design  
Marco anterior: P19-P24 Control Plane Hardening concluido apos auditoria e correcoes pos-auditoria  
Proximo bloco: P25-P30  
Regra central: fechar authority, approval, operation model e dry-run antes de qualquer execucao real.

---

## 1. Objetivo do Milestone C

Este documento define o plano operacional para executar os pacotes P25 ate P30 do ForgeDesk.

O milestone anterior fechou:

- lifecycle hardening;
- `risk` gate formal;
- `execution_readiness` como read model informativo;
- permission/safety policy como preview read-only;
- provider/agent registry skeleton read-only;
- observability minima com `/health` e `/diagnostics`;
- sanitizacao de falhas de banco em health/diagnostics.

Milestone C deve preparar a camada futura de execucao sem criar runtime destrutivo.

Resumo:

```text
P25-P30 = Execution Plane Design / Approval Foundation
```

Objetivo final da fase:

```text
contrato de Execution Plane + approval formal + operation model auditavel + dry-run + tool permission matrix + pre-execution checklist
```

Nao e objetivo desta fase executar codigo.

---

## 2. Ordem Obrigatoria

Executar exatamente nesta ordem:

```text
P25 - Execution Plane Contract
P26 - Approval Gate Formal
P27 - Execution Request / Operation Model
P28 - Dry-Run Execution Planner
P29 - Tool Permission Matrix
P30 - Pre-Execution Review Checklist
```

Executar um P por vez.

Nao avancar para o proximo P sem:

1. concluir o P atual;
2. atualizar docs quando necessario;
3. adicionar ou ajustar testes;
4. rodar validacoes obrigatorias;
5. reportar resultado;
6. confirmar que nao houve introducao de execucao real.

---

## 3. Regras Globais Obrigatorias

Estas regras valem para todos os pacotes P25-P30.

Nao implementar:

- execucao real;
- execucao de codigo;
- shell runner;
- Git operacional;
- branch, commit, push ou pull request;
- agente executor;
- fila;
- worker;
- scheduler;
- deploy;
- review automatico real;
- delivery real;
- rollback operacional real;
- sandbox operacional real;
- reativacao de `legacy/`.

Nao transformar:

- `readiness` em autorizacao;
- `execution_readiness` em autorizacao;
- approval em execucao automatica;
- dry-run em execucao;
- `TaskEvent` em fila;
- registry em runtime;
- `TaskExecutionPlan` em execucao;
- Execution Strategy Gate em permissao para executar.

Execution Plane nesta fase deve comecar como:

```text
contrato + modelo + readiness/checklist + approval foundation
```

e nao como:

```text
runtime destrutivo + shell + Git + agentes + workers
```

---

## 4. Fonte de Verdade Atual

Preservar os contratos vigentes:

```text
Task.status = macroestado da Task
GateState = estado vigente operacional por gate
GateDecision = historico/auditoria
TaskContext = read model consolidado
TaskEvent = trilha operacional/auditoria leve, nao fila
readiness = leitura derivada informativa
execution_readiness = checklist/read model informativo
PermissionPolicyService = preview avaliativo, nao executor
ProviderAgentRegistry = catalogo, nao runtime
```

Estado runtime atual:

- sem Execution Plane real;
- sem agentes reais;
- sem execucao de codigo;
- sem Git operacional;
- sem filas, workers ou scheduler;
- sem approval operacional de execucao.

---

## 5. Validacoes Obrigatorias

Apos cada P:

```bash
python -m pytest
```

Se o P alterar frontend:

```bash
pnpm --dir frontend test
pnpm --dir frontend build
```

Se o P for exclusivamente documental, executar no minimo:

```bash
python -m pytest
```

e justificar se frontend nao foi rodado por nao haver alteracao em frontend.

Antes de fechar P30:

```bash
python -m pytest
pnpm --dir frontend test
pnpm --dir frontend build
```

---

## 6. Criterios Gerais de Parada

Parar imediatamente e reportar se:

1. qualquer teste falhar;
2. o plano exigir execucao real para continuar;
3. for necessario operar Git;
4. for necessario criar shell runner;
5. for necessario criar agente executor;
6. for necessario criar fila, worker ou scheduler;
7. alguma mudanca transformar readiness em autorizacao;
8. alguma mudanca transformar approval em execucao automatica;
9. alguma mudanca transformar dry-run em execucao;
10. alguma mudanca transformar `TaskEvent` em fila;
11. alguma mudanca transformar registry em runtime;
12. alguma migration ficar ambigua;
13. algum P exigir refatoracao ampla;
14. houver risco de reativar `legacy/`;
15. houver conflito entre docs oficiais e codigo real.

---

## 7. Pacote P25 - Execution Plane Contract

### Objetivo

Definir o contrato formal do futuro Execution Plane sem criar executor.

P25 deve separar claramente:

```text
TaskExecutionPlan = estrategia de planejamento
ExecutionRequest = intencao futura de solicitar execucao
ExecutionOperation = operacao tecnica futura auditavel
ExecutionAttempt = tentativa futura de runtime
ExecutionResult = resultado futuro de runtime/review
```

Nenhuma dessas entidades deve executar nada em P25.

### Contexto

Hoje existe `TaskExecutionPlan`, mas ele e apenas planejamento. O sistema tambem possui `execution_readiness`, permission preview e registry skeleton. Ainda nao existe autoridade que permita transformar planejamento em execucao.

P25 deve criar a linguagem e limites do Execution Plane antes de qualquer modelo persistido ou endpoint operacional destrutivo.

### Escopo

1. Criar ou atualizar documento de contrato, por exemplo:
   - `docs/EXECUTION_PLANE_CONTRACT.md`.
2. Definir entidades conceituais:
   - `ExecutionRequest`;
   - `ExecutionOperation`;
   - `ExecutionAttempt`;
   - `ExecutionResult`;
   - `ExecutionArtifact`;
   - `ExecutionLogRef`, apenas conceitual.
3. Definir estados futuros sem runtime destrutivo:
   - `draft`;
   - `requested`;
   - `approved_for_planning`;
   - `blocked`;
   - `cancelled`;
   - estados como `queued`, `running`, `completed` e `failed` devem ficar documentados como futuros e nao implementados nesta fase, salvo como exemplos conceituais claramente nao ativos.
4. Definir relacao com:
   - `Task`;
   - `TaskContext`;
   - `execution_readiness`;
   - Permission / Safety Policy;
   - futuro Approval Gate;
   - future dry-run planner;
   - observability.
5. Definir que `TaskExecutionPlan` nao e Execution Plane.
6. Definir que Execution Plane so podera executar no futuro apos approval, policy e operation model.

### Fora de Escopo

- criar executor;
- executar codigo;
- operar Git;
- criar shell runner;
- criar agente executor;
- criar fila/worker/scheduler;
- criar endpoint que rode comandos;
- escrever arquivos;
- criar estados runtime ativos em `Task.status`;
- criar `ready_for_execution` persistido com autoridade operacional.

### Arquivos Provaveis

Docs:

- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`, se precisar referenciar o novo contrato;
- `docs/TASK_CONTEXT_CONTRACT.md`, se precisar reforcar limites;
- `docs/CURRENT_STATE.md`;
- `docs/PLAN_P25_P30_EXECUTION_PLANE_APPROVAL_FOUNDATION.md`, se o plano precisar de ajuste documentado.

Backend provavel:

- nenhum codigo obrigatorio em P25.
- se houver teste documental, arquivos em `backend/tests/unit/` ou `backend/tests/integration/`.

Frontend provavel:

- nenhum.

### Mudancas Backend Esperadas

Preferencia: somente docs e testes documentais/estaticos.

Se necessario, adicionar testes que garantam:

- nenhum endpoint de execution runtime foi criado;
- nenhum schema ativo trata `TaskExecutionPlan` como execucao;
- nenhum codigo ativo usa shell/Git/worker/agente.

### Mudancas Frontend Esperadas

Nenhuma esperada.

Se a UI for alterada por necessidade documental/visibilidade, deve apenas mostrar texto informativo e nao adicionar botao de executar.

### Mudancas de Documentacao

Documentar:

- definicao de Execution Plane;
- diferenca entre planejamento e execucao;
- diferenca entre request, operation, attempt e result;
- pre-condicoes futuras;
- relacao com approval e policy;
- limites de P25.

### Criterios de Aceite

P25 pode ser considerado concluido quando:

1. o contrato do Execution Plane existe;
2. `TaskExecutionPlan` esta explicitamente separado de `ExecutionRequest`/`ExecutionOperation`;
3. nenhum endpoint executa nada;
4. nenhum agente real foi criado;
5. nenhum Git operacional foi criado;
6. nenhum worker/fila/scheduler foi criado;
7. readiness continua informativa;
8. docs deixam claro que Execution Plane ainda e contrato/modelo;
9. `python -m pytest` passa.

### Testes Minimos

- teste documental confirmando que o contrato existe;
- teste estatico confirmando ausencia de endpoints runtime destrutivos, se viavel;
- `python -m pytest`;
- frontend test/build apenas se frontend for alterado.

### Riscos

- criar nomes que parecam execucao real;
- introduzir `running`/`completed` como estados ativos cedo demais;
- confundir `TaskExecutionPlan` com `ExecutionOperation`;
- deixar approval implicito.

### Criterio de Parada

Parar se o contrato exigir criar executor, worker, Git operacional, agente executor ou estados runtime ativos para ser coerente.

---

## 8. Pacote P26 - Approval Gate Formal

### Objetivo

Formalizar approval operacional futuro como gate/service proprio, separado de readiness, risk e policy preview.

Approval deve responder:

```text
A Task pode ser considerada aprovada para preparar uma operacao futura?
```

Approval nao deve responder:

```text
Execute agora.
```

### Contexto

P20 formalizou `risk`. P21 criou `execution_readiness` informativo. P22 criou permission preview. Nenhum desses elementos e approval operacional.

P26 deve definir o approval gate antes de qualquer request/operation model que possa parecer runtime.

### Escopo

1. Definir contrato de Approval Gate.
2. Decidir nome canonico:
   - `execution_approval`, recomendado;
   - ou `approval`, se for manter linguagem mais curta.
3. Definir pre-condicoes de eligibility:
   - briefing vigente;
   - decomposition vigente;
   - execution strategy vigente;
   - risk vigente;
   - `execution_readiness.is_candidate = true`;
   - permission policy preview compativel;
   - ausencia de gates bloqueados ou superseded relevantes.
4. Definir decisoes possiveis, por exemplo:
   - `approved_for_planning`;
   - `needs_human`;
   - `blocked`;
   - `expired`;
   - `not_eligible`.
5. Definir que gates superseded invalidam eligibility.
6. Definir que approval nao dispara runtime.
7. Definir idempotencia/snapshot/hash se houver command endpoint futuro.

### Fora de Escopo

- criar execucao;
- executar codigo;
- operar Git;
- criar agente;
- criar worker/fila/scheduler;
- criar approval multiusuario real;
- criar RBAC completo;
- transformar approval em botao de executar.

### Arquivos Provaveis

Docs:

- `docs/APPROVAL_GATE_CONTRACT.md`;
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`;
- `docs/TASK_CONTEXT_CONTRACT.md`;
- `docs/CURRENT_STATE.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`.

Backend possivel:

- `backend/app/schemas/task.py`, se criar schema read-only/preview;
- `backend/app/services/approval_policy_service.py` ou equivalente, se criar service avaliativo sem side effect destrutivo;
- `backend/app/api/routes/tasks.py`, somente se criar endpoint preview/validate sem execucao;
- tests em `backend/tests/`.

Frontend possivel:

- `frontend/src/lib/types.ts`;
- `frontend/src/lib/api.ts`;
- `frontend/src/components/task-core-panel.tsx`, somente para exibir checklist informativo.

### Mudancas Backend Esperadas

Preferencia: contrato documental + testes.

Se implementar service/endpoint, ele deve:

- avaliar eligibility;
- consultar `TaskContext`;
- nao alterar `Task.status` para estados de execucao;
- nao criar execution operation;
- nao chamar shell/Git/agente;
- se criar `GateDecision`, usar factory, snapshot/hash/source/idempotencia de forma coerente;
- preservar `GateState` como fonte vigente.

### Mudancas Frontend Esperadas

Opcional.

Se houver UI:

- mostrar approval como status/checklist informativo;
- nao mostrar botao de execucao;
- nao tratar approval como start runtime.

### Mudancas de Documentacao

Documentar:

- approval separado de readiness;
- approval separado de risk;
- approval separado de permission preview;
- approval separado de execution runtime;
- regras de invalidação por gates superseded;
- relacao futura com ExecutionRequest.

### Criterios de Aceite

P26 pode ser considerado concluido quando:

1. approval tem contrato formal;
2. `risk + continue` continua nao sendo approval;
3. `execution_readiness.is_candidate` continua nao sendo approval;
4. permission preview continua nao sendo approval;
5. gates superseded invalidam eligibility;
6. approval nao cria execucao;
7. approval nao opera Git;
8. approval nao chama agente;
9. `python -m pytest` passa;
10. frontend test/build passam se frontend for alterado.

### Testes Minimos

- approval/eligibility false quando falta gate essencial;
- approval/eligibility false quando gate essencial esta superseded;
- approval/eligibility false quando risk exige humano ou bloqueia;
- approval/eligibility nao cria execution operation;
- approval/eligibility nao altera `Task.status` para `executing`;
- approval/eligibility nao chama shell/Git/agente;
- `python -m pytest`;
- frontend test/build se aplicavel.

### Riscos

- duplicar semantica de `execution_readiness`;
- tornar approval automatico demais;
- criar approval sem snapshot/contexto congelado;
- usuario ou UI interpretar approval como execucao.

### Criterio de Parada

Parar se approval precisar executar algo, operar Git ou criar operation runtime para ser validado.

---

## 9. Pacote P27 - Execution Request / Operation Model

### Objetivo

Modelar request, operation, attempt e result como artefatos auditaveis, ainda sem runtime real.

P27 deve responder:

```text
Como uma execucao futura sera representada e auditada antes de existir executor?
```

### Contexto

Depois de P25 e P26, o sistema deve ter contrato de Execution Plane e approval. P27 cria o modelo para representar uma futura requisicao/operacao sem criar fila, worker ou executor.

### Escopo

1. Definir modelo conceitual:
   - `ExecutionRequest`: pedido futuro de preparar execucao;
   - `ExecutionOperation`: envelope auditavel da operacao futura;
   - `ExecutionAttempt`: tentativa futura quando runtime existir;
   - `ExecutionResult`: saida futura quando runtime existir.
2. Definir campos minimos seguros:
   - `task_id`;
   - `project_id`;
   - `approved_context_hash`;
   - `approval_decision_id`, se aplicavel;
   - `requested_action_class`;
   - `permission_policy_version`;
   - `permission_decision`;
   - `dry_run_required`;
   - `status`;
   - `created_at`;
   - `updated_at`.
3. Definir estados nao-runtime:
   - `draft`;
   - `requested`;
   - `approved_for_planning`;
   - `blocked`;
   - `cancelled`.
4. Definir estados futuros, mas nao ativos:
   - `queued`;
   - `running`;
   - `completed`;
   - `failed`;
   - `needs_review`.
5. Definir que `TaskEvent` pode auditar mudancas, mas nao vira fila.
6. Definir relacao com idempotencia e context hash.

### Fora de Escopo

- criar runtime;
- criar estado `running` ativo;
- executar shell;
- operar Git;
- chamar agente;
- criar fila;
- criar worker;
- criar scheduler;
- persistir logs de comandos reais.

### Arquivos Provaveis

Docs:

- `docs/EXECUTION_OPERATION_MODEL.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`;
- `docs/CURRENT_STATE.md`.

Backend possivel:

- `backend/app/models/`, se for decidido criar tabelas de request/operation sem runtime;
- `backend/app/schemas/`, se houver read/preview schemas;
- `backend/app/services/`, se houver service de criacao/preview sem side effects destrutivos;
- `backend/app/api/routes/tasks.py`, se houver endpoint de preview/request;
- migration nova, somente se o modelo persistido for pequeno e inequivoco.

Frontend possivel:

- nenhum por padrao;
- opcionalmente UI informativa/read-only.

### Mudancas Backend Esperadas

Se houver persistencia:

- criar modelos apenas de request/operation, sem attempt runtime;
- nao criar fila;
- nao criar worker;
- nao criar endpoint de executar;
- criar events apenas como auditoria;
- proteger estados para nao aceitar `queued/running/completed` enquanto nao houver runtime;
- validar que `Task.status` nao vira `executing`.

Se a modelagem ficar ambigua, preferir docs e schemas sem persistencia nesta P.

### Mudancas Frontend Esperadas

Opcional e informativa.

Nao adicionar:

- botao Start Execution;
- botao Run;
- botao Git;
- indicador de runtime em andamento.

### Mudancas de Documentacao

Documentar:

- diferenca entre request, operation, attempt e result;
- lifecycle futuro da operation;
- relacao com approval;
- relacao com dry-run;
- relacao com TaskEvent;
- status permitidos nesta fase.

### Criterios de Aceite

P27 pode ser considerado concluido quando:

1. operation model esta documentado;
2. se houver modelo persistido, ele nao executa nada;
3. `TaskEvent` nao e fila;
4. nao existem endpoints de runtime;
5. nao existe estado ativo `running`;
6. `Task.status` nao entra em `executing`;
7. nenhum shell/Git/agente/worker e chamado;
8. `python -m pytest` passa;
9. frontend test/build passam se frontend for alterado.

### Testes Minimos

- operation/request, se implementado, nasce em estado nao-runtime;
- `queued`/`running` sao rejeitados ou ausentes enquanto nao houver runtime;
- criar/preview de request nao altera arquivos;
- criar/preview de request nao cria worker/fila;
- criar/preview de request nao chama shell/Git/agente;
- `TaskEvent` gerado, se existir, e audit trail, nao job;
- `python -m pytest`.

### Riscos

- criar uma fila disfarçada;
- criar operation que pareca pronta para execucao real;
- misturar operation com result/review cedo demais;
- criar migration ampla sem necessidade.

### Criterio de Parada

Parar se a modelagem exigir runtime, fila, worker, scheduler, shell ou Git para fazer sentido.

---

## 10. Pacote P28 - Dry-Run Execution Planner

### Objetivo

Criar preview deterministico de passos futuros de execucao sem tocar em arquivos, rodar testes, chamar agente ou operar Git.

Dry-run deve responder:

```text
Se uma execucao futura fosse preparada, quais passos, permissoes e blockers existiriam?
```

Dry-run nao deve executar nenhum passo.

### Contexto

Apos P25-P27, deve existir contrato de Execution Plane, approval e operation model. P28 cria a leitura operacional previa que ajuda a revisar uma futura execucao sem iniciar runtime.

### Escopo

1. Definir `DryRunExecutionPlanner` ou equivalente como service deterministico/read-only.
2. Gerar preview a partir de:
   - `TaskContext`;
   - `execution_readiness`;
   - Approval Gate/eligibility;
   - Permission / Safety Policy;
   - Operation model, se existir.
3. Listar passos futuros, por exemplo:
   - verificar contexto;
   - confirmar approval;
   - preparar sandbox futuro;
   - preparar leitura de arquivos futura;
   - preparar alteracao futura;
   - preparar testes futuros;
   - preparar review futuro.
4. Para cada passo, listar:
   - action class;
   - permissao requerida;
   - blocker;
   - approval exigido;
   - se e destrutivo;
   - por que nao pode executar agora.
5. Retornar apenas dados de planejamento.

### Fora de Escopo

- tocar arquivos;
- ler arquivos do projeto alem dos dados ja persistidos no TaskContext, salvo decisao explicita e read-only documentada;
- escrever arquivos;
- rodar testes;
- executar comandos;
- operar Git;
- chamar agente;
- chamar provider para execucao;
- criar fila/worker/scheduler.

### Arquivos Provaveis

Docs:

- `docs/DRY_RUN_EXECUTION_PLANNER.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/PERMISSION_SAFETY_POLICY.md`;
- `docs/CURRENT_STATE.md`.

Backend possivel:

- `backend/app/services/dry_run_execution_planner_service.py`;
- `backend/app/schemas/task.py` ou schema dedicado;
- `backend/app/api/routes/tasks.py`, se criar endpoint de preview;
- tests em `backend/tests/integration/test_task_core_api.py` ou novo arquivo focado.

Frontend possivel:

- `frontend/src/lib/types.ts`;
- `frontend/src/lib/api.ts`;
- `frontend/src/components/task-core-panel.tsx`, apenas visualizacao informativa.

### Mudancas Backend Esperadas

Se implementado:

- endpoint deve ser preview/read-only;
- nao deve chamar `commit`/`flush` para efeitos de dominio, salvo logging/auditoria explicitamente justificado e sem criar job;
- nao deve criar `GateDecision` indevido;
- nao deve alterar `Task.status`;
- nao deve criar operation runtime;
- deve retornar blockers quando approval/policy/readiness estiverem incompletos.

### Mudancas Frontend Esperadas

Opcional.

Se alterado:

- exibir dry-run como preview;
- exibir blockers/permissoes;
- nao exibir botao de executar;
- nao sugerir que passos foram realizados.

### Mudancas de Documentacao

Documentar:

- dry-run e preview;
- dry-run nao executa;
- dry-run nao substitui approval;
- dry-run nao substitui policy;
- dry-run nao substitui review;
- dry-run nao cria runtime.

### Criterios de Aceite

P28 pode ser considerado concluido quando:

1. dry-run existe como contrato ou service read-only;
2. lista passos futuros e permissoes;
3. lista blockers;
4. nao toca arquivos;
5. nao roda testes;
6. nao opera Git;
7. nao chama agente;
8. nao cria worker/fila;
9. nao altera `Task.status`;
10. `python -m pytest` passa;
11. frontend test/build passam se frontend for alterado.

### Testes Minimos

- dry-run sem readiness completa retorna missing requirements;
- dry-run sem approval retorna blocker;
- dry-run com destructive action retorna approval/policy blocker;
- dry-run nao altera `Task.status`;
- dry-run nao cria `GateDecision` indevido;
- dry-run nao cria `TaskEvent` como fila;
- dry-run nao chama shell/Git/agente;
- `python -m pytest`.

### Riscos

- dry-run virar execucao disfarçada;
- dry-run duplicar `TaskExecutionPlan`;
- dry-run listar passos destrutivos como permitidos;
- UI induzir usuario a achar que algo rodou.

### Criterio de Parada

Parar se dry-run precisar ler/escrever arquivos, rodar comandos, operar Git ou chamar agente.

---

## 11. Pacote P29 - Tool Permission Matrix

### Objetivo

Mapear classes de ferramentas futuras e suas permissoes antes de implementar qualquer ferramenta real.

P29 deve tornar explicito:

```text
qual classe de acao exige qual approval/policy/sandbox/logging
```

### Contexto

P22 possui classes iniciais de action policy. P29 deve aprofundar a matriz para ferramentas futuras, especialmente antes de qualquer shell, Git ou file writer.

### Escopo

1. Criar matriz de permissoes por tool/action class.
2. Classes recomendadas:
   - `read_project_metadata`;
   - `read_project_files`;
   - `write_project_files`;
   - `run_tests`;
   - `run_arbitrary_command`;
   - `git_status`;
   - `git_diff`;
   - `git_branch`;
   - `git_commit`;
   - `git_push`;
   - `network_access`;
   - `secret_access`;
   - `deploy`;
   - `rollback`;
   - `external_executor`.
3. Para cada classe, definir:
   - default decision;
   - destructive flag;
   - requires approval;
   - requires sandbox;
   - requires logging;
   - requires rollback plan;
   - allowed in dry-run;
   - allowed in current runtime.
4. Atualizar `PermissionPolicyService` somente se continuar read-only e sem tools reais.
5. Definir defaults conservadores.

### Fora de Escopo

- implementar tools;
- criar file reader operacional novo, salvo read model ja existente;
- criar file writer;
- criar shell runner;
- criar Git service operacional;
- criar sandbox;
- executar comandos;
- chamar provider/agente para tool use.

### Arquivos Provaveis

Docs:

- `docs/TOOL_PERMISSION_MATRIX.md`;
- `docs/PERMISSION_SAFETY_POLICY.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/CURRENT_STATE.md`.

Backend possivel:

- `backend/app/services/permission_policy_service.py`;
- `backend/app/schemas/task.py` ou schema dedicado;
- tests em `backend/tests/unit/test_permission_policy_service.py`;
- integration tests se endpoint mudar.

Frontend possivel:

- nenhum por padrao;
- opcionalmente exibir matriz/preview informativo.

### Mudancas Backend Esperadas

Se alterar policy:

- manter service deterministico;
- manter preview sem side effects;
- nao executar tools;
- nao chamar shell/Git;
- nao chamar agente;
- nao alterar `Task.status`;
- nao criar `TaskEvent`, salvo decisao explicita de auditoria read-only e sem fila.

### Mudancas Frontend Esperadas

Opcional.

Se alterado:

- mostrar decision/requires approval/blockers;
- nao adicionar tool buttons;
- nao adicionar Run/Test/Git buttons.

### Mudancas de Documentacao

Documentar:

- matriz de tool classes;
- defaults conservadores;
- destructive actions exigem approval/policy/sandbox/logging;
- `readiness` nunca concede permissao por si so;
- current runtime nao permite tools reais.

### Criterios de Aceite

P29 pode ser considerado concluido quando:

1. matriz existe;
2. destructive actions exigem approval/policy/sandbox/logging;
3. current runtime permanece sem tools reais;
4. policy continua avaliativa;
5. nenhuma action destrutiva e permitida por readiness sozinho;
6. `python -m pytest` passa;
7. frontend test/build passam se frontend for alterado.

### Testes Minimos

- classes conhecidas sao classificadas;
- classes desconhecidas ficam bloqueadas por default;
- destructive classes exigem approval;
- `read_project_files`, se existir, continua no maximo read-only planejado;
- `run_tests` nao executa testes reais;
- `git_*` nao opera Git;
- `secret_access` fica bloqueado ou exige approval forte;
- service nao contem chamadas a `subprocess`, shell, Git operacional ou provider.

### Riscos

- matriz virar permissao real antes de runtime seguro;
- permitir `run_tests` cedo demais;
- esquecer `network_access` e `secret_access`;
- confundir Git read com Git write;
- criar UI que pareca tool runner.

### Criterio de Parada

Parar se a matriz exigir implementar ferramenta real, sandbox real, shell ou Git.

---

## 12. Pacote P30 - Pre-Execution Review Checklist

### Objetivo

Definir checklist formal antes da primeira execucao real futura.

P30 deve responder:

```text
O que precisa estar verdadeiro antes de abrir um milestone de execucao real?
```

Checklist nao executa nada.

### Contexto

Apos P25-P29, o sistema deve ter contrato de Execution Plane, approval, operation model, dry-run e matriz de tool permissions. P30 consolida esses elementos em um checklist final de pre-execution.

### Escopo

1. Criar checklist formal.
2. Verificar no checklist:
   - briefing vigente;
   - decomposition vigente;
   - execution strategy vigente;
   - risk vigente;
   - `execution_readiness` coerente;
   - approval vigente;
   - policy decision;
   - context snapshot/hash congelavel;
   - dry-run sem blockers criticos;
   - sandbox definido;
   - rollback/containment definido;
   - observability/logging definido;
   - secret handling definido;
   - no legacy reactivation;
   - no implicit Git.
3. Definir criterio para abrir futuro milestone de execucao real.
4. Opcional: criar read model/endpoint de checklist, se seguro.
5. Opcional: UI informativa.

### Fora de Escopo

- executar;
- rodar testes reais;
- operar Git;
- revisar diff real;
- aplicar fix;
- delivery;
- rollback operacional real;
- sandbox real;
- criar worker/fila/scheduler.

### Arquivos Provaveis

Docs:

- `docs/PRE_EXECUTION_REVIEW_CHECKLIST.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/EXECUTION_OPERATION_MODEL.md`;
- `docs/DRY_RUN_EXECUTION_PLANNER.md`;
- `docs/TOOL_PERMISSION_MATRIX.md`;
- `docs/CURRENT_STATE.md`;
- `docs/HANDOFF_CONTROL_PLANE_HARDENING_P19_P24.md`, somente se precisar de ponte historica.

Backend possivel:

- service/read model de checklist, se necessario e pequeno;
- schemas de checklist, se houver endpoint;
- tests em `backend/tests/`.

Frontend possivel:

- UI informativa de checklist, se necessario;
- sem botao de executar.

### Mudancas Backend Esperadas

Se implementado:

- checklist deve ser read-only ou avaliativo;
- nao cria execution operation automaticamente;
- nao altera `Task.status` para execução;
- nao chama shell/Git/agente;
- nao cria worker/fila;
- retorna blockers explicitos.

### Mudancas Frontend Esperadas

Opcional.

Se alterado:

- exibir checklist como informativo;
- mostrar blockers;
- nao exibir Start/Run/Execute;
- nao sugerir que a Task foi entregue.

### Mudancas de Documentacao

Documentar:

- checklist completo;
- criterios para futuro milestone de execucao real;
- limites do milestone C;
- pendencias obrigatorias: sandbox real, rollback, approval final, tool runtime seguro.

### Criterios de Aceite

P30 pode ser considerado concluido quando:

1. checklist existe;
2. checklist nao executa nada;
3. checklist nao cria approval automaticamente;
4. checklist nao altera `Task.status` para `executing`;
5. checklist identifica ausencia de sandbox/rollback como blocker para runtime real;
6. docs deixam claro que proximo milestone ainda precisa decisao explicita antes de executar;
7. `python -m pytest` passa;
8. `pnpm --dir frontend test` passa se frontend for alterado;
9. `pnpm --dir frontend build` passa se frontend for alterado;
10. validacao final completa da fase passa.

### Testes Minimos

- checklist false quando falta approval;
- checklist false quando falta policy;
- checklist false quando falta dry-run;
- checklist false quando falta sandbox/rollback definido;
- checklist false quando ha gate superseded essencial;
- checklist true, se existir, ainda nao executa nada;
- checklist nao chama shell/Git/agente;
- checklist nao cria worker/fila;
- `python -m pytest`;
- frontend test/build se aplicavel.

### Riscos

- checklist virar autorizacao automatica;
- pular sandbox/rollback;
- criar falsa sensacao de seguranca;
- abrir execution runtime antes de fechar authority real.

### Criterio de Parada

Parar se checklist exigir executar algo, operar Git, criar sandbox real ou criar worker/fila para ser validado.

---

## 13. Formato Obrigatorio de Reporte Apos Cada P

Ao final de cada P, reportar:

```text
P executado:
- PXX - Nome

Resumo:
- O que mudou

Arquivos alterados:
- lista de arquivos

Migration criada:
- nome, se houver

Comportamento antes:
- estado anterior

Comportamento depois:
- estado novo

Testes:
- comandos executados
- resultados

Pendencias por design:
- o que ficou fora de proposito

Riscos ou observacoes:
- pontos de atencao antes do proximo P

Pode avancar para o proximo P?
- sim/nao, com justificativa
```

Se testes falharem, o reporte deve declarar:

```text
Pode avancar para o proximo P?
- nao
```

---

## 14. Validacao Final do Milestone C

Ao concluir P30, executar:

```bash
python -m pytest
pnpm --dir frontend test
pnpm --dir frontend build
```

Tambem verificar estaticamente, no minimo:

```bash
rg "subprocess|os.system|git commit|git push|celery|rq|worker|scheduler|agent.run|execute" backend frontend docs
rg "execution_readiness|approval|dry-run|dry_run|permission|registry|TaskEvent" backend frontend docs
```

Interpretacao esperada:

- referencias documentais a execucao futura podem existir;
- nao deve haver runtime ativo de shell/Git/agente/worker;
- `execute` pode aparecer em texto conceitual, mas nao como endpoint destrutivo ativo.

---

## 15. Definicao de Concluido do Milestone C

Milestone C so pode ser considerado concluido quando:

1. contrato de Execution Plane existe;
2. approval operacional futuro esta formalizado;
3. Execution Request / Operation Model esta definido;
4. dry-run planner existe como contrato ou read model sem side effects;
5. tool permission matrix existe com defaults conservadores;
6. pre-execution review checklist existe;
7. readiness continua informativa;
8. approval nao dispara runtime;
9. dry-run nao executa;
10. TaskEvent nao virou fila;
11. registry nao virou runtime;
12. nenhum agente real foi criado;
13. nenhum Git operacional foi criado;
14. nenhum shell runner foi criado;
15. nenhum worker/fila/scheduler foi criado;
16. testes backend passam;
17. frontend test/build passam se frontend foi alterado;
18. handoff do milestone foi criado ou planejado para a proxima sessao.

---

## 16. Proximo Marco Apos P30

Apos P30, abrir auditoria critica antes de qualquer milestone de execucao real.

Possivel milestone futuro, ainda nao aprovado:

```text
Milestone D - Read-Only Execution Runtime / Sandbox Preparation
```

Mesmo nesse milestone futuro, a primeira capacidade deveria ser read-only e auditavel, por exemplo:

1. leitura controlada de contexto;
2. Git status read-only, se aprovado;
3. diff read-only, se aprovado;
4. sandbox contract;
5. somente depois pensar em escrita controlada.

Regra final:

```text
Antes de executar, congelar autoridade.
Antes de alterar arquivos, fechar sandbox.
Antes de Git write, fechar approval, rollback e audit.
Antes de agentes reais, fechar operation model e tool permission matrix.
```
