# Remote PR Status / Review Sync Contract

Status: contrato operacional implementado para M2 - Remote PR Status / Review Sync Beta
Escopo: Remote PR Delivery Beta / refresh remoto read-only apos PR criado
Data de referencia: 2026-05-20

## 1. Objetivo

Permitir que o ForgeDesk consulte e persista o estado remoto de um PR ja criado,
sem executar merge, deploy, aprovacao remota, comentario ou qualquer mutacao no
provider.

Endpoint:

```http
POST /remote-prs/{remote_pr_id}/refresh-status
```

Apesar de gravar snapshot local auditavel, a operacao e read-only no remoto e
deve responder `mutates_remote = false`.

## 2. Preconditions

Bloquear antes de chamar provider quando:

- `RemotePullRequest` nao existe;
- `pr_created != true`;
- `pr_number` ausente;
- `remote_pr_id` ausente;
- `pr_url` ausente;
- provider diferente de `github`;
- credencial ausente;
- `manual_cleanup_required = true`;
- `remote_commit_sha` ausente.

## 3. Provider

Provider inicial: GitHub-first via API.

Chamadas permitidas:

- `GET /repos/{owner}/{repo}/pulls/{number}`;
- `GET /repos/{owner}/{repo}/pulls/{number}/reviews`;
- `GET /repos/{owner}/{repo}/commits/{sha}/status`.

Proibido:

- `POST`, `PATCH`, `PUT` ou `DELETE` no provider;
- merge;
- approve/request changes/comment;
- deploy;
- shell;
- GitHub CLI;
- token em log, response ou artifact.

## 4. Persistencia

`RemotePullRequest` registra:

- `pr_remote_state`;
- `pr_merged`;
- `pr_review_status`;
- `pr_checks_status`;
- `pr_status_snapshot`;
- `pr_status_checked_at`.

O snapshot deve conter somente dados sanitizados e flags como `calls_remote`,
`mutates_remote = false`, `uses_shell = false`, `uses_cli = false`,
`pushes = false`, `creates_remote_pr = false` e `deploys = false`.

## 5. Fora de Escopo

- merge governance;
- deploy governance;
- polling;
- worker/scheduler/queue;
- aprovar ou comentar PR remoto;
- status checks mutaveis;
- cleanup remoto.

## 6. Testes Minimos

- bloqueia sem PR criado;
- consulta status/reviews/checks com provider fake;
- persiste snapshot read-only;
- nao faz merge;
- nao faz deploy;
- nao usa shell;
- nao usa CLI;
- nao vaza token;
- falhas remotas ficam auditaveis e sanitizadas.
