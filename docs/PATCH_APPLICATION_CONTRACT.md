# Patch Application Contract

Status: implementado no backend  
Escopo: Bloco 7 / aplicacao local controlada  
Data de referencia: 2026-05-18

## Implementado

`PatchApplication` aplica localmente uma `PatchProposal` aceita, sem usar Git
como mecanismo de aplicacao.

Endpoints:

```http
POST /patch-proposals/{proposal_id}/applications
GET /patch-applications/{application_id}
POST /patch-applications/{application_id}/rollback
```

## Controles

- exige `approved_for_application = true`;
- exige proposal em `accepted_for_application_later`;
- bloqueia se `context_hash` estiver stale;
- revalida artifact do diff por SHA-256;
- aplica somente paths validados na proposal;
- grava backup antes de escrever;
- faz rollback automatico em falha;
- permite rollback explicito com aprovacao;
- grava artifact de rollback com status por arquivo;
- distingue rollback completo, parcial e falha antes de iniciar;
- mantem a aplicacao em `rollback_partial` ou `rollback_failed` quando a
  restauracao nao termina com sucesso;
- nao cria branch, commit, PR, push ou deploy.

## Rollback

Rollback explicito usa o backup persistido da aplicacao e revalida cada path
pelo path guard antes de restaurar. O report de rollback registra:

- `status`;
- `outcome`;
- arquivos restaurados;
- arquivos que falharam;
- arquivos nao iniciados;
- contadores de restored/failed/not_started.

Status possiveis:

- `rolled_back`: todos os arquivos foram restaurados;
- `rollback_partial`: ao menos um arquivo foi restaurado e depois houve falha;
- `rollback_failed`: a falha ocorreu antes de restaurar qualquer arquivo.

Rollback parcial ou falho retorna erro operacional e permanece auditavel via
`rollback_artifact_id`; ele nao e reportado como sucesso total.

## Limitacoes

- nao detecta working tree sujo fora do escopo sem Git; essa verificacao fica
  no Bloco 10, antes do commit local;
- suporta patch textual UTF-8;
- nao executa testes locais.
