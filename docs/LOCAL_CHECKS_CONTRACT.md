# Local Checks Contract

Status: implementado no backend  
Escopo: Governed Local Delivery Alpha  
Data de referencia: 2026-05-19

## Objetivo

`LocalCheckRun` registra validacoes locais internas e allowlisted para o fluxo
governado. Ele nao e shell runner, nao aceita comando arbitrario e nao executa
testes definidos pelo usuario.

## Checks Atuais

Checks para `PatchApplication`:

- `patch_application_artifacts_intact`;
- `patch_application_scope_intact`.

Checks para `GitDelivery`:

- `git_delivery_scope_intact`.

Qualquer nome fora da allowlist falha fechado com erro de validacao.

## Garantias

- cada check tem `task_id`, `project_id`, `context_hash`,
  `execution_attempt_id`, `execution_result_id` e artifact de report;
- checks stale persistem registro `blocked` quando aplicavel;
- reports sao `ExecutionArtifact(kind = local_check_report)`;
- artifact report carrega tipo, tamanho, hash, politica de retencao e metadata;
- checks nao usam shell livre, rede, secrets, worker, scheduler ou provider;
- checks de artifacts so leem paths gerenciados por `ArtifactStorageService`.

## Endpoints

```http
POST /patch-applications/{application_id}/local-checks
POST /git-deliveries/{delivery_id}/local-checks
GET /local-checks/{check_run_id}
```

## Fora de Escopo

- `pytest`, lint, formatador ou comando externo arbitrario;
- shell read/write;
- execucao de testes configurada pelo usuario;
- rede externa;
- cleanup automatico por worker/scheduler.
