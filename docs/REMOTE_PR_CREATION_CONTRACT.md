# Remote PR Creation Contract

Status: contrato operacional para M1 - Remote PR Creation Beta
Escopo: Remote PR Delivery Beta / criacao real de PR apos push controlado
Data de referencia: 2026-05-20

## 1. Objetivo

`Remote PR Creation Beta` permite criar um pull request remoto real somente
depois de um push remoto controlado e confirmado.

A criacao de PR e uma etapa separada de readiness, validacao remota e push. Ela
nao pode ocorrer como efeito colateral de prepare, validate-remote ou push.

O milestone permite:

- chamar provider GitHub-first por API;
- criar PR remoto para a branch ja publicada pelo push controlado;
- persistir URL, numero, ID remoto, titulo, status e artifact auditavel;
- registrar falhas sanitizadas.

O milestone nao permite:

- merge;
- deploy;
- shell livre;
- CLI de GitHub ou comando arbitrario;
- worker, scheduler ou queue;
- persistir, logar, retornar ou colocar token em artifact.

## 2. Preconditions Obrigatorias

O endpoint de criacao deve bloquear antes de chamar provider quando qualquer
condicao abaixo falhar:

- `RemotePullRequest` inexistente;
- `RemotePullRequest` nao preparado/validado;
- `push_performed != true`;
- `push_status != pushed`;
- `remote_branch` ausente;
- `remote_commit_sha` ausente;
- branch remota divergente da branch esperada;
- commit remoto divergente do commit esperado;
- target branch ausente ou divergente;
- provider ausente ou divergente;
- `manual_cleanup_required = true`;
- `remote_branch_residual = true`;
- validacao remota read-only ausente ou stale;
- `remote_validation_status != validated`;
- `credential_validated_remotely != true`;
- `remote_permission_validated != true`;
- `target_branch_validated_remotely != true`;
- source branch nao checada ou em conflito;
- review/local checks/staleness/lineage invalidos;
- readiness local atual divergente do snapshot validado;
- confirmacao explicita ausente, generica ou divergente.

## 3. Confirmacao Explicita

Endpoint:

```http
POST /remote-prs/{remote_pr_id}/create-pr
```

Payload minimo:

```json
{
  "confirm_remote_pr_creation": true,
  "remote_pr_id": "uuid",
  "git_delivery_id": "uuid",
  "expected_remote_branch": "forgedesk/task-123-change",
  "expected_remote_commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "expected_target_branch": "main",
  "expected_provider": "github",
  "title": "ForgeDesk delivery",
  "body": "Audited delivery details.",
  "confirmation_phrase": "create remote-pr <id> commit <sha>"
}
```

Regras:

- `confirm_remote_pr_creation` deve ser `true`;
- `remote_pr_id` deve bater com o path param;
- `git_delivery_id` deve bater com o delivery persistido;
- branch, commit, target e provider devem bater com o estado persistido;
- `confirmation_phrase` deve bater exatamente com a frase esperada;
- `title` nao pode ser vazio;
- `body` deve ser persistido somente em artifact auditavel sanitizado.

## 4. Provider

Provider inicial: GitHub-first por API HTTPS.

Permitido:

- `POST /repos/{owner}/{repo}/pulls`;
- headers fixos do GitHub;
- timeout limitado;
- token resolvido em memoria por `RemotePrCredentialService`.

Proibido:

- `gh` CLI;
- `git` para criar PR;
- shell;
- armazenar token;
- registrar headers de autorizacao;
- retornar corpo bruto se contiver segredo.

## 5. Persistencia e Estados

`RemotePullRequest` deve registrar:

- `provider`;
- `pr_created`;
- `pr_created_at`;
- `pr_url`;
- `pr_number`;
- `remote_pr_id`;
- `pr_title`;
- `pr_body_artifact_id` ou referencia auditavel equivalente;
- `pr_creation_status`;
- `failure_stage`;
- `failure_reason`;
- `manual_cleanup_required`;
- metadata sanitizada.

Status esperados para PR creation:

- `pr_creation_blocked`;
- `pr_creation_in_progress`;
- `pr_created`;
- `pr_already_exists`;
- `pr_creation_failed`;
- `pr_creation_uncertain`.

## 6. Failure Handling

Falhas antes da chamada remota:

- status `pr_creation_blocked`;
- `manual_cleanup_required = false`;
- `mutates_remote = true` no response do endpoint;
- `calls_remote = false` na metadata da tentativa.

Falhas remotas confirmadas:

- status `pr_creation_failed`;
- erro sanitizado;
- artifact de failure report;
- retry exige nova validacao conforme staleness.

PR ja existente:

- se o provider retornar PR existente com URL, numero e ID claros, persistir
  como `pr_already_exists` sem tentar criar outro PR;
- se a resposta for ambigua, usar `pr_creation_uncertain`.

Resposta ambigua ou falha apos possivel criacao:

- status `pr_creation_uncertain`;
- `manual_cleanup_required = true`;
- bloquear novas mutacoes ate reconciliacao futura;
- nunca tentar merge ou deploy.

## 7. Response

Response deve incluir:

- `pr_created`;
- `pr_url`;
- `pr_number`;
- `remote_pr_id`;
- `provider`;
- `pr_creation_status`;
- `failure_stage`;
- `failure_reason`;
- `manual_cleanup_required`;
- `mutates_remote = true`;
- `pushes = false`;
- `creates_remote_pr = true` somente quando PR criado ou existente claro;
- `deploys = false`.

## 8. Testes Minimos

O milestone deve testar:

- bloqueia sem push;
- bloqueia `push_status` diferente de `pushed`;
- bloqueia branch remota ausente;
- bloqueia commit remoto divergente;
- bloqueia target branch ausente;
- bloqueia sem confirmacao explicita;
- bloqueia confirmacao divergente;
- bloqueia cleanup pending;
- bloqueia validacao remota stale;
- bloqueia review/local checks invalidos;
- cria PR com provider fake;
- nao faz merge;
- nao faz deploy;
- nao usa shell;
- nao usa CLI arbitrario;
- nao vaza token;
- trata PR ja existente;
- trata resposta ambigua da API;
- registra falha auditavel.

## 9. Criterio de Saida

M1 esta concluido quando uma `RemotePullRequest` com push controlado
confirmado consegue criar PR remoto real via provider fake/GitHub API sem shell
ou CLI, persistindo dados do PR e audit trail sanitizado, com suite backend
verde e sem abrir merge/deploy.
