# Git Delivery Contract

Status: implementado parcialmente no backend, com criacao de PR remoto Beta
Escopo: Git local controlado / Governed Local Delivery Alpha / Remote PR Delivery Beta
Data de referencia: 2026-05-20

## Implementado

`GitDelivery` conecta uma `PatchApplication` aplicada a uma branch local e a um
commit local.

Endpoints:

```http
POST /patch-applications/{application_id}/git-deliveries
GET /git-deliveries/{delivery_id}
POST /git-deliveries/{delivery_id}/rollback
GET /git-deliveries/{delivery_id}/remote-pr-readiness
POST /git-deliveries/{delivery_id}/remote-prs/prepare
POST /git-deliveries/{delivery_id}/remote-prs/validate-remote
POST /remote-prs/{remote_pr_id}/push
POST /remote-prs/{remote_pr_id}/create-pr
POST /remote-prs/{remote_pr_id}/refresh-status
```

## Controles

- exige `approved_for_git = true`;
- exige `PatchApplication.status = applied`;
- bloqueia se `context_hash` estiver stale;
- bloqueia dirty paths fora do escopo da aplicacao;
- faz `git switch -c` para branch local controlada;
- faz `git add` somente dos paths aplicados;
- faz commit local com mensagem aprovada;
- se falhar depois de criar branch ou estagiar paths, registra etapa da falha,
  comandos Git seguros executados, paths envolvidos, branch residual possivel,
  indice residual possivel e `manual_cleanup_required`;
- nao usa shell livre (`shell=False`);
- nao faz push;
- nao cria PR remoto;
- nao faz merge;
- nao faz deploy.

## Rollback Pos-Commit Local

`GitDeliveryRollback` registra rollback local de um `GitDelivery` ja committed.

Controles:

- exige `approved_for_rollback = true`;
- exige `GitDelivery.status = committed`;
- bloqueia se o contexto estiver stale;
- bloqueia se ja existir rollback `reverted` para o mesmo delivery;
- exige que a branch atual seja a branch registrada no delivery;
- bloqueia dirty working tree antes do rollback;
- valida que os paths do commit original estao dentro de `GitDelivery.changed_paths`;
- executa `git revert --no-edit` com hooks desabilitados;
- tenta `git revert --abort` se o revert falhar;
- registra artifact `git_delivery_rollback_report`;
- se `git revert --abort` falhar, registra `manual_cleanup_required = true`
  com comandos/etapa da falha e bloqueia novo rollback para o mesmo delivery ate
  resolucao manual futura;
- nao usa shell livre (`shell=False`);
- nao usa `git reset`;
- nao usa `git checkout`;
- nao usa `git clean`;
- nao faz push;
- nao cria PR remoto;
- nao faz deploy.

Falha de rollback nao e marcada como sucesso. O registro fica `failed` com
metadata e artifact quando a falha ocorreu durante a operacao. Bloqueios antes
de iniciar ficam `blocked` com motivo em metadata.

## Remote PR Readiness Preview

`GET /git-deliveries/{delivery_id}/remote-pr-readiness` e um preview read-only.
Ele verifica:

- delivery committed;
- commit SHA presente;
- contexto atual nao stale;
- ausencia de `manual_cleanup_required`;
- ausencia de rollback local inconsistente;
- application aplicada;
- review aprovada e atual;
- local check de Git delivery sucedido e atual;
- branch, commit local e HEAD da branch correspondem ao delivery;
- commit dentro do escopo de paths do delivery;
- remote name seguro;
- remote configurado localmente;
- remote URL sanitizada;
- target branch seguro;
- presenca/configuracao booleana de `GITHUB_TOKEN` ou `GH_TOKEN`, sem expor
  segredo.

O endpoint nao executa push, nao cria PR remoto, nao faz merge e nao faz
deploy. Ele tambem nao chama rede automaticamente. Ausencia de credencial
aparece como blocker `remote_pr_credentials_missing`; credencial configurada
aparece como `credential_configured = true`.

Quando existir snapshot de `validate-remote`, o readiness reflete
`credential_validated_remotely`, `remote_permission_validated`,
`target_branch_validated_remotely`, `source_branch_conflict_checked`,
`remote_validation_scope`, `remote_validation_status` e blockers/warnings da
validacao remota. O GET em si permanece `calls_remote = false` e
`mutates_remote = false`.

## Remote PR Prepare

`POST /git-deliveries/{delivery_id}/remote-prs/prepare` registra uma intencao
preparatoria em `RemotePullRequest`. O endpoint:

- valida o mesmo readiness forte;
- cria registro com `status = ready_for_remote_creation` ou `blocked`;
- persiste `readiness_snapshot`, remote sanitizado, branches, commit e flags de
  credencial sem segredo;
- retorna `calls_remote = false`;
- retorna `push_performed = false` e `pr_created = false`;
- retorna `credential_validated_remotely = false` e
  `remote_permission_validated = false`;
- nao executa push;
- nao cria PR remoto real.

Statuses reservados nesta etapa: `draft`, `blocked`,
`ready_for_remote_creation`, `remote_creation_not_enabled` e `failed`. Nenhum
deles significa PR remoto aberto.

## Remote PR Validate Remote

`POST /git-deliveries/{delivery_id}/remote-prs/validate-remote` executa somente
consultas read-only de provider. Implementacao atual:

- GitHub-first;
- usa token de `GITHUB_TOKEN` ou `GH_TOKEN` apenas em memoria;
- chama GitHub API apenas com `GET`;
- valida repositorio acessivel;
- valida se a credencial e aceita pelo provider;
- infere permissao futura por `permissions.admin`, `permissions.maintain` ou
  `permissions.push`;
- valida target branch remota;
- checa se source branch remota ja existe;
- persiste `remote_validation_snapshot` sanitizado;
- retorna `calls_remote = true` somente se a API foi chamada;
- sempre retorna `mutates_remote = false`, `push_performed = false` e
  `pr_created = false`.

Se a permissao nao puder ser provada sem mutacao, o endpoint registra
`remote_permission_status = unknown_without_mutation`,
`remote_permission_validated = false` e blocker
`remote_permission_unknown_without_mutation`.

## Remote PR Controlled Push

`POST /remote-prs/{remote_pr_id}/push` executa a primeira mutacao remota
governada do ForgeDesk. O endpoint:

- exige `RemotePullRequest` preparado e validado remotamente em modo read-only;
- exige `GitDelivery.status = committed`;
- exige confirmacao especifica com remote PR, delivery, commit, source branch,
  target branch e remote name;
- revalida readiness local, lineage, review, local checks, staleness, branch,
  commit e escopo de paths;
- bloqueia se `GitDelivery.changed_paths` divergir do escopo original da
  `PatchApplication`;
- bloqueia se remote, branch, commit ou URL sanitizada divergirem do snapshot
  usado na validacao remota read-only;
- exige snapshot remoto recente com credencial, permissao, target branch e
  source branch sem conflito;
- executa somente `git push --porcelain <remote> <refspec-unico>` com
  `shell=False`, `cwd` controlado, timeout e output limitado;
- nao usa force push, tags, multiplas refs, `--all` ou `--mirror`;
- grava `push_status`, `pushed_at`, branch remota, commit remoto,
  `remote_pr_push_report` sanitizado, falhas e flags de cleanup;
- retorna `mutates_remote = true` para a operacao;
- mantem `pr_created = false`, `pr_url = null` e `remote_pr_id = null`.

Falhas antes do push ficam `push_blocked` e nao executam remoto. Timeout,
resultado incerto ou branch remota residual marcam `manual_cleanup_required =
true` e bloqueiam nova tentativa ate reconciliacao operacional.

## Remote PR Creation

`POST /remote-prs/{remote_pr_id}/create-pr` cria PR remoto real somente depois
de push controlado confirmado. O endpoint:

- exige `push_performed = true` e `push_status = pushed`;
- exige `remote_branch` e `remote_commit_sha` persistidos e coerentes com o
  `GitDelivery`;
- exige snapshot remoto read-only recente, validado e com permissao comprovada;
- revalida readiness local, lineage, review, local checks e staleness;
- exige confirmacao explicita com remote PR, delivery, branch remota, commit,
  target branch e provider;
- usa provider GitHub-first via API, sem shell e sem CLI;
- resolve token apenas em memoria por `GITHUB_TOKEN` ou `GH_TOKEN`;
- persiste `provider`, `pr_created_at`, `pr_url`, `pr_number`,
  `remote_pr_id`, `pr_title`, `pr_creation_status` e
  `remote_pr_creation_report`;
- trata PR ja existente e respostas ambiguas de forma auditavel;
- nao faz merge;
- nao faz deploy.

Falhas antes da chamada remota ficam `pr_creation_blocked`. Respostas
ambigua/incertas ficam `pr_creation_uncertain` e marcam
`manual_cleanup_required = true` para bloquear novas mutacoes ate reconciliacao
futura.

## Remote PR Status Sync

`POST /remote-prs/{remote_pr_id}/refresh-status` consulta o estado remoto do PR
ja criado de forma read-only. O endpoint:

- exige PR criado, numero/ID/URL remotos e credencial configurada;
- usa provider GitHub-first apenas com chamadas `GET`;
- persiste `pr_remote_state`, `pr_merged`, `pr_review_status`,
  `pr_checks_status`, `pr_status_snapshot` e `pr_status_checked_at`;
- retorna `mutates_remote = false`;
- nao faz merge;
- nao aprova/comenta review;
- nao faz deploy;
- nao usa shell/CLI.

## Limitacoes

- status/reviews/checks remotos sao sincronizados por refresh manual read-only;
  merge governance existe em M8.1 como endpoint remoto governado separado, mas
  ainda nao ha polling, worker/scheduler/queue ou deploy;
- testes locais arbitrarios nao foram habilitados para evitar shell livre;
- se commit falhar apos branch local criada ou paths estagiados, o registro
  fica `failed`, `manual_cleanup_required` indica se ha estado residual possivel
  e a resolucao operacional permanece manual/controlada.
- rollback pos-commit usa revert commit local; rollback remoto/PR/merge remoto
  ainda nao existe.
