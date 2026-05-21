# Execution Plane Contract

Status: contrato P25 evoluido; Runtime Alpha e delivery local controlado ativos  
Escopo: ForgeDesk / Task Core / Control Plane / Runtime Alpha / Patch/Application/Git local  
Data de referencia: 2026-05-19

## Objetivo

Este documento define a linguagem e os limites do Execution Plane incremental do
ForgeDesk.

Historico P25: Execution Plane e apenas contrato e modelo conceitual. Ele nao executa codigo,
nao altera arquivos, nao opera Git, nao chama agentes, nao cria fila, nao inicia worker
e nao agenda scheduler. Esse texto permanece como referencia do baseline antigo.

Atualizacao Runtime Alpha: o projeto agora possui execution runtime minimo para
diagnostico `read_only` em sandbox. Esse alpha cria attempt/result/log/artifact e
invoca apenas `diagnostic_agent`. Ele nao executa shell, nao altera arquivos do
projeto real, nao opera Git, nao cria fila/worker/scheduler e nao aplica patch.

Atualizacao Blocos 6 a 10: o projeto possui fluxo controlado de proposal,
review, aplicacao local e GitDelivery local. Esse fluxo nao amplia Runtime Alpha:
ele e separado, exige proposal aceita, approval explicito, stale check,
validacao de paths, artifacts e logs/metadata. Git e permitido apenas no
`GitDeliveryService`, depois de PatchApplication aplicada, para branch local e
commit local dos paths aprovados. Nao ha push, PR remoto, merge automatico,
deploy, shell livre, worker, scheduler ou provider runtime.

Atualizacao Governed Local Delivery Alpha: o fluxo local ganhou read model de
lineage governado, checks locais internos allowlisted, rollback pos-commit local
por commit de revert controlado e readiness preview para PR remoto. Essas
capacidades nao abrem shell livre, nao aceitam comando arbitrario, nao fazem
push, nao abrem PR remoto e nao executam deploy.

## Definicao

Execution Plane sera a camada futura que representara, auditara e controlara
operacoes tecnicas subordinadas a uma Task.

Ele devera existir somente depois que authority, approval, policy, dry-run,
sandbox, rollback e observability estiverem fechados por contrato e teste.

Historicamente, o runtime ativo continuava sendo:

```text
Task Core / Control Plane
```

e nao:

```text
Execution Plane runtime
```

Hoje existe Runtime Alpha restrito e delivery local controlado, nao um
Execution Plane amplo.

## Separacao De Artefatos

### TaskExecutionPlan

`TaskExecutionPlan` existe hoje e permanece artefato de planejamento.

Ele descreve estrategia, papeis futuros, ordem de blocos, riscos e se ha
necessidade declarada de aprovacao humana. Ele nao cria request, nao cria
operation, nao cria attempt, nao cria result, nao chama agente e nao executa
nada.

### ExecutionRequest

`ExecutionRequest` sera uma intencao futura de solicitar preparacao de execucao.

Ela devera apontar para uma Task, para um contexto aprovado e para uma classe de
acao pretendida. Em P25, ela e apenas entidade conceitual; nao ha tabela, schema
ativo, endpoint ou command model para cria-la.

### ExecutionOperation

`ExecutionOperation` sera o envelope auditavel de uma operacao tecnica futura.

Ela devera registrar a acao pretendida, policy avaliada, approval vigente,
context hash, dry-run associado e estado nao destrutivo. Em P25, ela nao existe
como modelo ativo e nao substitui `TaskEvent`.

### ExecutionAttempt

`ExecutionAttempt` sera uma tentativa futura de runtime quando um executor real
existir.

Ela so pode existir depois de haver runtime seguro. Em P25, qualquer attempt e
fora de escopo. Runtime Alpha introduz attempt somente para diagnostico read-only
em sandbox.

### ExecutionResult

`ExecutionResult` sera o resultado futuro de um attempt, ainda separado da
aprovacao da Task.

Um result tecnico futuro nao podera aprovar entrega por si so. Review contra
briefing e plano continuara pertencendo ao ForgeDesk.

### ExecutionArtifact

`ExecutionArtifact` sera uma referencia futura para saidas auditaveis de uma
operation ou result.

Exemplos conceituais: resumo de diff, relatorio de teste, referencia de log,
evidencia de review. Em P25, nenhum artifact operacional e produzido. Runtime
Alpha produz apenas artifacts seguros de contexto, metadata e diagnostico.

### ExecutionLogRef

`ExecutionLogRef` sera uma referencia futura para logs seguros.

Ele nao deve conter segredo, payload bruto de provider, prompt completo, headers,
tokens, DSN, API key ou conteudo sensivel. Em P25, e apenas conceito.

## Estados Conceituais

Estados nao-runtime aceitaveis como linguagem contratual futura:

- `draft`: operacao ainda esta sendo preparada.
- `requested`: uma intencao futura foi registrada.
- `approved_for_planning`: approval permite preparar planejamento operacional,
  nao executar.
- `blocked`: ha blocker contratual, de policy, gate, risco ou contexto.
- `cancelled`: request ou operation futura foi cancelada.

Estados runtime ficam reservados para milestone futuro e nao devem ser
implementados no P25:

- `queued`;
- `running`;
- `completed`;
- `failed`;
- `needs_review`.

Esses estados nao devem entrar em `Task.status` nem `TaskExecutionPlan.status`.
Estados operacionais pertencem aos artefatos especificos ja existentes
(`ExecutionAttempt`, `PatchProposal`, `PatchApplication`, `AgentAssignment` e
`GitDelivery`) e aos registros auxiliares (`LocalCheckRun`,
`GitDeliveryRollback`) e devem continuar presos aos seus contratos de sandbox,
staleness, approval, rollback e auditoria.

## Relacao Com Task

`Task` continua sendo a unidade central de trabalho.

`Task.status` continua macroestado do produto. Ele nao deve virar status de
operation tecnica. Estados como `executing`, `reviewing`, `fixing` ou
`delivered` so podem ser adicionados se houver contrato explicito que preserve
a separacao entre task, runtime, review, aplicacao e delivery.

Uma ExecutionOperation futura deve ser subordinada a uma Task. Ela nao pode
substituir Task, GateState, GateDecision, TaskContext ou TaskEvent.

## Relacao Com TaskContext

`TaskContext` e input read-only para decisoes futuras.

Ele pode fornecer:

- dados da Task e Project;
- Briefing vigente;
- TaskBlocks atuais;
- TaskExecutionPlan atual;
- active gates vigentes;
- superseded gates summary;
- readiness e execution_readiness;
- context snapshot hash para auditoria.

`TaskContext` nao concede autoridade operacional. `host_path` e
`container_path` continuam informativos e nao permitem ler, escrever, executar
ou operar Git.

## Relacao Com execution_readiness

`execution_readiness` e checklist informativo.

Mesmo quando `execution_readiness.is_candidate = true`, isso nao aprova
execucao, nao cria operation, nao chama agente, nao habilita Git, nao altera
Task.status e nao libera permissao destrutiva.

`execution_readiness.has_policy_clearance` permanece separado de qualquer
approval operacional. Readiness nunca deve ser usada como autoridade unica.

## Relacao Com Risk Gate

O gate `risk` continua controle de seguranca e planejamento.

`risk + continue` registra apenas que o validador minimo nao encontrou sinal
bloqueante no contexto atual. Ele nao e approval de execucao, nao libera
Execution Plane, nao permite comandos, nao permite Git e nao autoriza alteracao
de arquivos.

## Relacao Com Permission / Safety Policy

`PermissionPolicyService` continua preview avaliativo.

O P29 detalha a matriz de tool permissions em:

```text
docs/TOOL_PERMISSION_MATRIX.md
```

Policy preview classifica uma acao hipotetica. Ele nao executa tool, nao altera
arquivo, nao cria job, nao cria GateDecision, nao cria TaskEvent e nao muda
Task.status.

Acoes destrutivas futuras devem exigir approval, policy compativel, sandbox,
logging e rollback antes de qualquer runtime.

## Relacao Com Approval Gate

O contrato formal do Approval Gate foi definido no P26 em:

```text
docs/APPROVAL_GATE_CONTRACT.md
```

O nome canonico do gate futuro e `execution_approval`. Ele deve ser separado de:

- `execution_readiness`;
- `risk + continue`;
- policy preview;
- `TaskExecutionPlan.human_approval_required = false`;
- UI;
- registry de agentes.

No P26, approval e apenas eligibility preview para planejamento. Ele nao cria
operation, nao dispara runtime e nao executa automaticamente. Execution Plane so
podera executar no futuro depois de approval explicito, policy compativel,
dry-run revisado, sandbox e rollback.

## Relacao Com Execution Request / Operation Model

O contrato de request/operation foi definido no P27 em:

```text
docs/EXECUTION_OPERATION_MODEL.md
```

P27 tambem permanece contratual. Ele define `ExecutionRequest`,
`ExecutionOperation`, `ExecutionAttempt` e `ExecutionResult` como linguagem e
modelo futuro, sem tabela ativa, rota ativa, fila, worker, scheduler ou runtime.

## Relacao Com Futuro Dry-Run

O dry-run planner foi definido no P28 em:

```text
docs/DRY_RUN_EXECUTION_PLANNER.md
```

Dry-run produz preview deterministico de passos, ferramentas, permissoes e
blockers.

Dry-run nao e execucao. Ele nao deve tocar arquivos, rodar testes, chamar
agente, operar Git, criar worker, criar fila ou alterar status da Task.

## Relacao Com Observability

`TaskEvent` continua trilha operacional leve e nao fila.

`GateDecision` continua historico/auditoria e nao job.

Logs futuros de Execution Plane deverao ser referencias seguras. Eles nao devem
expor segredo, prompt completo, payload bruto, headers, token, DSN ou conteudo
sensivel.

## Invariantes Historicas De Nao Execucao Do P25

P25 nao criava:

- executor;
- shell runner;
- Git operacional;
- agente executor;
- fila;
- worker;
- scheduler;
- endpoint de executar;
- endpoint de request/operation ativa;
- schema ativo de operation;
- migration;
- sandbox operacional;
- rollback operacional.

P25 tambem nao altera:

- `Task.status`;
- `TaskExecutionPlan.status`;
- contratos ativos de GateDecision;
- registry como catalogo read-only;
- policy preview como avaliacao read-only.

## Criterio Para Milestones Futuros

Antes de qualquer execucao real futura, devem existir pelo menos:

- Approval Gate formal;
- Execution Request / Operation Model auditavel;
- dry-run planner deterministico;
- tool permission matrix conservadora;
- pre-execution review checklist;
- sandbox definido;
- rollback/containment definido;
- observability segura;
- regras de segredo;
- decisao explicita para abrir runtime.

Regra final:

```text
TaskExecutionPlan planeja.
ExecutionRequest solicita preparacao governada.
ExecutionOperation audita uma operacao governada.
ExecutionAttempt existe apenas no Runtime Alpha read-only.
ExecutionResult nao aprova entrega sozinho.
PatchApplication e GitDelivery sao fluxos separados e controlados.
LocalCheckRun e check allowlisted, nao shell runner.
Remote PR readiness e preview, nao push/PR remoto.
```

## Relacao Com Pre-Execution Checklist

O P30 consolidou os contratos em:

```text
docs/PRE_EXECUTION_REVIEW_CHECKLIST.md
```

O checklist verifica gates, approval, policy, context hash, dry-run, sandbox,
rollback, observability e secret handling. Ele nao cria approval, nao cria
operation e nao executa nada.
