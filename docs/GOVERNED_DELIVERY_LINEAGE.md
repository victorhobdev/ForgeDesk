# Governed Delivery Lineage

Status: implementado no backend  
Escopo: Governed Local Delivery Alpha / read model  
Data de referencia: 2026-05-19

## Objetivo

`GET /tasks/{task_id}/governed-delivery-lineage` fornece uma leitura read-only
do fluxo local governado:

```text
Task
-> ExecutionAttempt / ExecutionResult / ExecutionArtifact
-> PatchProposal
-> PatchReview
-> PatchApplication
-> AgentAssignment / AgentConflict
-> GitDelivery
-> LocalCheckRun
-> GitDeliveryRollback
```

O endpoint nao cria acao, nao aplica patch, nao roda shell, nao opera Git e nao
altera estado. Ele existe para inspeção de lineage sem acesso direto ao banco.

## Contrato

O response informa:

- `milestone_name = Governed Local Delivery Alpha`;
- `current_context_hash`;
- nodes com `kind`, `status`, `parent_ids`, `context_hash`,
  `effective_stale`, resumo e metadata segura;
- links entre entidades;
- flags fixas: `remote_actions_enabled = false`, `shell_allowed = false`,
  `deploy_allowed = false`.

## UI

A UI ativa mostra uma leitura read-only do lineage com milestone, flags de
seguranca, contagens por tipo e registros recentes. Ela nao expoe acoes
operacionais desse fluxo.

## Limites

A capacidade atual e read-only. Acoes de apply, rollback, commit ou PR nao
devem ser inferidas a partir desse endpoint.
