# Remote PR Readiness Contract

Status: preflight local forte + prepare + validacao remota read-only implementados no backend
Escopo: Remote PR Delivery Beta / readiness e validacao sem mutacao remota
Data de referencia: 2026-05-20

## Objetivo

Preparar a futura entrega por PR remoto sem executar acao remota.

`GET /git-deliveries/{delivery_id}/remote-pr-readiness` responde se um
`GitDelivery` local parece pronto para uma etapa futura de push/PR, dentro do
escopo `local_preflight_only`. Ele nao faz push, nao abre PR, nao faz merge e
nao faz deploy.

`POST /git-deliveries/{delivery_id}/remote-prs/prepare` registra uma intencao
persistida de Remote PR sem executar remoto. Ele valida o mesmo readiness,
persiste `RemotePullRequest` com `ready_for_remote_creation` ou `blocked` e
retorna `calls_remote = false`.

`POST /git-deliveries/{delivery_id}/remote-prs/validate-remote` executa a
validacao remota read-only explicita. O endpoint pode consultar provider
suportado, hoje GitHub, mas nao pode criar branch, fazer push, abrir PR ou
alterar o repositorio remoto. Ele retorna `calls_remote = true` somente quando
uma consulta read-only foi feita, sempre com `mutates_remote = false`.

`POST /remote-prs/{remote_pr_id}/push` existe como etapa separada de mutacao
remota. Ele nao faz parte do readiness: exige confirmacao especifica, snapshot
read-only recente e so entao pode executar push controlado. Ele nao cria PR,
nao faz merge e nao faz deploy.

`POST /remote-prs/{remote_pr_id}/create-pr` existe como etapa separada apos
push controlado confirmado. Ele nao faz parte do readiness: exige
`push_status = pushed`, branch/commit remoto coerentes, snapshot read-only
recente, confirmacao especifica e provider GitHub-first via API. Ele pode criar
PR remoto, mas nao faz merge e nao faz deploy.

## Checks

O preview valida:

- `GitDelivery.status = committed`;
- commit SHA presente;
- contexto atual nao stale;
- ausencia de `manual_cleanup_required`;
- ausencia de rollback local inconsistente com cleanup manual pendente;
- `PatchApplication.status = applied`;
- lineage basico entre delivery, application e proposal;
- pelo menos uma `PatchReview` aprovada e nao stale para a proposal;
- pelo menos um `LocalCheckRun` sucedido e nao stale para o GitDelivery;
- branch local, commit local e HEAD da branch correspondem ao delivery;
- commit registrado existe localmente e seus paths ficam dentro de
  `GitDelivery.changed_paths`;
- `GitDelivery.changed_paths` continua contido em
  `PatchApplication.changed_paths`;
- `remote_name` seguro;
- remote configurado localmente por `git remote get-url`;
- remote URL sanitizada, sem credencial;
- `source_branch` e `target_branch` seguros;
- presenca/configuracao booleana de `GITHUB_TOKEN` ou `GH_TOKEN`, sem expor
  valor.

O preview nao chama rede automaticamente. Ele reflete o ultimo snapshot de
validacao remota persistido, quando existir. Mesmo quando `ready = true`, isso
significa apenas que as pre-condicoes locais e a configuracao basica de
credencial estao presentes; permissao remota depende de
`validate-remote`.

Campos explicitos:

- `credential_configured`: existe configuracao local de credencial;
- `credential_provider_name`: provider inferido para a credencial, hoje
  `github`;
- `credential_masked_identifier`: identificador seguro como `env:GITHUB_TOKEN`,
  nunca o valor do token;
- `credential_validated_remotely`: vem do ultimo snapshot read-only, ou `false`
  quando nao houve validacao;
- `remote_permission_validated`: vem do ultimo snapshot read-only, ou `false`
  quando nao houve validacao;
- `target_branch_validated_remotely`;
- `source_branch_conflict_checked`;
- `remote_validation_scope`: `read_only` quando houve validacao remota;
- `remote_validation_status`: `not_checked`, `validated`, `blocked`,
  `partial`, `unsupported` ou `failed`;
- `readiness_scope = local_preflight_only`;
- `remote_name`, `remote_url_sanitized`, `source_branch`, `target_branch`;
- `calls_remote = false` no GET readiness;
- `mutates_remote = false`;
- `uses_shell = false`;
- `pushes = false`;
- `creates_remote_pr = false`;
- `warning`: texto curto deixando claro que nenhuma acao remota ocorreu.

## Bloqueios

Blockers comuns:

- `git_delivery_not_committed`;
- `commit_sha_missing`;
- `manual_cleanup_required`;
- `rollback_manual_cleanup_required`;
- `context_stale`;
- `lineage_incomplete`;
- `application_not_applied`;
- `approved_review_missing`;
- `approved_review_stale`;
- `local_checks_missing`;
- `local_checks_failed`;
- `local_checks_stale`;
- `repo_cwd_not_controlled`;
- `local_commit_missing`;
- `local_branch_missing`;
- `branch_mismatch`;
- `branch_commit_mismatch`;
- `commit_paths_outside_delivery_scope`;
- `changed_paths_exceed_application_scope`;
- `remote_pr_credentials_missing`.
- `remote_name_unsafe`;
- `remote_not_configured`;
- `remote_url_unsafe`;
- `target_branch_missing`;
- `target_branch_unsafe`;
- `source_branch_unsafe`.

GitDelivery inexistente continua seguindo o contrato geral da API e retorna
`404`. Entidades de lineage ausentes em um delivery existente aparecem como
`lineage_incomplete`.

## RemotePullRequest Prepare

`RemotePullRequest` registra a preparacao auditavel para PR remoto futuro.
Campos principais:

- `git_delivery_id`, `task_id`, `project_id`;
- `status`: `blocked` ou `ready_for_remote_creation` nesta etapa;
- `readiness_snapshot`;
- `context_hash`;
- `remote_name`, `remote_url_sanitized`;
- `source_branch`, `target_branch`, `commit_sha`;
- `credential_provider_name`, `credential_masked_identifier`;
- `credential_configured`;
- `credential_validated_remotely = false`;
- `remote_permission_validated = false`;
- `push_performed = false`;
- `pr_created = false`;
- `pr_url = null`, `pr_number = null`, `remote_pr_id = null`;
- `failure_stage` e `failure_reason` quando blocked;
- `manual_cleanup_required = false`.
Campos de PR real como `provider`, `pr_created_at`, `pr_title`,
`pr_body_artifact_id` e `pr_creation_status` so passam a ser preenchidos pela
etapa separada `create-pr`, apos push confirmado.

Status permitidos no contrato atual:

- `draft`;
- `blocked`;
- `ready_for_remote_creation`;
- `remote_creation_not_enabled`;
- `failed`.

Statuses de PR aberto/criado pertencem a `docs/REMOTE_PR_CREATION_CONTRACT.md`
e nao sao produzidos por readiness, prepare ou validate-remote.

## Validacao Remota Read-Only

Provider strategy atual:

- GitHub-first;
- remote URL precisa apontar para `github.com` ou formato SSH equivalente;
- providers nao suportados retornam `remote_provider_unsupported`;
- sem credencial configurada, nenhuma chamada remota acontece.

Validacoes remotas feitas por GitHub API usam somente `GET`:

- repositorio acessivel;
- credencial aceita pelo provider;
- permissao inferida por campos read-only de repository permissions;
- target branch remota existe;
- source branch remota ja existe ou nao existe.

Quando a API nao prova permissao suficiente sem mutacao, o snapshot usa:

- `remote_permission_status = unknown_without_mutation`;
- `remote_permission_validated = false`;
- blocker `remote_permission_unknown_without_mutation`.

Falhas remotas ficam auditaveis em `remote_validation_snapshot`,
`failure_stage`, `failure_reason`, `remote_validation_checked_at` e metadata
sanitizada. Token bruto nao e salvo, retornado, logado ou colocado em artifact.

## Fora de Escopo

- criacao de PR remoto a partir de readiness, prepare ou validate-remote;
- merge;
- deploy;
- uso de segredo hardcoded;
- mutacao remota a partir de readiness, prepare ou validate-remote;
- criacao de branch remota;
- chamada API para criar PR;
- job assíncrono, worker, scheduler ou queue.
