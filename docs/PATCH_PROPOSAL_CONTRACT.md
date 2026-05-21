# Patch Proposal Contract

Status: implementado no backend  
Escopo: Bloco 6 / proposal sem aplicacao direta  
Data de referencia: 2026-05-18

## Implementado

`PatchProposal` registra um unified diff revisavel, vinculado a Task, Project,
ExecutionRequest, ExecutionOperation, ExecutionAttempt, ExecutionResult,
ExecutionArtifact e `context_hash`.

Endpoints:

```http
POST /execution-attempts/{attempt_id}/patch-proposals
GET /execution-attempts/{attempt_id}/patch-proposals
GET /patch-proposals/{proposal_id}
POST /patch-proposals/{proposal_id}/review-status
POST /patch-proposals/{proposal_id}/staleness-check
```

## Controles

- nao aplica patch;
- nao altera working tree real;
- valida tamanho maximo do diff;
- valida quantidade maxima de arquivos;
- bloqueia path absoluto, `..`, traversal e path fora do project root;
- valida allowed paths;
- bloqueia proposal stale;
- grava diff como artifact persistente fora do sandbox temporario.

## Fora De Escopo

- aplicacao automatica;
- Git;
- PR;
- deploy;
- shell livre;
- provider externo.
