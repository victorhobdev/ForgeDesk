# Guided Delivery Flow Contract

Status: M3 - Guided Delivery Flow Alpha concluido em fatia usavel
Escopo: read model ampliado + UI minima segura
Data de referencia: 2026-05-20

## 1. Objetivo

Expor uma leitura consolidada do fluxo governado da task para orientar o
operador sobre estado atual, proximo passo seguro, blockers, warnings,
artifacts/logs e estado de PR remoto.

Endpoint:

```http
GET /tasks/{task_id}/guided-delivery-flow
```

## 2. Garantias

- read-only;
- nao chama provider;
- nao roda shell;
- nao opera Git;
- nao cria fila, worker ou scheduler;
- nao faz push, PR, merge ou deploy;
- retorna `next_action`, blockers, warnings, referencias, lineage resumido,
  artifacts/logs recentes, status de PatchProposal, PatchReview,
  PatchApplication, LocalCheckRun, GitDelivery e RemotePullRequest;
- retorna flags explicitas `merge_enabled=false`, `deploy_enabled=false`,
  `shell_enabled=false` e `worker_scheduler_enabled=false`.

A UI consome este endpoint e renderiza uma secao Guided Delivery Flow. Ela nao
renderiza controles de merge, deploy, shell livre, worker, scheduler ou queue.
Na fatia M3, a unica acao operacional integrada e refresh read-only do status
de PR remoto quando o backend retornar `refresh_remote_pr_status` como acao
disponivel.

## 3. Next Actions

A primeira fatia suporta:

- `start_runtime_diagnostic_attempt`;
- `create_patch_proposal`;
- `review_patch_proposal`;
- `apply_patch`;
- `run_local_check`;
- `create_git_delivery`;
- `prepare_remote_pr`;
- `validate_remote_pr`;
- `push_remote_pr`;
- `create_remote_pr`;
- `refresh_remote_pr_status`;
- `monitor_remote_pr`;
- acoes de bloqueio para review/application stale e cleanup manual.

## 4. UI

- mostra progresso por etapa;
- mostra estado atual e proximo passo;
- mostra blockers e warnings;
- mostra artifacts/logs recentes;
- mostra URL/numero/estado/reviews/checks do PR remoto quando existirem;
- mostra acoes bloqueadas permitidas para a UI, sempre com motivo;
- nao exibe token/secret.

## 5. Fora de Escopo

- botoes mutaveis para delivery remoto;
- merge/deploy;
- scheduler/queue;
- provider runtime agent.
