# TASK_CONTEXT_CONTRACT

Status: contrato tecnico implementado  
Escopo: ForgeDesk / Task Core / Task Context Object  
Endpoint: `GET /tasks/{task_id}/context`  
Responsabilidade: definir o read model consolidado da Task atual.

---

## 1. Objetivo

O Task Context Object e a visao consolidada, somente leitura, do estado atual de uma `Task`.

Ele existe para evitar que UI, auditoria, debug e futuros agentes precisem recompor manualmente o estado oficial da Task lendo varias rotas ou tabelas separadas.

Hoje o estado relevante de uma Task fica distribuido entre:

- `projects`;
- `tasks`;
- `briefings`;
- `gate_decisions`;
- `task_blocks`;
- `task_execution_plans`.

O endpoint `GET /tasks/{task_id}/context` agrega esses dados em um unico payload operacional.

Esse objeto nao executa a Task, nao aprova gates, nao chama IA e nao altera estado. Ele apenas materializa uma leitura consistente dos dados persistidos no banco no momento da requisicao.

---

## 2. Read Model vs Command Model

O Task Context Object e um read model.

Read model significa:

- agrega dados ja persistidos;
- calcula flags derivadas;
- facilita leitura por UI, auditoria e debug;
- nao toma decisoes de dominio;
- nao altera `Task.status`;
- nao cria `GateDecision`;
- nao invalida gates;
- nao dispara providers;
- nao dispara agentes.

Command model significa endpoints e services que alteram estado ou tomam decisoes de dominio.

Exemplos de command model no Task Core atual:

- `POST /tasks/{task_id}/briefing/validate`;
- `POST /tasks/{task_id}/decomposition/validate`;
- `POST /tasks/{task_id}/execution-strategy/validate`;
- `POST /tasks/{task_id}/blocks`;
- `POST /tasks/{task_id}/execution-plan`;
- `PUT /tasks/{task_id}/execution-plan`;
- `PUT /tasks/{task_id}/briefing`;
- `POST /tasks/{task_id}/gate-decisions`, com restricoes contra bypass.

Regra central:

```text
Task Context Object informa.
Services de dominio autorizam e alteram estado.
```

---

## 3. Garantia de Somente Leitura

`GET /tasks/{task_id}/context` deve ser tratado como endpoint read-only.

Ele deve:

- usar apenas dados persistidos no banco;
- retornar 404 quando a Task nao existir;
- retornar `null` para artefatos opcionais ausentes;
- calcular readiness a partir dos dados atuais;
- preservar o historico bruto de gates em `/tasks/{task_id}/gate-decisions`.

Ele nao deve:

- criar `GateDecision`;
- atualizar `GateDecision.status`;
- alterar `Task.status`;
- criar ou alterar `Briefing`;
- criar ou alterar `TaskBlock`;
- criar ou alterar `TaskExecutionPlan`;
- chamar OmniRoute;
- chamar provider de IA;
- iniciar agente;
- executar codigo;
- executar Git;
- enfileirar worker;
- fazer side effect operacional.

O contrato implementado em `TaskContextService` usa consultas de leitura e nao chama `commit`, `flush`, providers ou services de validacao de gate.

---

## 4. Estrutura do Objeto Retornado

Formato atual:

```json
{
  "project": {
    "id": "uuid",
    "name": "Task Core Project",
    "host_path": "C:/path/to/repo",
    "container_path": "/workspace/project",
    "description": null
  },
  "task": {
    "id": "uuid",
    "project_id": "uuid",
    "title": "Qualify package tracking",
    "original_request": "Quero adicionar rastreamento de pacotes dos Correios.",
    "status": "briefing_ready",
    "created_at": "2026-05-17T00:00:00Z",
    "updated_at": "2026-05-17T00:00:00Z",
    "closed_at": null
  },
  "briefing": {
    "id": "uuid",
    "task_id": "uuid",
    "objective": "Adicionar rastreamento de pacotes.",
    "included_scope": "Registrar codigo e exibir status no modulo de pedidos.",
    "excluded_scope": "Notificacoes automaticas.",
    "affected_users": "Operadores internos.",
    "expected_flow": "Operador consulta status do pacote no pedido.",
    "rules_and_exceptions": "Nada executa ainda.",
    "integrations": "Correios.",
    "acceptance_criteria": "Status do pacote visivel no pedido.",
    "open_questions": "sem pendencias",
    "assumptions": "Codigo de rastreio ja existe.",
    "risks": "Baixo risco.",
    "status": "ready",
    "revision": 1,
    "created_at": "2026-05-17T00:00:00Z",
    "updated_at": "2026-05-17T00:00:00Z"
  },
  "active_gates": {
    "qualification": null,
    "briefing": {
      "id": "uuid",
      "task_id": "uuid",
      "gate": "briefing",
      "decision": "continue",
      "reason": "Briefing is complete.",
      "questions": "",
      "evidence": "Required briefing fields are present.",
      "status": "active",
      "superseded_at": null,
      "superseded_reason": null,
      "created_at": "2026-05-17T00:00:00Z"
    },
    "risk": null,
    "decomposition": null,
    "execution_strategy": null
  },
  "superseded_gates_summary": {
    "qualification": 0,
    "briefing": 0,
    "risk": 0,
    "decomposition": 0,
    "execution_strategy": 0
  },
  "task_blocks": [],
  "execution_plan": null,
  "readiness": {
    "has_briefing": true,
    "has_active_briefing_continue": true,
    "has_task_blocks": false,
    "has_active_decomposition_continue": false,
    "has_execution_plan": false,
    "has_active_execution_strategy_continue": false
  }
}
```

Campos opcionais:

- `briefing` pode ser `null`;
- cada gate em `active_gates` pode ser `null`;
- `execution_plan` pode ser `null`;
- `task_blocks` pode ser lista vazia.

---

## 5. Semantica das Secoes

### 5.1 `project`

Representa o projeto ao qual a Task pertence.

Campos retornados:

- `id`;
- `name`;
- `host_path`;
- `container_path`;
- `description`.

O contexto nao retorna todos os metadados possiveis de `Project`. No formato atual, `repo_url`, `default_branch`, `created_at` e `updated_at` nao fazem parte de `project` no Task Context Object.

`host_path` e `container_path` sao informativos. Eles nao concedem permissao para ler arquivos, escrever arquivos, executar comandos ou operar Git.

### 5.2 `task`

Representa a Task central do contexto.

Campos retornados:

- `id`;
- `project_id`;
- `title`;
- `original_request`;
- `status`;
- `created_at`;
- `updated_at`;
- `closed_at`.

`Task.status` continua sendo o estado operacional consolidado atual, mas ainda nao substitui GateState. Enquanto `decomposition_ready` e `strategy_ready` nao existem no banco, gates posteriores continuam sendo diferenciados por `active_gates` e `readiness`.

### 5.3 `briefing`

Representa o Briefing atual persistido para a Task.

Quando nao existe Briefing, retorna:

```json
"briefing": null
```

Quando existe, retorna o mesmo shape de `BriefingResponse`:

- `id`;
- `task_id`;
- `objective`;
- `included_scope`;
- `excluded_scope`;
- `affected_users`;
- `expected_flow`;
- `rules_and_exceptions`;
- `integrations`;
- `acceptance_criteria`;
- `open_questions`;
- `assumptions`;
- `risks`;
- `status`;
- `revision`;
- `created_at`;
- `updated_at`.

Presenca de `briefing` nao significa que o Briefing esta validado. A validacao vigente e indicada por `active_gates.briefing` com `decision = "continue"` e `status = "active"`.

### 5.4 `active_gates`

Representa a ultima `GateDecision` ativa por gate.

Chaves fixas:

- `qualification`;
- `briefing`;
- `risk`;
- `decomposition`;
- `execution_strategy`.

Cada valor pode ser:

- um `GateDecisionResponse`;
- `null`, se nao houver decisao ativa para aquele gate.

`GateDecisionResponse` pode incluir `context_snapshot`. Em gates criados pelos validadores oficiais, esse campo preserva uma copia serializada do contexto usado na decisao. Em gates manuais, ele pode ser `null`.

`GateDecisionResponse` tambem inclui `context_snapshot_hash`. Em gates criados pelos validadores oficiais com `context_snapshot`, esse campo guarda um identificador deterministico do conteudo do snapshot. Em gates sem snapshot, como os gates manuais atuais, ele permanece `null`.

Regra importante:

```text
active_gates[gate] = GateState vigente quando existir; fallback para ultima GateDecision active em dados antigos sem GateState
```

Para dados novos, `GateState.current_decision_id` aponta para a decisao vigente do gate. Para dados antigos sem linha em `gate_states`, o contexto preserva compatibilidade retornando a ultima `GateDecision` com `status="active"` pela ordenacao atual de historico (`created_at`, depois `id`).

Nos services de dominio, `GateState` e a fonte preferencial para pre-condicoes operacionais entre gates. `GateDecision.status` continua existindo para historico e invalidação, mas nao deve ser usado sozinho como autorizacao quando houver `GateState` para o gate.

`active_gates` e uma leitura da situacao atual, nao um historico completo.

Para historico completo, usar:

```http
GET /tasks/{task_id}/gate-decisions
```

### 5.5 `superseded_gates_summary`

Contem contagem de `GateDecision` obsoletas por gate.

Chaves fixas:

- `qualification`;
- `briefing`;
- `risk`;
- `decomposition`;
- `execution_strategy`.

Exemplo:

```json
{
  "qualification": 0,
  "briefing": 2,
  "risk": 0,
  "decomposition": 1,
  "execution_strategy": 1
}
```

Gates `superseded` sao historico. Eles nao autorizam avanco operacional.

Um `briefing + continue` superseded nao libera decomposicao.

Um `decomposition + continue` superseded nao libera plano ou estrategia de execucao.

Um `execution_strategy + continue` superseded nao deve ser tratado como estrategia vigente.

### 5.6 `task_blocks`

Lista os `TaskBlock` atuais persistidos para a Task.

Ordenacao atual:

```text
order_index asc, created_at asc, id asc
```

Cada item segue o shape de `TaskBlockResponse`:

- `id`;
- `task_id`;
- `title`;
- `description`;
- `area`;
- `order_index`;
- `depends_on`;
- `acceptance_criteria`;
- `status`;
- `revision`;
- `created_at`;
- `updated_at`.

`TaskBlock` e artefato de planejamento. Ele nao representa job, agente, execucao ou entrega.

Alteracoes em TaskBlocks invalidam gates ativos dependentes (`decomposition` e `execution_strategy`), mas o contexto apenas mostra o resultado atual dessa persistencia. Ele nao executa invalidacao por conta propria.

### 5.7 `execution_plan`

Representa o `TaskExecutionPlan` atual, se existir.

Quando nao existe plano, retorna:

```json
"execution_plan": null
```

Quando existe, segue o shape de `TaskExecutionPlanResponse`:

- `id`;
- `task_id`;
- `strategy_summary`;
- `required_agent_roles`;
- `block_order`;
- `risk_notes`;
- `human_approval_required`;
- `status`;
- `revision`;
- `created_at`;
- `updated_at`.

`TaskExecutionPlan` e estrategia futura de coordenacao. Ele nao inicia agentes
por si so, nao executa codigo, nao opera Git e nao cria runtime de execucao.
Runtime Alpha pode consumir o TaskContext derivado desse plano apenas para
diagnostico `read_only`.

### 5.8 `readiness`

Objeto derivado com flags booleanas.

Campos:

- `has_briefing`;
- `has_active_briefing_continue`;
- `has_task_blocks`;
- `has_active_decomposition_continue`;
- `has_execution_plan`;
- `has_active_execution_strategy_continue`.

Semantica:

- `has_briefing`: existe Briefing persistido;
- `has_active_briefing_continue`: `active_gates.briefing.decision == "continue"`;
- `has_task_blocks`: existe ao menos um TaskBlock persistido;
- `has_active_decomposition_continue`: `active_gates.decomposition.decision == "continue"`;
- `has_execution_plan`: existe TaskExecutionPlan persistido;
- `has_active_execution_strategy_continue`: `active_gates.execution_strategy.decision == "continue"`.

`readiness` e derivado para leitura. Ele nao substitui as validacoes dos services.

Exemplo:

```text
readiness.has_active_decomposition_continue=true
```

significa que o contexto atual encontrou um gate ativo de decomposicao com `continue`.

Nao significa que um endpoint futuro possa executar codigo sem passar por sua propria politica, gate, permissao e auditoria.

### 5.9 `execution_readiness`

Objeto derivado e somente leitura para preparar futura execucao.

Campos:

- `is_candidate`;
- `missing_requirements`;
- `blocking_reasons`;
- `requires_human_approval`;
- `has_required_gates`;
- `has_policy_clearance`.

Semantica:

- `is_candidate`: todos os gates exigidos para planejamento futuro estao vigentes e sem bloqueio humano;
- `missing_requirements`: requisitos ainda ausentes, como `risk_gate` ou `execution_strategy_gate`;
- `blocking_reasons`: gates bloqueados, perguntando ao usuario ou exigindo humano;
- `requires_human_approval`: algum gate ou plano exige decisao humana;
- `has_required_gates`: briefing, decomposition, execution_strategy e risk estao vigentes com `continue`;
- `has_policy_clearance`: sempre `false` no P21, pois a policy de seguranca pertence ao P22.
- no P22, `has_policy_clearance` continua `false`; o novo policy preview e uma avaliacao separada e nao concede clearance operacional.

`execution_readiness` nao cria gate, nao altera `Task.status`, nao cria evento, nao executa codigo e nao autoriza nada. Ele apenas informa se a Task e candidata a uma futura etapa de execucao.

---

## 6. Regras Importantes

### 6.1 Active Gates

`active_gates` representa a ultima decisao ativa por gate.

Somente gates com `status = "active"` entram em `active_gates`.

Gates com `status = "superseded"` nao entram em `active_gates`.

### 6.2 Superseded Gates

Gates superseded sao historico.

Eles devem ser preservados para auditoria, mas nao devem liberar avanco operacional.

Eles aparecem no Task Context Object apenas em `superseded_gates_summary`.

Para ver o conteudo completo dessas decisoes, usar `/gate-decisions`.

### 6.3 Readiness

`readiness` e uma leitura derivada.

Ela ajuda UI, auditoria e debug a entenderem rapidamente se a Task possui artefatos e gates vigentes.

As mesmas leituras de gate vigente usadas em `readiness` devem concordar com as pre-condicoes dos services. Ainda assim, `readiness` nao e o mecanismo de autorizacao; os services verificam `Task.status`, `GateState` vigente e demais regras do dominio.

Ela nao substitui:

- `ensure_decomposition_allowed`;
- `ensure_execution_strategy_allowed`;
- validadores oficiais de Briefing;
- validadores oficiais de Decomposition;
- validadores oficiais de Execution Strategy;
- futuras policies de execucao.

### 6.4 Historico Completo

O historico completo continua em:

```http
GET /tasks/{task_id}/gate-decisions
```

O Task Context Object nao deve crescer para substituir o log historico integral.

### 6.5 Sem Providers, Sem Agentes, Sem Execucao

O contexto nao deve chamar OmniRoute.

O contexto nao deve chamar provider de IA.

O contexto nao deve executar agentes.

O contexto nao deve executar Git.

O contexto nao deve alterar arquivos.

O contexto nao deve criar jobs.

### 6.6 Snapshot e hash em GateDecision

Os fluxos oficiais internos de validacao podem persistir uma copia serializada do Task Context Object em `GateDecision.context_snapshot`.

Fluxos cobertos atualmente:

- `POST /tasks/{task_id}/briefing/validate`;
- `POST /tasks/{task_id}/risk/validate`;
- `POST /tasks/{task_id}/decomposition/validate`;
- `POST /tasks/{task_id}/execution-strategy/validate`.

Esse snapshot e dado de auditoria. Ele representa o contexto lido pelo backend antes de persistir a propria `GateDecision` e nao e uma referencia dinamica para `/context`.

Quando `context_snapshot` existe, `GateDecision.context_snapshot_hash` deve ser calculado e persistido junto da decisao. O hash e:

- deterministico para o mesmo conteudo de snapshot;
- SHA-256 em hexadecimal;
- calculado sobre JSON canonico com chaves ordenadas;
- baseado nos valores ja serializados do snapshot, com UUIDs e datetimes como strings;
- `null` quando `context_snapshot` for `null`.

`context_snapshot_hash` identifica o conteudo exato do snapshot salvo. Ele nao substitui revision/versioning de `Task`, `Briefing`, `TaskBlock`, `TaskExecutionPlan`, prompts ou politicas futuras.

Regras:

- `context_snapshot` nao deve chamar OmniRoute;
- `context_snapshot` nao deve alterar estado;
- `context_snapshot` nao deve criar gates adicionais;
- gates manuais criados por `POST /tasks/{task_id}/gate-decisions` podem ter `context_snapshot = null`;
- gates sem `context_snapshot` devem manter `context_snapshot_hash = null`;
- snapshots preservados em gates `superseded` continuam sendo historico;
- `context_snapshot_hash` preservado em gates `superseded` continua sendo historico do mesmo snapshot;
- `active_gates` dentro de um snapshot registra os dados do gate ativo sem embutir snapshots aninhados de outros gates;
- snapshots aninhados, quando presentes em respostas de leitura, nao devem ser usados como fonte de autorizacao.

### 6.7 Origem tecnica em GateDecision

`GateDecision` registra metadados minimos de origem/autoria tecnica:

- `source_type`: classifica a origem tecnica da decisao;
- `source_name`: nome estavel do endpoint, service, provider ou fallback que criou a decisao;
- `source_metadata`: metadados tecnicos opcionais, nao sensiveis.

Valores previstos para `source_type`:

```text
manual
internal_validator
provider
system
future_agent
```

Semantica atual:

- `manual`: decisao criada pelo endpoint manual `POST /tasks/{task_id}/gate-decisions`;
- `internal_validator`: decisao criada por validadores deterministicos internos de briefing, decomposicao ou estrategia;
- `provider`: decisao criada a partir de resposta valida do provider de qualificacao OmniRoute;
- `system`: decisao criada pelo proprio backend por fallback operacional ou default historico;
- `future_agent`: valor reservado para agentes futuros alem do Runtime Alpha
  diagnostico. `diagnostic_agent` nao cria `GateDecision`.

P23 adiciona um registry read-only de providers e agent roles, mas isso nao
altera a semantica acima. Um role cadastrado em `/registry/agent-roles` nao pode
criar `GateDecision` com `source_type = "future_agent"` enquanto nao houver
runtime, approval e execution plane proprios para gates. Runtime Alpha nao cria
GateDecision.

Defaults:

- registros antigos recebem `source_type = "system"` porque o runtime atual nao possui usuario real, autenticacao ou agente de gate que permita atribuir autoria mais especifica com seguranca;
- `source_name` permanece `null` quando a origem historica nao e conhecida;
- `source_metadata` permanece `null` quando nao ha metadado tecnico seguro a registrar.

`source_metadata` e auditoria tecnica, nao autenticacao, autorizacao ou identidade real de usuario. Ele nao deve conter API key, token, header sensivel, prompt completo, payload bruto de provider, credenciais ou segredo de projeto.

Metadados permitidos, quando existirem e forem seguros:

- `provider_name`;
- `model`;
- `failure_kind`;
- `validator_version`.

No estado atual, os fluxos oficiais mantem `source_metadata = null` quando nao precisam registrar nenhum metadado adicional.

### 6.8 Idempotency-Key em validadores

Os endpoints oficiais de validacao aceitam `Idempotency-Key` opcional para evitar duplicar `GateDecision` quando a mesma operacao e repetida no mesmo contexto relevante.

O replay so e valido quando a chave, a operacao e o contexto semantico batem. O hash de idempotencia dos validadores inclui:

- `task_id`;
- operacao;
- artefatos relevantes com `id`, `revision` e campos de dominio;
- gate vigente necessario ao passo, via contexto/GateState quando aplicavel.

Se a mesma chave for reutilizada apos mudanca relevante em Briefing, TaskBlocks, TaskExecutionPlan ou gate vigente, a API deve retornar conflito (`409`) em vez de devolver uma `GateDecision` antiga.

Se o registro de idempotencia apontar para uma `GateDecision` que nao e mais vigente, o replay tambem deve conflitar. Isso preserva `GateDecision` como historico e impede que idempotencia reative uma decisao obsoleta.

---

## 7. Uso por Futuros Agentes

Futuros agentes podem usar o Task Context Object como input consolidado.

Uso aceitavel:

- montar prompt com o estado oficial atual da Task;
- entender objetivo e escopo via Briefing;
- entender decomposicao planejada via TaskBlocks;
- entender estrategia planejada via ExecutionPlan;
- checar gates vigentes como parte do contexto;
- identificar gates obsoletos por contagem;
- preparar analise read-only.

Uso proibido:

- tratar `readiness` como permissao direta para executar;
- tratar `execution_strategy + continue` como autorizacao para alterar codigo;
- tratar `risk + continue` como aprovacao operacional de execucao;
- tratar `execution_readiness.is_candidate=true` como permissao para executar;
- operar Git apenas porque `has_active_execution_strategy_continue=true`;
- executar comando destrutivo sem gate/service proprio;
- iniciar agente executor sem politica explicita de Execution Plane;
- ignorar gates oficiais porque o contexto "parece pronto".

Regra para agentes futuros:

```text
Task Context Object pode alimentar decisao.
Task Context Object nao concede autoridade operacional.
```

Toda action futura deve passar por services e gates proprios.

---

## 8. Limitacoes Atuais

O Task Context Object atual e uma fundacao. Ele ainda nao possui:

- versionamento completo de snapshot por revisao de artefato;
- registro de quais revisoes foram usadas por cada `GateDecision`;
- autoria real de usuario, autenticacao e autorizacao;
- runtime de execucao;
- agentes executores reais;
- Git operacional;
- filas ou workers;
- memoria vetorial.

Consequencias praticas:

- para dados novos, a decisao vigente e indicada por `GateState`;
- para dados antigos sem `GateState`, o contexto usa fallback para a ultima decisao active;
- `context_snapshot_hash` permite comparar conteudo de snapshots sem comparar o JSON inteiro, e as revisoes de Briefing/TaskBlocks/ExecutionPlan ajudam a identificar a versao formal dos artefatos no contexto;
- readiness e uma conveniencia de leitura, nao uma autorizacao.

---

## 9. Relacao com TASK_LIFECYCLE_AND_GATE_CONTRACT

`docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md` define a direcao maior do ciclo de vida:

```text
Task -> Briefing -> Gates -> Context -> Execution Plan -> Approval/Readiness -> Execution -> Review -> Delivery
```

Este documento formaliza a primeira implementacao concreta do "Context" no runtime atual.

Alinhamentos com o lifecycle contract:

- o contexto e montado pelo backend;
- o contexto e derivado de dados persistidos;
- o contexto separa planejamento de execucao;
- `GateDecision` continua sendo historico;
- gates ativos sao usados como leitura vigente temporaria;
- gates obsoletos continuam preservados;
- nao ha Execution Plane real;
- agentes e Git continuam fora do runtime ativo.

Diferencas em relacao ao modelo futuro recomendado:

- ha `GateState` minimo com estado `active` ou `missing`;
- ha `revision` minima para Briefing, TaskBlocks e TaskExecutionPlan, mas ainda nao ha historico completo de revisoes;
- `context_snapshot_hash` nao substitui revision/versioning completo;
- ainda nao ha policy/prompt/provider metadata por gate;
- ha `execution_readiness` formal como read model informativo, mas ainda nao ha autorizacao operacional, approval gate ou Execution Plane real.

Portanto, este contrato deve ser lido como o read model atual do Task Core, nao como a arquitetura final de agentes e execucao.

---

## 10. Exemplos de Uso

### 10.1 UI Operacional

A UI pode chamar:

```http
GET /tasks/{task_id}/context
```

para renderizar uma tela consolidada com:

- dados do Project;
- dados da Task;
- Briefing atual;
- gates vigentes;
- contagem de gates obsoletos;
- blocos planejados;
- plano de estrategia;
- flags de readiness.

A UI nao deve inferir permissoes destrutivas apenas pelo contexto.

Para liberar acoes de planejamento posteriores, a UI deve usar a leitura vigente de `active_gates` e `readiness`. Ela nao deve usar o historico bruto de `/gate-decisions`, pois ele pode conter decisoes `superseded` que existem apenas para auditoria.

### 10.2 Auditoria e Debug

Um engenheiro pode usar o contexto para responder rapidamente:

- existe Briefing?
- o Briefing vigente foi validado?
- existem TaskBlocks?
- a decomposicao vigente ainda esta ativa?
- existe ExecutionPlan?
- a estrategia vigente ainda esta ativa?
- quantos gates foram superseded por mudancas recentes?

Para investigar causas e motivos detalhados, o engenheiro deve consultar tambem:

```http
GET /tasks/{task_id}/gate-decisions
```

Para trilha operacional de mudancas relevantes, consultar:

```http
GET /tasks/{task_id}/events
```

### 10.3 Prompt Assembly Futuro

Um futuro montador de prompt pode usar o contexto como base para um prompt read-only:

- `task.title`;
- `task.original_request`;
- `briefing.objective`;
- `briefing.included_scope`;
- `briefing.acceptance_criteria`;
- `task_blocks`;
- `execution_plan`;
- `active_gates`;
- `readiness`.

Esse uso deve excluir segredos e nao deve transformar contexto em permissao de execucao.

### 10.4 Review Antes de Execucao

Antes de qualquer Execution Plane futuro, o contexto pode servir como checklist humano:

- Briefing vigente existe?
- Decomposition vigente existe?
- Execution Strategy vigente existe?
- Risk vigente existe?
- `execution_readiness.is_candidate` esta coerente com os gates vigentes?
- ha gates superseded que indicam mudanca recente?
- TaskBlocks e ExecutionPlan ainda batem com o que sera executado?

Mesmo nesse caso, `execution_readiness` nao e autorizacao operacional. A execucao futura deve exigir gate/service proprio de approval, policy e execution plane.

O contrato P25 do Execution Plane fica em
`docs/EXECUTION_PLANE_CONTRACT.md`. Ele define que `TaskContext` pode ser input
read-only para uma futura `ExecutionRequest` ou `ExecutionOperation`, mas nao
concede authority operacional, nao cria operation e nao permite que
`execution_readiness` vire autorizacao.

O contrato P26 de approval fica em `docs/APPROVAL_GATE_CONTRACT.md`. O
`TaskContext` pode alimentar o service avaliativo de eligibility de
`execution_approval`, mas gates superseded, readiness e execution_readiness nao
concedem approval por si so.

---

## 11. Contrato Resumido

O Task Context Object e:

- read-only;
- consolidado;
- derivado do banco;
- orientado a UI, auditoria, debug e futuros prompts;
- limitado ao Task Core atual.

O Task Context Object nao e:

- GateState;
- historico completo;
- autorizacao de execucao;
- executor;
- agente;
- provider IA;
- workflow de Git;
- fila;
- worker.

Regra final:

```text
Use o contexto para entender a Task.
Use services e gates para alterar ou executar qualquer coisa.
```
