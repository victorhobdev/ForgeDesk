# Permission Safety Policy

Status: contrato P22, matriz expandida P29  
Escopo: ForgeDesk / Task Core / Control Plane  
Data de referencia: 2026-05-18

## Objetivo

Este documento define um esqueleto de politica para acoes futuras sem implementar execucao.

O policy preview classifica uma acao hipotetica. Ele nao executa comando, nao altera arquivo, nao opera Git, nao chama agente e nao cria worker.

Versao ativa da matriz:

```text
p29-tool-permission-matrix-v1
```

Endpoint read-only:

```http
POST /tasks/{task_id}/permission/preview
```

## Classes de Acao

P29 expandiu a matriz em:

```text
docs/TOOL_PERMISSION_MATRIX.md
```

Classes reconhecidas pelo service:

- `read_only`
- `read_project_metadata`
- `read_project_files`
- `file_read`
- `write_project_files`
- `file_write`
- `run_tests`
- `run_commands`
- `run_arbitrary_command`
- `git_status`
- `git_diff`
- `git_read`
- `git_branch`
- `git_commit`
- `git_push`
- `git_write`
- `network_access`
- `network`
- `secret_access`
- `secrets_access`
- `deploy`
- `rollback`
- `external_executor`

## Decisoes

Decisoes possiveis:

- `allowed_for_planning`
- `requires_human_approval`
- `blocked`
- `out_of_scope`

No P22, apenas `read_only` pode retornar `allowed_for_planning`. Isso ainda significa planejamento, nao runtime operacional.

No P29, classes read-only futuras como `read_project_metadata`, `read_project_files`,
`file_read`, `git_status`, `git_diff` e `git_read` tambem podem retornar
`allowed_for_planning`. Isso continua sendo planejamento, nao runtime
operacional.

Todas as demais acoes exigem aprovacao futura ou ficam bloqueadas, mesmo quando
`execution_readiness.is_candidate = true`.

Classes desconhecidas ficam `blocked` por default, com
`allowed_in_current_runtime = false`.

No P26, `ExecutionApprovalPolicyService` pode consultar o permission preview
como input de eligibility de `execution_approval`. Isso nao transforma policy
preview em enforcement operacional real e nao cria permissao para executar.

No P28, `DryRunExecutionPlannerService` usa policy como input para listar
permissoes e blockers futuros. Dry-run nao executa actions classificadas pela
policy.

## Regras

- Readiness nao concede permissao.
- Acoes destrutivas nunca sao aprovadas silenciosamente.
- Escrita em arquivos exige approval/gate/service futuro.
- Comandos exigem approval/gate/service futuro.
- Git exige approval/gate/service futuro.
- Deploy permanece bloqueado.
- O preview nao cria `TaskEvent`, `GateDecision`, `GateState` ou alteracao de `Task.status`.
- O response publico expoe `requires_sandbox`, `requires_logging`,
  `requires_rollback_plan`, `allowed_in_dry_run` e
  `allowed_in_current_runtime`.

## Fora de Escopo

Ainda nao existe:

- executor;
- shell runner;
- Git runtime;
- branch/commit/push;
- deploy;
- RBAC completo;
- sandbox;
- secrets manager;
- approval humano operacional.
