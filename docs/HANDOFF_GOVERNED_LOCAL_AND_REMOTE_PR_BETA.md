# Handoff - Governed Local Delivery Alpha e Remote PR Delivery Beta

Status: handoff geral atualizado com M8.1 Governed Mutable Merge Beta
Data de referencia: 2026-05-20
Escopo: ForgeDesk / Control Plane / Runtime Alpha / entrega local governada / Remote PR Beta parcial

## 1. Visao do Projeto

ForgeDesk e uma plataforma local-first para governar tarefas de desenvolvimento
de software. O produto nasceu como Control Plane / Task Core: registra tasks,
briefing, gates, contexto, intencoes e readiness antes de qualquer acao
operacional.

O projeto evoluiu para `Governed Local Delivery Alpha`: alem de preparar e
auditar contexto, o backend ja consegue executar um Runtime Alpha read-only em
sandbox, registrar attempts/results/logs/artifacts, gerar proposta de patch,
revisar proposta, aplicar patch local com aprovacao, criar branch/commit local,
rodar checks internos allowlisted e fazer rollback local por `git revert`
controlado.

`Remote PR Delivery Beta` e a camada seguinte. Ela prepara uma entrega via PR
remoto sem pular direto para deploy. Hoje o beta possui:

- readiness remoto local/preflight;
- `RemotePullRequest` preparatorio;
- validacao remota read-only GitHub-first;
- push remoto controlado como primeira mutacao remota governada;
- criacao real de PR remoto via API GitHub-first apos push confirmado;
- refresh read-only de status/reviews/checks do PR criado;
- merge remoto governado M8.1 via API GitHub-first, metodo `squash`,
  confirmacao explicita e audit artifact.

Push remoto nao significa PR aberto, merge, deploy ou status de entrega final.
PR creation e merge sao etapas separadas e confirmadas. Merge nao implica deploy.

## 2. Fonte de Verdade Auditada

Esta leitura foi conferida contra:

- `backend/app/api/router.py`;
- `backend/app/api/routes/*.py`;
- `backend/app/models/*.py`;
- `backend/app/schemas/*.py`;
- `backend/app/services/*.py`;
- migrations `0001` ate `0025`;
- `backend/tests`;
- `docs/CURRENT_STATE.md`;
- `docs/PLAN_REMOTE_PR_DELIVERY_BETA.md`;
- `docs/REMOTE_PR_READINESS_CONTRACT.md`;
- `docs/REMOTE_PR_CONTROLLED_PUSH_CONTRACT.md`;
- `docs/GIT_DELIVERY_CONTRACT.md`;
- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/AUDIT_RETENTION_POLICY.md`.

Ponto de atencao documental: `docs/forgedesk_roadmap_macro.md` ainda contem
trechos historicos dizendo que push/PR remoto nao existem. O estado operacional
mais recente esta em `docs/CURRENT_STATE.md`, neste handoff e no plano
atualizado `docs/ROADMAP_EXECUTION_PLAN.md`.

## 3. Estado Atual Consolidado

### Implementado

- Control Plane / Task Core;
- projects, tasks, briefing, task blocks e execution strategy;
- GateDecision, GateState, TaskContext e TaskEvent;
- readiness e execution readiness informativos;
- permission preview, approval preview, dry-run planner e checklist avaliativo;
- ExecutionApprovalRecord, ExecutionRequest e ExecutionOperation planning-only;
- Runtime Alpha read-only em sandbox;
- ExecutionAttempt, ExecutionResult, ExecutionLog e ExecutionArtifact;
- tool runner interno restrito, sem shell livre;
- `diagnostic_agent` local/deterministico para diagnostico read-only;
- PatchProposal como diff artifact, sem aplicacao direta;
- PatchReview com `reviewer_agent` local/deterministico;
- PatchApplication com aprovacao explicita, backup e rollback por arquivo;
- AgentAssignment e AgentConflict para coordenacao sequencial minima;
- GitDelivery local com branch e commit controlados;
- Governed Delivery Lineage read-only;
- UI read-only de lineage governado;
- LocalCheckRun allowlisted;
- GitDeliveryRollback local via `git revert` controlado;
- Remote PR readiness preview;
- RemotePullRequest prepare;
- validacao remota read-only GitHub-first;
- push remoto controlado via `POST /remote-prs/{remote_pr_id}/push`;
- criacao de PR remoto via `POST /remote-prs/{remote_pr_id}/create-pr`.

### Parcial

- Remote PR Delivery Beta;
- readiness remoto, porque o GET e local/preflight e apenas reflete ultimo
  snapshot remoto;
- validacao remota, porque e GitHub-first e read-only;
- push controlado, porque publica branch/commit esperado sem criar PR na mesma
  etapa;
- guided delivery flow, porque o backend ja possui read model inicial de
  `next_action`, mas a UI operacional guiada ainda nao esta completa.
- audit retention, porque artifacts criticos existem, mas retencao imutavel e
  politicas administrativas futuras ainda nao estao completas.

### Ainda nao existe

- deploy;
- shell livre;
- comando arbitrario;
- push force;
- push de tags;
- push de multiplas refs;
- worker, scheduler ou queue operacional;
- provider runtime agent amplo;
- multiagente distribuido;
- RBAC/auth multiusuario;
- retencao imutavel completa;
- cleanup remoto automatizado;
- UI operacional para push/PR remoto.

## 4. Fluxo Atual Real

Fluxo governado atual:

```text
Task
  -> TaskContext
  -> ExecutionRequest / ExecutionOperation
  -> ExecutionAttempt / ExecutionResult / ExecutionLog / ExecutionArtifact
  -> PatchProposal
  -> PatchReview
  -> PatchApplication
  -> LocalCheckRun
  -> GitDelivery local
  -> GitDeliveryRollback, se necessario
  -> RemotePullRequest prepare
  -> remote validation read-only
  -> controlled remote push
  -> remote PR creation
  -> status/review sync futuro
```

O Runtime Alpha nao altera o working tree real. Mudancas reais no projeto
entram apenas pelo fluxo PatchProposal -> PatchReview -> PatchApplication. Git
local entra depois da aplicacao controlada. Mutacao remota entra apenas no
endpoint de push controlado.

## 5. Seguranca e Fronteiras

Permitido hoje:

- diagnostico read-only em sandbox;
- tools internas allowlisted;
- proposta de patch como artifact;
- aplicacao local controlada com aprovacao;
- branch/commit local controlado;
- checks internos allowlisted;
- rollback local por commit de revert;
- validacao remota read-only GitHub-first;
- push remoto controlado confirmado e auditado.

Bloqueado hoje:

- shell livre;
- comando arbitrario;
- rede/runtime amplo;
- Git no Runtime Alpha;
- deploy;
- filas/workers/schedulers;
- provider runtime agent;
- cleanup remoto automatico.

Mutacao local:

- PatchApplication escreve arquivos reais do projeto apos aprovacao explicita;
- GitDelivery cria branch/commit local apos PatchApplication aplicada;
- GitDeliveryRollback cria revert commit local.

Mutacao remota:

- `POST /remote-prs/{remote_pr_id}/push` publica branch/commit, sem criar PR;
- `POST /remote-prs/{remote_pr_id}/create-pr` cria PR remoto real apos push
  confirmado;
- `POST /remote-prs/{remote_pr_id}/refresh-status` consulta status remoto do PR
  criado sem mutar provider;
- ambas exigem confirmacao especifica, readiness e validacao remota recente;
- PR creation persiste URL, numero, ID remoto, provider, titulo, status e
  artifact auditavel.

Read-only/preview:

- readiness remoto;
- permission preview;
- approval preview;
- dry-run planner;
- checklist pre-execution;
- provider/agent registry;
- governed delivery lineage.

Risco residual:

- timeout ou resultado incerto de push pode deixar branch remota residual;
- nesses casos `manual_cleanup_required = true` deve bloquear nova tentativa ate
  reconciliacao;
- cleanup remoto ainda nao possui endpoint governado.

## 6. Endpoints Principais

### Runtime Alpha

- `POST /execution-requests/{request_id}/attempts`;
- `GET /execution-attempts/{attempt_id}`.

### Execution Intent

- `POST /tasks/{task_id}/execution-requests`;
- `GET /tasks/{task_id}/execution-requests`;
- `GET /execution-requests/{request_id}`.

### Patch Proposal / Review / Application

- `POST /execution-attempts/{attempt_id}/patch-proposals`;
- `GET /patch-proposals/{proposal_id}`;
- `POST /patch-proposals/{proposal_id}/reviews`;
- `POST /patch-proposals/{proposal_id}/applications`;
- `POST /patch-applications/{application_id}/rollback`.

### Agent Assignment / Conflict

- `POST /tasks/{task_id}/agent-assignments`;
- endpoints de consulta/resolucao conforme contrato ativo de coordenacao.

### GitDelivery

- `POST /patch-applications/{application_id}/git-deliveries`;
- `GET /git-deliveries/{delivery_id}`;
- `POST /git-deliveries/{delivery_id}/rollback`;
- `GET /git-deliveries/{delivery_id}/remote-pr-readiness`.

### Local Checks

- `POST /patch-applications/{application_id}/local-checks`;
- `POST /git-deliveries/{delivery_id}/local-checks`.

### Governed Delivery Lineage

- `GET /tasks/{task_id}/governed-delivery-lineage`.

### Remote PR Prepare / Validate / Push

- `POST /git-deliveries/{delivery_id}/remote-prs/prepare`;
- `POST /git-deliveries/{delivery_id}/remote-prs/validate-remote`;
- `POST /remote-prs/{remote_pr_id}/push`.

## 7. Migrations Principais

Runtime e control plane:

- `0014_execution_intent_persistence.py`;
- `0015_runtime_alpha_audit.py`.

Patch/review/application:

- `0016_patch_proposals.py`;
- `0017_patch_applications.py`;
- `0018_patch_reviews.py`.

Coordenacao:

- `0019_agent_coordination.py`.

Git/local checks/rollback:

- `0020_git_delivery.py`;
- `0021_local_check_runs.py`;
- `0022_git_delivery_rollbacks.py`.

Remote PR beta:

- `0023_remote_pull_requests.py`;
- `0024_remote_pr_read_only_validation.py`;
- `0025_remote_pr_controlled_push.py`.

## 8. RemotePullRequest e Push Controlado

`RemotePullRequest` possui os campos centrais:

- `git_delivery_id`, `task_id`, `project_id`;
- `readiness_snapshot`;
- `remote_name`, `remote_url_sanitized`;
- `source_branch`, `target_branch`, `commit_sha`;
- flags de credencial/permissao/target/source remotas;
- `remote_validation_snapshot`;
- `push_performed`, `pushed_at`, `remote_branch`, `remote_commit_sha`;
- `push_status`, `remote_branch_residual`, `push_artifact_id`;
- `provider`, `pr_created_at`, `pr_title`, `pr_body_artifact_id`,
  `pr_creation_status`;
- `pr_created`, `pr_url`, `pr_number`, `remote_pr_id`;
- `failure_stage`, `failure_reason`, `manual_cleanup_required`.

Garantias atuais:

- `0023` cria `RemotePullRequest` prepare-only com `push_performed = false` e
  `pr_created = false`;
- `0024` adiciona validacao remota read-only;
- `0025` libera push controlado, adiciona audit fields e ainda preservava
  `ck_remote_pull_requests_no_pr_created`;
- `0026` remove a constraint prepare-only de PR, adiciona campos de criacao e
  habilita `remote_pr_creation_report`;
- `0027` adiciona snapshot read-only de status/reviews/checks do PR;
- `0028` adiciona reconciliacao read-only/manual cleanup resolution;
- `0029` adiciona campos de merge governado, `remote_pr_merge_report` e
  constraints de audit trail;
- `git push` aparece no servico controlado, com `shell=False`, timeout, output
  limitado e refspec unica;
- criacao real de PR remoto existe em `POST /remote-prs/{id}/create-pr`, via API
  provider, sem deploy;
- merge governado existe em `POST /remote-prs/{id}/merge`, via API provider,
  metodo `squash`, sem shell/CLI, sem deploy e sem auto-merge.

## 9. Testes e Validacao Conhecida

Ultima suite backend conhecida antes deste handoff:

```text
314 passed, 3 skipped
```

Cobertura relevante existente:

- bootstrap de rotas de Remote PR readiness/prepare/validate/push/create-pr;
- contratos de database para `RemotePullRequest`;
- migrations `0023` a `0029`;
- readiness local/preflight;
- prepare sem mutacao remota;
- validate-remote read-only com provider fake;
- bloqueios de permissao desconhecida, source branch conflict, validacao stale,
  cleanup pendente, review/check/staleness invalidos e escopo invalido;
- push controlado com subprocess fake;
- sem shell, sem force, sem tags, sem multiplas refs;
- push sem PR acoplado e sem deploy;
- criacao de PR com provider fake, PR ja existente, resposta ambigua e falha
  auditavel;
- merge readiness forte, bloqueios de PR fechado, checks/reviews invalidos,
  staleness, cleanup pendente, head SHA divergente, mergeability unknown e
  confirmacao divergente;
- merge com provider fake sem deploy/shell/CLI e com audit artifact;
- sanitizacao de token em response/artifact;
- timeout e branch residual com `manual_cleanup_required`.

O que nao e exercido por contrato:

- remoto real na internet;
- push real para GitHub;
- criacao real de PR contra internet;
- deploy;
- cleanup remoto automatico.

Buscas estaticas recentes interpretadas:

- `git push` aparece apenas no servico controlado;
- `shell=True`, `os.system`, `git reset`, `git checkout`, `git clean`,
  `/execute` e `/dispatch` nao aparecem como codigo ativo;
- `git merge` ativo e `git merge-base --is-ancestor`, usado como verificacao;
- `httpx` ativo aparece em provider read-only/qualification;
- `requests` aparece principalmente como nome de entidade/rota;
- `deploy`, `worker`, `scheduler` e `queue` aparecem como flags false, schemas,
  docs ou health, nao como capacidade operacional.

## 10. Riscos Restantes

- cleanup remoto ainda e manual;
- branch remota residual pode existir apos timeout/falha incerta;
- merge real contra GitHub remoto nao foi exercido nesta suite local;
- validacao remota e GitHub-first;
- credencial remota vem de env var (`GITHUB_TOKEN`/`GH_TOKEN`);
- testes remotos usam mocks/fakes;
- deploy permanece ausente;
- worker/scheduler/queue permanecem ausentes;
- cascades ainda existem em relacionamentos criticos e exigem politica futura
  de retencao/export antes de qualquer delete administrativo;
- provider runtime agent amplo ainda nao existe;
- UI nao oferece operacao de PR/push remoto.

## 11. Proximo Marco Recomendado

Nome recomendado: `Deploy Governance Alpha - preflight/readiness`.

Objetivo:

- manter deploy bloqueado ate merge governance, rollback remoto, ambientes,
  secrets e politicas estarem completos;
- definir readiness/preflight de deploy sem executar deploy;
- nao fazer deploy;
- nao abrir shell livre, worker, scheduler ou queue.

Stop conditions do proximo marco:

- qualquer necessidade de deploy mutavel sem contrato/preflight;
- falta de modelo de ambientes, rollback remoto e secrets;
- qualquer necessidade de shell livre, worker, scheduler ou queue.
