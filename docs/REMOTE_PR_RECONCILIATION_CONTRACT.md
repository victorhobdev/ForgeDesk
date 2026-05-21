# Remote PR Reconciliation Contract

Status: M4 - Remote Branch Cleanup / Manual Reconciliation Beta concluido em fatia conservadora
Escopo: reconciliacao read-only + resolucao manual auditavel
Data de referencia: 2026-05-20

## 1. Objetivo

Tratar estados `manual_cleanup_required` e `remote_branch_residual` sem abrir
cleanup remoto automatico perigoso.

Endpoints:

```http
POST /remote-prs/{remote_pr_id}/reconcile-remote
POST /remote-prs/{remote_pr_id}/resolve-manual-cleanup
```

## 2. Garantias

- reconciliacao remota usa somente API read-only do provider;
- provider inicial e GitHub-first;
- token fica somente em memoria e respostas/snapshots sao sanitizados;
- resolucao manual nao chama provider remoto;
- nao roda shell;
- nao usa CLI;
- nao executa `git push`;
- nao apaga branch remota;
- nao faz merge;
- nao faz deploy;
- nao cria worker, scheduler ou queue.

## 3. Reconciliacao Read-Only

`POST /remote-prs/{remote_pr_id}/reconcile-remote` consulta a branch remota
esperada e registra:

- `reconciliation_status`;
- `reconciliation_snapshot`;
- `reconciliation_checked_at`;
- `reconciliation_remote_branch_exists`;
- flags auditaveis `calls_remote`, `mutates_remote=false`, `uses_shell=false`,
  `uses_cli=false`, `pushes=false`, `creates_remote_pr=false`,
  `deploys=false`.

Estados esperados:

- `blocked`;
- `reconciled`;
- `remote_branch_absent`;
- `remote_branch_residual`;
- `diverged`;
- `failed`.

## 4. Resolucao Manual

`POST /remote-prs/{remote_pr_id}/resolve-manual-cleanup` registra que um
operador resolveu a pendencia fora do ForgeDesk. Exige:

- `confirm_manual_resolution=true`;
- `remote_pr_id` no payload igual ao path param;
- `resolution_note`;
- `resolved_by`;
- frase exata `resolve remote-pr-cleanup {remote_pr_id}`;
- existencia de pendencia `manual_cleanup_required` ou `remote_branch_residual`.

A resolucao manual limpa somente flags locais de cleanup e persiste:

- `manual_resolution_note`;
- `manual_resolved_by`;
- `manual_resolved_at`;
- snapshot auditavel de resolucao.

## 5. Fora de Escopo

- deletar branch remota automaticamente;
- force push;
- merge;
- deploy;
- shell livre ou comando arbitrario;
- UI especifica de cleanup remoto;
- worker/scheduler/queue.
