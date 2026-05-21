# Artifact Lifecycle Contract

Status: implementado no backend
Escopo: Runtime Alpha / PatchProposal / PatchReview / PatchApplication / LocalCheckRun / GitDeliveryRollback
Data de referencia: 2026-05-19

## Storage Atual

Artifacts persistentes gravados por `ArtifactStorageService` ficam em:

```text
~/.forgedesk/artifacts/{namespace}/{owner_id}/{filename}
```

Nos testes, esse root e substituido por um diretorio temporario controlado.

Artifacts do Runtime Alpha que vivem dentro do sandbox temporario usam metadata
`retention_policy = sandbox_workspace_cleanup` e `cleanup_eligible = true`.
Eles sao evidencia de attempt diagnostico, mas dependem do ciclo de vida do
sandbox.

Artifacts criticos de proposal, review, application, backup, rollback,
`local_check_report` e `git_delivery_rollback_report` usam
`retention_policy = retain_until_explicit_cleanup` e `cleanup_eligible = false`.
Eles nao dependem do diretorio temporario do sandbox.

## Metadata Obrigatoria

Artifacts persistentes devem carregar:

- `artifact_type`;
- `created_at`;
- `retention_policy`;
- `cleanup_eligible`;
- `size_bytes`;
- `content_hash`;
- `storage_policy_version`.

O registro `ExecutionArtifact` tambem preserva `size_bytes`, `sha256`, `kind`,
`path`, `task_id`, `project_id` e `execution_attempt_id`.

## Integridade

Revisao e aplicacao de patch revalidam SHA-256 antes de consumir artifacts
criticos. Hash divergente bloqueia a operacao e gera trilha auditavel quando o
fluxo ja possui entidade propria para isso.

Local checks de integridade leem apenas paths gerenciados pelo
`ArtifactStorageService`; paths que escapam do root configurado sao rejeitados.
Reports de local check e rollback pos-commit preservam `size_bytes`, `sha256`,
`artifact_type` e vinculo com attempt/task/project via `ExecutionArtifact`.

## Relacao Com Retencao De Auditoria

`docs/AUDIT_RETENTION_POLICY.md` define quais entidades sao audit records
criticos. Artifacts criticos vinculados a esses registros nao devem ser limpos
por rotina automatica e nao ha endpoint operacional de delete nesta fase.

## Limites

Nao existe object storage externo, job de cleanup, worker, scheduler ou endpoint
de limpeza automatica. Cleanup manual/operacional fica pendente para fase futura
com politica propria, sem remover evidencias criticas por padrao.
