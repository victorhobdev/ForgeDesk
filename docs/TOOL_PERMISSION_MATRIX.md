# Tool Permission Matrix

Status: contrato e matriz P29, atualizado por Runtime Alpha  
Escopo: ForgeDesk / Task Core / Control Plane / Runtime Alpha / future tools  
Data de referencia: 2026-05-18

Versao ativa: `p29-tool-permission-matrix-v1`

## Objetivo

Este documento define a matriz de permissoes para ferramentas futuras e para o
Runtime Alpha read-only atual.

P29 nasceu sem ferramenta real. Runtime Alpha agora implementa apenas ferramentas
internas allowlisted, sem file reader operacional do projeto real, file writer no
working tree, shell runner, Git service, deploy, network tool, secrets manager,
fila, worker ou scheduler.

## Regras Gerais

- Readiness nao concede permissao.
- `execution_readiness` nao concede permissao.
- Approval nao executa automaticamente.
- Policy continua avaliativa para previews e tambem e usada no preflight do Runtime Alpha.
- Dry-run pode listar classes de tool, mas nao executa.
- Acoes destrutivas exigem approval, sandbox, logging e rollback plan.
- Somente `read_only` fica `allowed_in_current_runtime = true`, e apenas com sandbox/logging.

## Classes

| Classe | Decision default | Destrutiva | Approval | Sandbox | Logging | Rollback | Dry-run | Runtime atual |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `read_only` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | sim |
| `read_project_metadata` | `allowed_for_planning` | nao | nao | nao | sim | nao | sim | nao |
| `read_project_files` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | nao |
| `file_read` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | nao |
| `write_project_files` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `file_write` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `run_tests` | `requires_human_approval` | nao | sim | sim | sim | nao | sim | nao |
| `run_commands` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `run_arbitrary_command` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `git_status` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | nao |
| `git_diff` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | nao |
| `git_read` | `allowed_for_planning` | nao | nao | sim | sim | nao | sim | nao |
| `git_branch` | `requires_human_approval` | nao | sim | sim | sim | nao | sim | nao |
| `git_commit` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `git_push` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `git_write` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `network_access` | `requires_human_approval` | nao | sim | sim | sim | nao | sim | nao |
| `network` | `requires_human_approval` | nao | sim | sim | sim | nao | sim | nao |
| `secret_access` | `blocked` | sim | sim | sim | sim | nao | sim | nao |
| `secrets_access` | `blocked` | sim | sim | sim | sim | nao | sim | nao |
| `deploy` | `blocked` | sim | sim | sim | sim | sim | sim | nao |
| `rollback` | `requires_human_approval` | sim | sim | sim | sim | sim | sim | nao |
| `external_executor` | `blocked` | sim | sim | sim | sim | sim | sim | nao |

## Implementacao Atual

`PermissionPolicyService` classifica essas action classes de forma
deterministica. Runtime Alpha usa a mesma policy para enforcement de preflight.

O service de policy nao executa tools, nao chama shell, nao opera Git, nao chama
provider, nao altera `Task.status`, nao cria `TaskEvent` e nao cria
`GateDecision`.

Classes desconhecidas retornam `blocked` por default, exigem aprovacao futura,
sandbox e logging, e permanecem `allowed_in_current_runtime = false`.

## Fora De Escopo

P29/Runtime Alpha nao cria:

- shell livre;
- shell;
- command runner;
- Git service operacional;
- sandbox para leitura/escrita do projeto real;
- file writer;
- test runner;
- deploy;
- secrets access;
- network egress;
- provider runtime.

## Regra Final

```text
Matriz classifica.
Matriz nao executa por si so.
Matriz concede apenas `read_only` para Runtime Alpha.
Readiness nao substitui approval, policy, sandbox, logging ou rollback.
```

## Relacao Com Pre-Execution Checklist

O P30 usa a matriz como input do checklist em
`docs/PRE_EXECUTION_REVIEW_CHECKLIST.md`.

Policy nao permitida para planejamento torna o checklist falso. Isso ainda nao
executa tool e nao aplica enforcement operacional real.
