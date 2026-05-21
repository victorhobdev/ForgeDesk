# Provider & Agent Registry

Status: contrato P23, atualizado por Runtime Alpha e reviewer local  
Escopo: ForgeDesk / Task Core / Control Plane / Runtime Alpha / PatchReview  
Data de referencia: 2026-05-18

## Objetivo

Este documento define o registry para providers e papeis de agentes.

O registry e catalogo/read model. Ele nao chama provider, nao opera Git, nao
inicia worker e nao concede permissao operacional. Runtime Alpha possui
`diagnostic_agent`; PatchReview possui `reviewer_agent` deterministico/local.

Endpoints read-only:

```http
GET /registry/providers
GET /registry/agent-roles
```

## Providers

Provider atual registrado:

- `omniroute`

Uso atual:

- qualification oficial via `POST /tasks/{task_id}/qualify`.

O registry retorna apenas booleans seguros, como `base_url_configured` e `credentials_configured`. Ele nao retorna URL, API key, headers, prompt, payload bruto ou segredo.

## Agent Roles

Roles registrados:

- `diagnostic_agent`
- `reviewer_agent`
- `control_agent`
- `reviewer`
- `future_execution_agent`

Runtime Alpha:

- `diagnostic_agent`;
- `enabled = true`;
- `runtime_enabled = true`;
- `allowed_actions = ["read_only"]`;
- sem shell, Git, rede, secrets, patch ou worker.

PatchReview:

- `reviewer_agent`;
- `enabled = true`;
- `runtime_enabled = true`;
- `allowed_actions = ["read_only"]`;
- revisa apenas PatchProposal;
- sem provider externo, shell, Git, rede, secrets, aplicacao de patch ou worker.

Demais roles continuam catalogo:

- `enabled = false`;
- `runtime_enabled = false`;
- execution role fica `status = disabled`;
- roles planejados nao executam nada;
- roles nao concedem permissao.

## Regras

- Registry nao e scheduler.
- Registry nao e worker.
- Registry nao e executor.
- Registry nao chama OmniRoute.
- Registry nao executa agente por si so.
- Registry nao valida `TaskExecutionPlan.required_agent_roles` nesta fase.
- Registry nao substitui Permission / Safety Policy.
- Registry nao transforma `source_type = future_agent` em runtime ativo.

## Relacao Com Policy

Qualquer role futuro que precise escrever arquivos, rodar comandos, operar Git ou fazer deploy deve passar por policy/approval/gate/service proprio.

`execution_readiness.is_candidate = true` nao habilita role.

`PermissionPolicyService` continua sendo apenas preview/read-only e nao executa actions.

## Fora de Escopo

Ainda nao existe:

- prompt execution;
- provider routing complexo;
- fila;
- worker;
- scheduler;
- Git remoto/PR/push;
- selecao automatica ampla de agente por task;
- reviewer com LLM/provider externo.
