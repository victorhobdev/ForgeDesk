# Audit Retention Policy

Status: M5 - Audit Retention / Tombstone Beta concluido em fatia conservadora  
Escopo: Governed Local Delivery Alpha / Remote PR Delivery Beta / registros criticos de auditoria  
Data de referencia: 2026-05-20

## Objetivo

Este contrato define quais registros do ForgeDesk sao trilha critica de
auditoria e como devem ser tratados ate existir uma politica administrativa
completa de retencao, exportacao e delecao.

Nao cria RBAC, object storage, cleanup job, worker, scheduler ou infraestrutura
de lifecycle automatizado.

Endpoint read-only:

```http
GET /audit-retention/policy
```

Esse endpoint retorna inventario de registros criticos, rotas DELETE ativas,
flags de cleanup automatico e risco conhecido de cascade. Ele nao altera dados.

## Audit Records Criticos

Sao audit records criticos:

- `ExecutionAttempt`;
- `ExecutionResult`;
- `ExecutionLog`;
- `ExecutionArtifact`;
- `PatchProposal`;
- `PatchApplication`;
- `PatchReview`;
- `AgentAssignment`;
- `AgentConflict`;
- `GitDelivery`;
- `GitDeliveryRollback`;
- `LocalCheckRun`;
- `RemotePullRequest`.

Esses registros formam o lineage do milestone `Governed Local Delivery Alpha`
e do `Remote PR Delivery Beta`.
Eles devem ser preservados para explicar quem executou, com qual contexto, qual
artifact foi produzido, qual decisao foi tomada e qual efeito local ocorreu.

## Politica Atual

O produto nao possui endpoints operacionais de delete para audit records.

Deletes administrativos futuros nao devem apagar audit records criticos sem
antes preservar um snapshot/export auditavel contendo:

- ids das entidades afetadas;
- `task_id` e `project_id`;
- status;
- `context_hash`;
- referencias de artifacts;
- hashes/tamanhos dos artifacts;
- metadata de falha/rollback/readiness quando existir.
- metadata de push/PR remoto, incluindo URL/numero/ID remoto e status quando
  existir.

Artifacts criticos persistentes usam `cleanup_eligible = false` e
`retention_policy = retain_until_explicit_cleanup`.

## Cascades Atuais

As FKs atuais ainda usam cascades em varios relacionamentos com `tasks`,
`projects` e entidades-pai. Esse desenho foi mantido nesta fase para evitar uma
mudanca ampla de schema sem contrato administrativo completo.

A mitigacao alpha e operacional:

- nao ha rota ativa de delete para audit records;
- nao ha cleanup automatico;
- nao ha worker/scheduler de delecao;
- `GET /audit-retention/policy` torna essas garantias observaveis e testaveis;
- qualquer delecao administrativa futura deve preservar snapshot antes de tocar
os registros criticos.

Alterar cascades para `RESTRICT`, tombstone ou snapshot materializado fica
reservado para um milestone de retencao administrativa. A fatia M5 marca
`schema_change_deferred = true` para deixar explicito que a mitigacao atual nao
e uma alteracao historica de FKs.

## Fora De Escopo

- delecao administrativa completa;
- RBAC;
- legal hold;
- object storage externo;
- lifecycle automatico de artifacts;
- cleanup job;
- worker, scheduler ou queue.
