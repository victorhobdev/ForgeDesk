# Agent Coordination Contract

Status: M7 - Multiagent Coordination Beta concluido em fatia sequencial  
Escopo: reviewer local, provider runtime estruturado e coordenacao sequencial ampliada  
Data de referencia: 2026-05-20

## Reviewer Agent

`reviewer_agent` e deterministico/local. Ele revisa `PatchProposal`, grava
artifact de review e emite decisao estruturada.

Endpoint:

```http
POST /patch-proposals/{proposal_id}/reviews
GET /patch-reviews/{review_id}
```

O reviewer nao aplica patch, nao chama provider externo, nao roda shell e nao
opera Git.

## Agent Assignment

`AgentAssignment` registra ownership sequencial por:

- path;
- task block;
- capability.

Endpoints:

```http
POST /tasks/{task_id}/agent-assignments
GET /tasks/{task_id}/agent-assignments
GET /agent-conflicts/{conflict_id}
POST /agent-conflicts/{conflict_id}/resolve
```

Se dois assignments ativos tentarem possuir o mesmo path, o sistema cria
`AgentConflict` e marca o novo assignment como `conflict`.

A fatia M7 tambem detecta conflito por:

- task block compartilhado;
- capability compartilhada.

Assignments sao fail-closed por role/capability. Roles ativas permitidas:

- `diagnostic_agent` com capability `diagnose`;
- `coordinator_agent` com capability `coordinate`;
- `provider_runtime_agent` com capability `structured_review`;
- `reviewer_agent` com capability `review`.

Roles futuras, como execution/coordinator amplos, devem entrar primeiro no
registry/contrato e nao sao aceitas implicitamente por `AgentAssignment`.

Assignments carregam `context_hash`, `current_context_hash` e
`effective_stale`. Quando o contexto atual da task diverge do contexto gravado
no assignment, `effective_stale = true`.

Assignments tambem persistem `decision_lineage` em metadata, incluindo
`current_context_hash`, `depends_on`, `ownership_kind`, capability solicitada e
quantidade de conflitos. Conflitos registram `conflict_keys` e lineage entre o
assignment bloqueado e o assignment existente.

Um assignment stale nao deve ser usado como ownership operacional sem
revalidacao. Na deteccao de conflito, somente assignments do contexto atual
contam como ownership ativo; assignments stale permanecem auditaveis, mas nao
liberam nem bloqueiam trabalho novo por si so.

## Fora De Escopo

- scheduler;
- worker;
- queue;
- concorrencia distribuida;
- merge automatico de outputs;
- agentes com autonomia ampla;
- provider externo para runtime agentico.
