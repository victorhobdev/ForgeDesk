# Current State

Status: documento operacional vivo
Escopo: ForgeDesk / Task Core / Control Plane / Runtime Alpha / Default Autonomous Agent / delivery local controlado
Data de referencia: 2026-05-20

Leitura guiada recomendada: `docs/FEATURE_DEVELOPMENT_USE_CASE_FLOW.md`
descreve o caso de uso padrao de desenvolvimento de feature de ponta a ponta,
incluindo as partes implementadas hoje e as ausencias deliberadas.

## Resumo Executivo

ForgeDesk hoje e um Task Core / Control Plane com Runtime Alpha read-only, fluxo
local controlado de proposta/revisao/aplicacao e a primeira fatia do
`Default Autonomous Agent Runtime`. A direcao de produto mudou: o agente
desenvolvedor autonomo passa a ser o modo padrao para localhost/projetos de
teste, com governanca como audit trail e controle de dano em vez de aprovacao
manual em toda microetapa.

O runtime ativo registra projetos, tasks, briefing, gates de planejamento, artefatos de planejamento, contexto consolidado, eventos, snapshots, idempotencia basica, intencoes de execucao planning-only, attempts/results/logs/artifacts do Runtime Alpha, PatchProposal, PatchApplication, PatchReview, AgentAssignment/AgentConflict, GitDelivery local, LocalCheckRun allowlisted e GitDeliveryRollback local.

Runtime Alpha continua limitado a diagnostico `read_only` em sandbox temporario. Ele executa apenas ferramentas internas allowlisted e o `diagnostic_agent`. Ele nao altera arquivos do projeto real, nao roda shell, nao opera Git, nao acessa rede, nao acessa secrets e nao aplica patch.

Default Autonomous Agent Runtime possui M10.1 ativo em
`POST /tasks/{task_id}/autonomous-agent/invocations`. Ele carrega TaskContext,
descobre arquivos candidatos, le arquivos relativos ao projeto, planeja,
escreve arquivos dentro do projeto quando configurado, roda command runner
allowlisted com `cwd` controlado, registra diff/logs/artifacts, executa loop
limitado de retry/review e atualiza o Guided Delivery Flow. Ele nao e shell
livre, nao faz deploy e bloqueia provider real sem credencial/client.

Mudancas reais entram por um fluxo separado e controlado:

- PatchProposal registra unified diff como artifact persistente e nao aplica nada;
- PatchReview usa `reviewer_agent` deterministico/local para revisar proposal e emitir decisao estruturada;
- PatchApplication aplica somente proposal aceita, com aprovacao explicita, stale check, validacao de paths, backup e rollback auditavel por arquivo;
- AgentAssignment/AgentConflict modela ownership sequencial por path/task block/capability, expoe `effective_stale`, registra decision lineage e bloqueia conflitos por path, task block ou capability apenas para assignments do contexto atual;
- GitDelivery cria branch local e commit local somente apos PatchApplication aplicada, sem push, PR remoto ou deploy;
- LocalCheckRun executa apenas checks internos allowlisted, sem shell livre e sem comando arbitrario;
- GitDeliveryRollback cria commit local de revert com aprovacao explicita, sem `git reset`, push, PR remoto ou deploy;
- Remote PR readiness preview avalia preparo local forte para PR remoto sem
  executar push ou abrir PR;
- RemotePullRequest prepare registra uma intencao auditavel para PR remoto
  futuro sem chamar remoto;
- Remote PR validate-remote executa consultas read-only GitHub-first para
  validar repositorio, credencial, permissao inferida, target branch e conflito
  de source branch, sempre sem mutar remoto;
- Remote PR controlled push executa `git push` governado como etapa separada,
  com confirmacao especifica, refspec unica, audit artifact e sem criar PR;
- Remote PR creation cria PR remoto real via API GitHub-first somente apos
  `push_status = pushed`, com confirmacao especifica, artifact auditavel,
  token apenas em memoria e sem deploy;
- Remote PR status sync consulta PR remoto ja criado de forma read-only,
  persistindo estado, merged flag informativa, reviews/checks resumidos e
  snapshot remoto sem mutar provider;
- Guided Delivery Flow expoe read model ampliado e UI minima segura de fluxo
  guiado, sem merge/deploy/shell livre e sem executar mutacoes remotas novas.
- Remote PR reconciliation inspeciona branch remota residual de forma read-only
  e permite resolucao manual auditavel, sem apagar branch remota
  automaticamente.
- Audit Retention Policy expoe `GET /audit-retention/policy` para inventariar
  registros criticos, ausencia de DELETE operacional, ausencia de cleanup
  automatico e risco conhecido de cascade sem alterar FKs historicas.
- Provider Runtime Agent Alpha expoe `POST /provider-runtime-agent/invocations` com
  output estruturado, bloqueio sem credencial/client, sanitizacao de segredo e
  review obrigatorio antes de qualquer mudanca.
- Default Autonomous Agent Runtime expoe
  `POST /tasks/{task_id}/autonomous-agent/invocations` como agente padrao,
  com planner rapido, file discovery, escrita de arquivo controlada, command
  runner allowlisted, retry decision, review leve, final result,
  artifacts/logs/diff e integracao com Guided Delivery Flow.
- Merge Governance expoe `GET /remote-prs/{remote_pr_id}/merge-readiness`
  com preflight forte e `POST /remote-prs/{remote_pr_id}/merge` para merge
  remoto governado `squash`, com confirmacao explicita, provider GitHub-first,
  audit artifact e deploy desabilitado.
- Deploy Governance possui contrato inicial em
  `docs/DEPLOY_GOVERNANCE_CONTRACT.md`; deploy segue sem endpoint/provider.

Nao existe no runtime ativo:

- shell livre;
- comando arbitrario;
- deploy;
- fila, worker ou scheduler;
- provider runtime agent amplo ou com aplicacao direta de mudanca;
- review automatico amplo com LLM;
- multiagente distribuido ou concorrente;
- autorizacao operacional para acoes destrutivas.

## Fonte de Verdade Atual

O contrato operacional vigente e:

```text
Task.status = macroestado da Task
GateState = estado vigente operacional por gate
GateDecision = historico/auditoria
TaskContext = read model consolidado
TaskEvent = trilha operacional/auditoria leve
readiness = leitura derivada informativa
ExecutionApprovalRecord/ExecutionRequest/ExecutionOperation = intencao auditavel planning-only
ExecutionAttempt/ExecutionResult/ExecutionLog/ExecutionArtifact = Runtime Alpha read-only auditavel
PatchProposal/PatchReview/PatchApplication = proposta, revisao e aplicacao local controlada
AgentAssignment/AgentConflict = coordenacao sequencial, ownership ampliado e decision lineage
GitDelivery = branch/commit local controlado; push remoto existe apenas via RemotePullRequest controlado
LocalCheckRun = checks locais allowlisted e auditaveis, sem shell livre
GitDeliveryRollback = rollback pos-commit local por revert commit controlado
RemotePullRequest = preparacao, snapshot read-only, push controlado, criacao de PR remoto, status sync read-only, reconciliacao manual/read-only e merge governado sem deploy
GovernedDeliveryLineage = read model read-only do fluxo task -> runtime -> patch -> git
GuidedDeliveryFlow = read model read-only ampliado + UI minima segura
AuditRetentionPolicy = read model read-only de registros criticos e risco de cascade
ProviderRuntimeAgentRun = output estruturado de provider, sem aplicacao direta
DefaultAutonomousAgentInvocation = M10.1 do agente padrao com planner, file discovery, loop coder/retry/review, escrita/comando allowlisted dentro do projeto
RemotePrMergeReadiness = read model read-only de preflight forte; merge_enabled=true somente quando M8.1 permite merge governado
```

`Task.status` permanece propositalmente pequeno nesta fase:

```text
received
qualifying
ready_for_briefing
briefing_ready
blocked
needs_human
cancelled
```

Estados como `decomposition_ready`, `strategy_ready` e `planning_ready` nao estao persistidos. A granularidade fina de planejamento vem de `GateState`, `TaskContext.active_gates` e `TaskContext.readiness`.

## Lifecycle Atual

Fluxo ativo:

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
  -> Execution Intent persistence, planning-only
```

Esse fluxo registra e valida planejamento, pode persistir intencao auditavel e
pode executar Runtime Alpha read-only quando a intencao estiver current. O fluxo
conservador ainda aplica mudancas via PatchProposal -> PatchReview ->
PatchApplication aprovado -> GitDelivery local opcional. A partir de M10, o
modo padrao tambem pode aplicar edicoes diretas controladas pelo
Default Autonomous Agent Runtime, com path guard, command runner allowlisted,
logs, artifacts e diff. Runtime Alpha em si continua sem alterar arquivos de
projeto, sem rodar comandos e sem operar Git.

## GateState e GateDecision

`GateState` e a fonte vigente operacional entre gates.

Services de dominio devem consultar `GateState` para decidir se o proximo gate de planejamento pode ser chamado. A UI deve preferir `/tasks/{task_id}/context`, especialmente `active_gates` e `readiness`, para mostrar a situacao atual.

`GateDecision` e historico/auditoria.

Historico bruto pode conter decisoes `superseded`. Uma decisao antiga de `decomposition + continue` nao libera strategy se o `GateState` vigente nao aponta mais para ela. O mesmo vale para `briefing` e `execution_strategy`.

## Readiness e Context

`TaskContext` e somente leitura.

Ele nao:

- cria `GateDecision`;
- altera `Task.status`;
- chama provider;
- chama agente;
- executa codigo;
- opera Git;
- cria fila ou worker.

`readiness` e informativo. Ele ajuda UI, auditoria e debug a entenderem se existem artefatos e gates vigentes. Ele nao e autorizacao operacional e nao permite execucao futura por si so.

`execution_readiness` e um checklist derivado para futura execucao. Ele informa se a Task e candidata informativa com briefing, decomposition, execution strategy e risk vigentes, alem de execution plan existente.

Mesmo quando `execution_readiness.is_candidate = true`, isso nao executa nada e nao concede autorizacao operacional. `has_policy_clearance` permanece `false` ate existir uma camada futura de approval/policy operacional.

## Permission / Safety Policy

No P22 existe um preview read-only de politica, expandido pela matriz P29:

```http
POST /tasks/{task_id}/permission/preview
```

Ele classifica acoes futuras como `read_only`, `write_project_files`, `run_tests`, `run_commands`, `git_branch`, `git_commit`, `git_push` e `deploy`.

O preview nao executa nada. Ele nao chama shell, nao chama Git, nao altera arquivo, nao cria evento e nao muda status. Readiness nao concede permissao; acoes destrutivas exigem approval/gate/service futuro.

A versao ativa da matriz e `p29-tool-permission-matrix-v1`. O response expõe
os flags de sandbox, logging, rollback, dry-run e runtime atual. Classes
desconhecidas ficam bloqueadas por default.

## Patch, Review, Aplicacao e Delivery Local

Blocos 6 a 10 estao implementados no backend como fatias verticais minimas e
conservadoras.

### PatchProposal

`POST /execution-attempts/{attempt_id}/patch-proposals` registra unified diff
como artifact persistente fora do sandbox temporario. A proposta fica vinculada
a task, project, request, operation, attempt, result, artifact e `context_hash`.
Ela valida tamanho, quantidade de arquivos, paths relativos, traversal, symlink
escape quando o ambiente permite, allowed paths e staleness. Ela nao aplica
patch e nao altera o working tree.

### PatchReview

`POST /patch-proposals/{proposal_id}/reviews` executa `reviewer_agent`
deterministico/local. Ele revalida escopo/staleness, grava artifact de review e
move a proposal para `accepted_for_application_later`, `needs_review`,
`rejected` ou `stale`. Ele nao chama provider externo, nao aplica patch, nao
opera Git e nao roda shell.

### PatchApplication

`POST /patch-proposals/{proposal_id}/applications` exige:

- proposal em `accepted_for_application_later`;
- aprovacao explicita;
- `context_hash` atual igual ao da proposal;
- artifact do diff com hash preservado;
- paths dentro do escopo aprovado.

A aplicacao usa parser interno de unified diff, sem Git como mecanismo de
aplicacao. Antes de escrever, grava backup persistente. Em falha, faz rollback
automatico dos arquivos planejados. `POST /patch-applications/{application_id}/rollback`
faz rollback explicito de uma aplicacao aplicada e grava report por arquivo. Se
a restauracao falhar depois de alguns arquivos, a aplicacao fica
`rollback_partial`; se falhar antes de restaurar qualquer arquivo, fica
`rollback_failed`. Esses estados nao sao sucesso total e permanecem vinculados a
`rollback_artifact_id`.

### AgentAssignment / AgentConflict

`POST /tasks/{task_id}/agent-assignments` cria ownership sequencial por path,
task block ou capability. Dois assignments ativos nao podem possuir o mesmo
path, task block ou capability sem gerar `AgentConflict`. Cada assignment expoe
`current_context_hash`, `effective_stale` e metadata `decision_lineage`;
assignment stale permanece auditavel, mas nao deve ser usado como ownership
operacional sem revalidacao. Assignment e fail-closed por role/capability e
aceita `diagnostic_agent:diagnose`, `reviewer_agent:review`,
`coordinator_agent:coordinate` e `provider_runtime_agent:structured_review`.
Nao ha scheduler, concorrencia distribuida, worker, queue ou autonomia ampla.

### GitDelivery

`POST /patch-applications/{application_id}/git-deliveries` cria branch local e
commit local apenas para paths da `PatchApplication` aplicada. Ele bloqueia se
existirem dirty paths fora do escopo. Nao faz push, nao cria PR remoto, nao faz
merge e nao faz deploy. PR remoto permanece pendente de credencial/ambiente e
aprovacao explicita futura.

`POST /git-deliveries/{delivery_id}/rollback` executa rollback pos-commit local
como commit de revert, exige aprovacao explicita, bloqueia contexto stale,
valida branch registrada, valida paths do commit original e registra artifact de
report. Ele nao usa `git reset`, nao faz push, nao cria PR remoto e nao faz
deploy. Reaplicacao de rollback ja revertido e bloqueada com trilha auditavel.
Se o revert falhar e `git revert --abort` tambem falhar, o rollback fica
`failed`, registra `manual_cleanup_required = true` e novos rollbacks para o
mesmo delivery ficam bloqueados ate resolucao manual futura.

`GET /git-deliveries/{delivery_id}/remote-pr-readiness` e preview read-only no
escopo `local_preflight_only`. Ele verifica branch/commit local, branch corrente,
commit no HEAD da branch, review aprovada, checks locais, staleness, cleanup
manual pendente, rollback inconsistente, remote name, remote URL sanitizada,
target branch e presenca/configuracao booleana de credencial (`GITHUB_TOKEN` ou
`GH_TOKEN`) sem expor valor. Ele nao chama rede automaticamente, nao executa
push e nao abre PR. Quando existir snapshot de validacao remota read-only, ele
reflete `credential_validated_remotely`, `remote_permission_validated`,
`target_branch_validated_remotely`, `source_branch_conflict_checked`,
`remote_validation_scope` e `remote_validation_status`.

`POST /git-deliveries/{delivery_id}/remote-prs/prepare` cria
`RemotePullRequest` como registro preparatorio. O endpoint valida o readiness,
persiste `readiness_snapshot`, `remote_name`, `remote_url_sanitized`,
`source_branch`, `target_branch`, `commit_sha` e flags de credencial sem segredo.
Ele retorna `calls_remote = false`, `push_performed = false`,
`pr_created = false`, `credential_validated_remotely = false` e
`remote_permission_validated = false`. Status possiveis nesta etapa:
`blocked` ou `ready_for_remote_creation`.

`POST /git-deliveries/{delivery_id}/remote-prs/validate-remote` executa somente
consultas read-only de provider. A implementacao atual e GitHub-first e usa
apenas `GET` na API para validar repositorio acessivel, credencial aceita,
permissao inferida, target branch remota e existencia da source branch remota.
Ele persiste `remote_validation_snapshot` sanitizado em `RemotePullRequest`.
Se a API nao provar permissao sem mutacao, registra
`remote_permission_status = unknown_without_mutation` e nao marca permissao
como validada. O endpoint retorna `mutates_remote = false`,
`push_performed = false` e `pr_created = false`.

`POST /remote-prs/{remote_pr_id}/push` executa push remoto controlado. O
endpoint exige `RemotePullRequest` preparado, validacao remota read-only
recente, credencial/permissao/target/source validados, `GitDelivery` committed,
review/checks/lineage atuais, ausencia de cleanup manual e confirmacao
especifica contendo remote PR, delivery, commit, source branch, target branch e
remote name. O preflight tambem bloqueia se `GitDelivery.changed_paths` sair do
escopo de `PatchApplication.changed_paths`, ou se remote/branch/commit/URL
divergirem do snapshot validado. Ele executa uma unica refspec via
`git push --porcelain`, sempre com `shell=False`, `cwd` controlado, timeout e
output limitado. Ele nao faz force push, nao envia tags, nao envia multiplas
refs, nao cria PR, nao faz merge e nao faz deploy. Falhas incertas ou branch
remota residual marcam `manual_cleanup_required = true`.

`POST /remote-prs/{remote_pr_id}/create-pr` cria PR remoto real como etapa
separada apos push controlado bem-sucedido. O endpoint exige
`push_performed = true`, `push_status = pushed`, `remote_branch` e
`remote_commit_sha` coerentes, validacao remota read-only recente, permissao
comprovada, review/checks/lineage atuais e confirmacao especifica com branch,
commit, target branch e provider. A implementacao e GitHub-first por API, usa
token apenas em memoria, grava `remote_pr_creation_report`, `provider`,
`pr_created_at`, URL, numero, ID remoto, titulo e `pr_creation_status`. Ela nao
usa shell/CLI para criar PR, nao faz merge e nao faz deploy.

`POST /remote-prs/{remote_pr_id}/refresh-status` consulta provider remoto em
modo read-only apos PR criado. Ele exige PR persistido com numero/ID/URL,
credencial configurada e ausencia de cleanup manual. A implementacao usa
GitHub API apenas com `GET`, persiste `pr_remote_state`, `pr_merged`,
`pr_review_status`, `pr_checks_status`, `pr_status_snapshot` e
`pr_status_checked_at`, retorna `mutates_remote = false` e nao faz merge,
review mutavel, deploy, shell ou CLI.

`POST /remote-prs/{remote_pr_id}/merge` executa merge remoto governado em M8.1.
Ele exige readiness forte, status remoto recente, PR aberto e nao draft,
reviews/checks aprovados, mergeability comprovada, lineage/local checks atuais,
ausencia de cleanup pendente, confirmacao especifica e metodo `squash`. A
implementacao usa API GitHub-first, grava `remote_pr_merge_report`,
`merge_status`, `merge_method`, `merge_commit_sha`, `merged_at` e snapshot
sanitizado. Ela nao usa shell/CLI, nao faz push adicional e nao faz deploy.

### Audit Retention

`docs/AUDIT_RETENTION_POLICY.md` define os registros criticos de auditoria do
milestone. Nao ha endpoints operacionais de delete para audit records, nao ha
cleanup automatico e artifacts criticos persistentes usam
`cleanup_eligible = false`. As FKs atuais ainda possuem cascades em varios
relacionamentos; por isso qualquer delete administrativo futuro precisa
preservar snapshot/export auditavel antes de remover pais como task ou project.

### Governed Delivery Lineage

`GET /tasks/{task_id}/governed-delivery-lineage` expoe um grafo read-only do
milestone `Governed Local Delivery Alpha`. O read model mostra attempts,
results, artifacts, proposals, reviews, applications, assignments, conflicts,
git deliveries, local checks e rollbacks quando existirem. Ele nao cria acao,
nao aplica patch, nao roda shell e nao opera Git.

`GET /tasks/{task_id}/guided-delivery-flow` expoe o proximo passo permitido no
fluxo, com blockers, warnings, referencias, lineage resumido, artifacts/logs
recentes, status de Default Autonomous Agent, PatchProposal, PatchReview,
PatchApplication, LocalCheckRun, GitDelivery, RemotePullRequest, push, criacao
de PR e snapshot remoto de reviews/checks quando existir. A fatia atual cobre
default autonomous agent, runtime, proposal/review/application, checks,
GitDelivery, remote prepare/validate/push, create-pr, status sync e
monitoramento.

O endpoint e read-only: nao chama provider, nao roda shell, nao opera Git, nao
agenda worker e nao executa a acao sugerida. A UI exibe uma secao Guided
Delivery Flow com progresso, estado atual, proximo passo, blockers, warnings,
ultimos artifacts/logs e PR remoto quando existir. A unica acao operacional
integrada na UI nesta fatia e refresh read-only do status do PR remoto quando
o backend retornar essa acao como disponivel. A UI nao exibe controles de
merge, deploy, shell livre, worker, scheduler ou queue.

### Local Checks

`POST /patch-applications/{application_id}/local-checks` e
`POST /git-deliveries/{delivery_id}/local-checks` executam apenas checks
internos allowlisted. Checks atuais:

- `patch_application_artifacts_intact`;
- `patch_application_scope_intact`;
- `git_delivery_scope_intact`.

Nao ha shell livre, comando arbitrario, rede, secrets, worker ou scheduler. Cada
check persiste `LocalCheckRun` e artifact `local_check_report` com hash,
tamanho, tipo e politica de retencao.

### Artifact Lifecycle

Artifacts persistentes de patch proposal, review, application, backup e
rollback ficam em `~/.forgedesk/artifacts` por padrao, com metadata de
`artifact_type`, `created_at`, `retention_policy`, `cleanup_eligible`,
`size_bytes` e `content_hash`. O contrato detalhado esta em
`docs/ARTIFACT_LIFECYCLE_CONTRACT.md`.

Artifacts do sandbox do Runtime Alpha continuam temporarios e marcados como
`cleanup_eligible = true`. Nao ha cleanup automatico, worker ou scheduler para
artifacts criticos.

`read_only` continua sendo a unica classe permitida no Runtime Alpha. O Default
Autonomous Agent Runtime abre uma trilha separada para `write_project_files` e
`run_project_command` quando configurado, sempre dentro do projeto selecionado,
com command runner allowlisted e audit trail.

## Execution Plane Contract

No P25 existe um contrato documental de Execution Plane:

```text
docs/EXECUTION_PLANE_CONTRACT.md
```

Esse contrato separa `TaskExecutionPlan` de entidades futuras como
`ExecutionRequest`, `ExecutionOperation`, `ExecutionAttempt` e
`ExecutionResult`.

Milestone D adicionou modelo ativo, schema ativo e endpoints noun-only para
persistir intencao/auditoria. Runtime Alpha adiciona attempt/result/log/artifact
somente para diagnostico read-only em sandbox. Blocos 6 a 10 adicionam proposal,
review, aplicacao local controlada, coordenacao sequencial e GitDelivery local.
Ainda nao ha worker, fila, scheduler, shell livre, deploy ou autorizacao
operacional irrestrita para acoes destrutivas. Command runner de projeto existe
apenas no Default Autonomous Agent Runtime com allowlist, `cwd` controlado e
timeout. Merge existe apenas como endpoint governado remoto com precondicoes
fortes e confirmacao explicita.

`TaskExecutionPlan` continua sendo estrategia de planejamento. `TaskContext`,
`readiness`, `execution_readiness`, risk gate e permission preview continuam
inputs informativos ou avaliativos, nao autoridade para executar.

## Approval Gate Contract

No P26 existe um contrato formal de approval:

```text
docs/APPROVAL_GATE_CONTRACT.md
```

O nome canonico do gate futuro e `execution_approval`.

O backend possui apenas um service avaliativo de eligibility:

```text
ExecutionApprovalPolicyService
```

Esse service retorna se a Task e elegivel para preparar planejamento operacional
futuro. Milestone D pode persistir essa avaliacao como
`ExecutionApprovalRecord`, mas esse registro e snapshot historico
`planning_only`. Ele nao cria `GateDecision`, nao cria `TaskEvent`, nao altera
`Task.status`, nao cria job e nao executa nada.

Approval continua separado de `execution_readiness`, risk, permission preview e
runtime. Gates superseded nao contam como eligibility.

## Execution Request / Operation Model

No P27 existia um contrato documental para request/operation futura. Milestone D
transforma parte desse contrato em persistencia planning-only:

```text
docs/EXECUTION_OPERATION_MODEL.md
```

Entidades ativas:

- `ExecutionApprovalRecord`;
- `ExecutionRequest`;
- `ExecutionOperation`.

Endpoints ativos:

```http
POST /tasks/{task_id}/execution-requests
GET /tasks/{task_id}/execution-requests
GET /execution-requests/{request_id}
```

Esses endpoints registram intencao e auditoria. Eles retornam flags explicitas
como `calls_runtime = false`, `creates_attempt = false`, `creates_result =
false`, `uses_shell = false`, `uses_git = false`, `uses_agents = false` e
`uses_queue = false`.

`ExecutionApprovalRecord` congela o payload da avaliacao, o `TaskContext` e o
hash usados naquele momento. Todo approval salvo neste milestone tem
`approval_scope = planning_only` e nao e permissao viva para execucao futura. O
`validity_status` pode virar `stale`, mas isso nao apaga nem reescreve a
avaliacao historica.

`ExecutionRequest` registra a intencao. `ExecutionOperation` registra envelope
planejado. `ExecutionAttempt` e `ExecutionResult` existem apenas no Runtime
Alpha read-only e nao representam autorizacao ampla.

Approval/request/operation possuem `validity_status = current|stale`. Mudancas
relevantes de briefing, task blocks, execution plan e gates tornam registros
atuais stale. Todo GET recalcula o hash atual do `TaskContext` e expoe
`effective_stale = true` quando o hash atual diverge do hash aprovado.

`TaskEvent` continua auditoria leve e nao vira fila. `ExecutionLog` registra
eventos tecnicos da attempt alpha. `Task.status` continua
macroestado da Task e nao entra em `queued`, `running`, `completed`, `failed` ou
`executing`.

## Dry-Run Execution Planner

No P28 existe um dry-run planner avaliativo:

```text
DryRunExecutionPlannerService
docs/DRY_RUN_EXECUTION_PLANNER.md
```

Ele lista passos futuros, permissions e blockers a partir do contexto, approval
eligibility e policy. Milestone D pode salvar o snapshot/hash desse dry-run em
`ExecutionOperation`. Ele nao executa passos, nao toca arquivos, nao le arquivos
do projeto, nao roda testes, nao chama agente, nao opera Git, nao cria
GateDecision, nao cria TaskEvent, nao cria attempt/result e nao altera
`Task.status`.

## Tool Permission Matrix

No P29 existe uma matriz detalhada de permissoes futuras:

```text
docs/TOOL_PERMISSION_MATRIX.md
```

`PermissionPolicyService` classifica classes como file read/write, tests,
commands, Git read/write, network, deploy, rollback, secrets e external
executor. A classificacao continua read-only.

Somente `read_only` fica `allowed_in_current_runtime = true` para Runtime Alpha.
Classes destrutivas exigem approval, sandbox, logging e rollback plan futuros, e
continuam bloqueadas no runtime atual.

## Pre-Execution Review Checklist

No P30 existe um checklist avaliativo:

```text
PreExecutionReviewChecklistService
docs/PRE_EXECUTION_REVIEW_CHECKLIST.md
```

Ele verifica briefing, gates, risk, `execution_readiness`, approval, policy,
context hash, dry-run, sandbox, rollback, observability, secret handling,
ausencia de legacy reactivation e ausencia de Git implicito.

O checklist nao cria approval, nao cria execution operation, nao altera
`Task.status`, nao executa, nao opera Git, nao chama shell, nao chama agente,
nao cria fila, nao cria worker e nao agenda scheduler.

## Provider & Agent Registry

No P23 existe registry read-only de providers e papeis de agentes futuros:

```http
GET /registry/providers
GET /registry/agent-roles
```

O registry e catalogo. Ele nao chama provider, nao chama agente, nao executa role, nao cria jobs, nao cria eventos e nao concede permissao.

Provider registrado:

- `omniroute`: provider atual de qualification, exposto apenas com booleans seguros de configuracao.

Roles conceituais registrados:

- `control_agent`;
- `reviewer`;
- `future_execution_agent`.

Role ativo:

- `diagnostic_agent`, `enabled = true`, `runtime_enabled = true`, apenas `read_only`.

Roles `control_agent`, `reviewer` e `future_execution_agent` permanecem sem
runtime ativo amplo. `future_execution_agent` fica `disabled`.

## Observability / Operations

No P24 existem dois endpoints operacionais read-only:

```http
GET /health
GET /diagnostics
```

`/health` preserva o contrato basico de status geral e banco.

`/diagnostics` expõe ambiente, banco, flags seguras de provider e capacidades runtime. `agents_runtime` e `execution_runtime` indicam apenas Runtime Alpha diagnostico; `git_runtime`, `workers` e `scheduler` permanecem false. Ele nao expõe API key, URL de provider, headers, prompt, payload bruto ou segredo.

Falhas de banco sao expostas apenas por categoria segura, como `database_unavailable`.
`/health` e `/diagnostics` nao retornam mensagem bruta de driver, DSN, host, URL, usuario, SQL, headers, secrets ou payload bruto.

Logs estruturados minimos cobrem:

- `gate_decision_created`;
- `idempotency_conflict`;
- `qualification_provider_failure`.

Os logs devem carregar ids, gate/evento e motivo operacional seguro, nunca snapshots grandes, prompts completos ou credenciais.

## Gates Manuais

O endpoint manual de `GateDecision` existe para anotacao/auditoria e decisoes nao perigosas.

Restricoes vigentes:

- `qualification + continue` manual e bloqueado; use `POST /tasks/{task_id}/qualify`.
- `briefing + continue` manual e bloqueado; use `POST /tasks/{task_id}/briefing/validate`.
- `decomposition` manual e bloqueado; use `POST /tasks/{task_id}/decomposition/validate`.
- `execution_strategy` manual e bloqueado; use `POST /tasks/{task_id}/execution-strategy/validate`.

Decisoes manuais como `ask_user`, `needs_human` e `blocked` continuam permitidas quando respeitam o contrato de motivo/perguntas.

## Idempotencia

`Idempotency-Key` e opcional em endpoints sensiveis de gate.

O replay so e valido quando a chave e o hash semantico do contexto relevante batem. Se a mesma chave for reutilizada apos mudanca relevante, o backend deve retornar conflito em vez de reativar uma decisao obsoleta.

## Risk Gate

No estado P20, `risk` possui validador deterministico minimo em:

```http
POST /tasks/{task_id}/risk/validate
```

Esse endpoint avalia apenas riscos declarados nos artefatos atuais, como `Briefing.risks`, `Briefing.assumptions`, `TaskExecutionPlan.risk_notes` e `TaskExecutionPlan.human_approval_required`.

`risk + continue` oficial nao autoriza execucao, nao substitui briefing, nao substitui decomposicao e nao substitui strategy. Ele apenas registra que, com o contexto atual, o validador minimo nao encontrou sinal bloqueante ou necessidade humana.

`risk + continue` manual e bloqueado. Decisoes manuais de `risk` para `ask_user`, `needs_human` e `blocked` continuam disponiveis como anotacao/auditoria quando respeitam motivo/perguntas.

## UI Atual

A UI ativa e uma superficie de Task Core.

Ela mostra:

- projetos e tasks;
- briefing;
- task blocks;
- execution strategy plan;
- historico de GateDecision;
- active gates;
- superseded gates summary;
- readiness;
- revisions;
- context snapshot hash;
- eventos da task.

A UI nao deve usar historico bruto de gates para liberar strategy ou qualquer acao de planejamento posterior. A situacao vigente deve vir de `taskContext.readiness` e `taskContext.active_gates`.

O backend expoe read model de delivery governado via
`GET /tasks/{task_id}/governed-delivery-lineage`. A UI mostra uma secao
read-only de lineage, com milestone, flags de seguranca, contagens por tipo e
registros recentes. A UI nao possui botoes de apply, rollback, commit, push ou
PR remoto.

## Rupturas Aplicadas

Estas rupturas continuam vigentes no runtime ativo:

- Chat saiu do router.
- Ask/Build saiu do runtime ativo.
- SWE-AF saiu do health check.
- Git legado saiu do runtime ativo; GitDelivery local e permitido apenas apos
  PatchApplication aplicada e nao faz push/PR remoto/deploy.
- Remote PR Delivery Beta iniciou pela camada segura de contrato, modelo
  `RemotePullRequest`, readiness forte, guard local, prepare auditavel,
  validacao remota read-only GitHub-first, push controlado e criacao de PR
  remoto via API.
- Runtime legado em `legacy/` permanece apenas como referencia arquivada.
- O antigo consolidation report removido nao e fonte de readiness operacional.

## Fora de Escopo Atual

Nao implementar nesta fase:

- execution runtime destrutivo irrestrito;
- shell livre ou comando arbitrario;
- comando fora do projeto selecionado;
- command runner sem allowlist, timeout ou audit trail;
- merge automatico ou deploy;
- filas, workers ou scheduler;
- permissao real irrestrita de acoes destrutivas;
- `ready_for_execution` com autoridade operacional.

Regra final:

```text
Use contexto para entender a Task.
Use services e gates oficiais para alterar estado.
Nao trate planejamento como execucao.
```
