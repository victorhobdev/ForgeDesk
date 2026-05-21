# Merge Governance Contract

Status: M8.1 - Governed Mutable Merge Beta iniciado em fatia controlada  
Escopo: readiness forte + merge remoto governado, sem deploy  
Data de referencia: 2026-05-20

## 1. Objetivo

Merge governado e uma mutacao remota critica e separada de:

- PR creation;
- deploy;
- cleanup;
- status sync.

Merge nao implica deploy. Deploy continua bloqueado por contrato proprio.

Endpoints:

```http
GET /remote-prs/{remote_pr_id}/merge-readiness
POST /remote-prs/{remote_pr_id}/merge
```

## 2. Pre-condicoes Obrigatorias

Merge so pode ser permitido quando:

- `RemotePullRequest` existe;
- PR remoto foi criado com `pr_created=true`;
- `pr_url`, `pr_number` e `remote_pr_id` existem;
- status remoto foi atualizado recentemente;
- source branch e target branch batem com snapshots validados;
- PR esta aberto;
- PR nao esta draft;
- review exigido esta aprovado;
- checks exigidos passaram e nao ha pending/failing;
- mergeability do provider esta comprovada;
- staleness e false para task, delivery, PatchReview e PatchApplication;
- lineage local esta completo;
- local checks validos existem no contexto atual;
- PatchApplication esta aplicada;
- GitDelivery e RemotePullRequest nao possuem `manual_cleanup_required`;
- nao ha branch residual/incerta bloqueante;
- credencial e permissao remota foram validadas;
- confirmacao explicita e especifica foi fornecida.

## 3. Confirmacao Explicita

Payload de merge:

- `confirm_remote_merge=true`;
- `expected_remote_pr_id`;
- `expected_pr_number`;
- `expected_source_branch`;
- `expected_target_branch`;
- `expected_head_sha`;
- `expected_merge_method`;
- `confirmation_phrase`.

A confirmacao deve casar com PR, branch, commit/head SHA, target e metodo.

Frase esperada:

```text
merge remote-pr {remote_pr_id} pr {pr_number} commit {head_sha} method {merge_method}
```

## 4. Metodo De Merge

Politica inicial conservadora:

- somente `squash` e permitido em M8.1;
- `merge` e `rebase` permanecem fora do escopo;
- nao ha auto-merge;
- nao ha deploy pos-merge.

## 5. Estados

Estados de merge:

- `merge_not_ready`;
- `merge_ready`;
- `merge_blocked`;
- `merge_in_progress`;
- `merged`;
- `merge_failed`;
- `merge_uncertain`;
- `manual_cleanup_required`.

## 6. Failure Handling

- PR fechado: `merge_blocked`, revalidar status remoto.
- PR ja mergeado: `merge_blocked`, nao tentar nova mutacao.
- Branch/head SHA divergente: `merge_blocked`, revalidar lineage/status.
- Checks stale/pending/failing: `merge_blocked`, refresh status antes de tentar.
- Review stale/ausente: `merge_blocked`, nova review no contexto atual.
- Merge conflict/provider rejeita: `merge_failed`, registrar artifact auditavel.
- Mergeability unknown: `merge_blocked`, refresh status antes de tentar.
- Timeout ou erro HTTP apos tentativa: `merge_uncertain`, `manual_cleanup_required=true`.
- API ambigua: `merge_uncertain`, `manual_cleanup_required=true`.
- Merge possivelmente executado mas persistencia local falhou: tratar como
  `merge_uncertain` e reconciliar manualmente antes de nova tentativa.
- Token/secret em erro remoto: sanitizar response, snapshots e artifacts.
- Rate limit: `merge_failed` ou `merge_uncertain` conforme resposta, sem retry
  automatico nesta fase.

## 7. Seguranca

Proibido:

- deploy;
- auto-merge;
- merge sem confirmacao explicita;
- merge com status/reviews/checks stale;
- merge com cleanup pendente;
- merge se branch/head SHA divergirem;
- shell/CLI arbitrario;
- token em logs/artifacts;
- worker/scheduler/queue.

O provider inicial e GitHub-first via API. Token fica apenas em memoria.
