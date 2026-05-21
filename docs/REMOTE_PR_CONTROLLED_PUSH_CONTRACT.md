# Remote PR Controlled Push Contract

Status: contrato operacional implementado no backend para push controlado
Escopo: Remote PR Delivery Beta / primeira mutacao remota governada
Data de referencia: 2026-05-20

## 1. Objetivo

O push controlado sera a primeira mutacao remota permitida pelo ForgeDesk no
milestone `Remote PR Delivery Beta`.

Ele existe para publicar no remoto exatamente o commit local ja produzido por
um `GitDelivery` governado, antes de qualquer criacao real de PR remoto.

O push controlado deve:

- depender de `GitDelivery` local valido;
- depender de `RemotePullRequest` preparado;
- depender de snapshot recente de validacao remota read-only;
- depender de confirmacao explicita e especifica da operacao remota;
- preservar audit trail completo antes, durante e depois da mutacao;
- registrar resultado, branch remota e falhas de forma sanitizada;
- nao criar PR automaticamente na mesma etapa; a criacao real de PR pertence ao
  contrato separado `docs/REMOTE_PR_CREATION_CONTRACT.md`;
- nao fazer merge;
- nao fazer deploy.

Este documento define a operacao ativa de push controlado. Ele nao autoriza
criacao implicita de PR, merge, deploy ou qualquer outro efeito remoto.

## 2. Estado Atual

O ForgeDesk ja possui:

- `GitDelivery` local com branch e commit controlados;
- `RemotePullRequest` persistido como intencao/snapshot de PR remoto futuro;
- `POST /git-deliveries/{delivery_id}/remote-prs/prepare`;
- `POST /git-deliveries/{delivery_id}/remote-prs/validate-remote`;
- readiness forte em `GET /git-deliveries/{delivery_id}/remote-pr-readiness`;
- snapshots de credencial sem segredo;
- validacao remota read-only GitHub-first;
- flags explicitas `push_performed = false` e `pr_created = false`;
- `mutates_remote = false` em prepare, readiness e validate-remote.
- `POST /remote-prs/{remote_pr_id}/push` como primeira mutacao remota
  governada, confirmada e auditavel;
- `POST /remote-prs/{remote_pr_id}/create-pr` como etapa posterior separada,
  apos push confirmado.

Ainda nao existe:

- merge;
- deploy;
- shell livre;
- worker, scheduler ou queue;
- provider runtime agent.

Existe agora PR remoto real via API GitHub-first, somente pelo endpoint
separado de criacao apos `push_status = pushed`.

## 3. Pre-condicoes Obrigatorias

Push remoto so pode ocorrer quando todas as condicoes abaixo forem verdadeiras.
Qualquer ausencia deve bloquear a operacao antes de chamar Git.

### GitDelivery local

- `GitDelivery.status` esta em estado valido para entrega, hoje `committed`;
- `GitDelivery.commit_sha` existe e e um SHA valido;
- o commit local existe no repositorio controlado;
- a branch local registrada existe;
- a branch local corresponde ao delivery;
- o HEAD da branch local corresponde ao commit registrado;
- o `cwd`/repo e controlado pelo ForgeDesk;
- a working tree nao esta em estado inconsistente;
- nao ha dirty paths fora do escopo governado;
- `manual_cleanup_required = false`;
- nao ha rollback inconsistente pendente para o delivery;
- o commit contem somente arquivos dentro do escopo da `PatchApplication` e do
  `GitDelivery.changed_paths`;
- `GitDelivery.changed_paths` continua dentro do escopo original de
  `PatchApplication.changed_paths`;
- o escopo de arquivos do commit corresponde ao que foi aprovado/aplicado.

### Lineage, review e checks

- lineage completo entre task, proposal, application, checks e GitDelivery;
- `PatchApplication.status = applied`;
- review aprovado, valido e nao stale;
- local checks exigidos existem, sucederam e nao estao stale;
- staleness/effective stale e falso para os registros relevantes;
- task, proposal, application e delivery ainda compartilham o contexto esperado.

### RemotePullRequest e validacao remota

- existe `RemotePullRequest` associado ao `GitDelivery`;
- o `RemotePullRequest` aponta para o mesmo `task_id`, `project_id`,
  `commit_sha`, `source_branch`, `target_branch` e `remote_name` esperados;
- existe snapshot de validacao remota read-only;
- o snapshot de validacao remota e recente conforme janela operacional futura;
- `credential_validated_remotely = true`;
- `remote_permission_validated = true`, ou status equivalente que prove
  permissao suficiente sem mutacao;
- `target_branch_validated_remotely = true`;
- source branch remota nao existe, salvo politica futura explicita que permita
  atualizacao controlada;
- provider e remote URL sanitizada continuam iguais ao snapshot validado;
- remote name, source branch, target branch, commit SHA e remote URL continuam
  iguais ao snapshot de readiness usado na validacao remota;
- remote name, source branch, target branch e commit SHA passam no guard local.

### Confirmacao operacional

- existe confirmacao explicita de mutacao remota;
- a confirmacao referencia o delivery, commit, branch origem, branch destino e
  remote name especificos;
- a confirmacao nao e reaproveitavel para outro delivery, commit ou branch;
- o payload da confirmacao bate exatamente com o estado persistido.

## 4. Confirmacao Explicita

O endpoint futuro deve exigir confirmacao especifica e nao generica. Um formato
minimo de payload:

```json
{
  "confirm_remote_mutation": true,
  "confirmation_phrase": "push forgedesk delivery",
  "expected_delivery_id": 123,
  "expected_remote_pr_id": 456,
  "expected_commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "expected_source_branch": "forgedesk/task-123-change",
  "expected_target_branch": "main",
  "expected_remote_name": "origin"
}
```

Regras:

- `confirm_remote_mutation` deve ser `true`;
- `confirmation_phrase` deve ser definida por contrato futuro e nao pode ser
  vazia;
- `expected_delivery_id` deve bater com o `GitDelivery`;
- `expected_remote_pr_id` deve bater com o `RemotePullRequest`;
- `expected_commit_sha` deve bater com o commit registrado;
- `expected_source_branch` deve bater com a branch local/source registrada;
- `expected_target_branch` deve bater com a target branch validada;
- `expected_remote_name` deve bater com o remote validado;
- divergencia em qualquer campo bloqueia antes do push.

A confirmacao deve expirar ou ser avaliada contra snapshot recente. Ela nao
deve funcionar como autorizacao permanente.

## 5. Modelo de Estados

Estados futuros permitidos para `RemotePullRequest` ou entidade auxiliar de
attempt de push:

- `prepared`: intencao preparada sem validacao remota suficiente;
- `remote_validated`: validacao remota read-only recente e suficiente;
- `push_ready`: todas as pre-condicoes e confirmacao foram aceitas antes da
  mutacao;
- `push_blocked`: bloqueio antes de qualquer mutacao remota;
- `push_in_progress`: operacao sincrona iniciada e ainda sem resultado final;
- `pushed`: push concluido e branch remota registrada;
- `push_failed`: falha confirmada sem evidencia de branch remota residual;
- `push_uncertain`: resultado remoto nao pode ser provado apos tentativa;
- `manual_cleanup_required`: existe estado residual ou incerto que exige acao
  humana;
- `remote_branch_residual`: branch remota existe e precisa ser tratada por
  politica futura.

Nao criar estado de PR aberto/criado nesta etapa se nenhum PR remoto for
criado. Estados como `opened`, `created` ou `merged` pertencem a contrato futuro
de PR remoto, nao ao push controlado.

## 6. Failure Handling

Falhas devem ser auditaveis, sanitizadas e classificadas pela etapa em que
ocorreram.

| Cenario | Status esperado | Audit trail esperado | Cleanup manual | Retry |
| --- | --- | --- | --- | --- |
| Falha antes do push | `push_blocked` | blockers, snapshot local/remoto, confirmacao rejeitada quando aplicavel | `false` | permitido apos corrigir blocker |
| Confirmacao ausente ou divergente | `push_blocked` | payload sanitizado, campos divergentes, sem segredo | `false` | permitido com nova confirmacao |
| Credencial ausente/expirada | `push_blocked` ou `push_failed` se detectado durante Git | etapa `credential`, provider, erro sanitizado | `false` | exige revalidacao remota |
| Permissao negada | `push_failed` | etapa `push_permission`, remote, branch, erro sanitizado | `false` salvo evidencia contraria | exige revalidacao remota |
| Remote rejected | `push_failed` | etapa `push_rejected`, stderr sanitizado e limitado | `false` salvo branch residual detectada | exige revalidacao remota |
| Non-fast-forward | `push_blocked` se detectado antes, senao `push_failed` | conflito de ref, source branch, remote ref | `false` | bloqueado ate politica de atualizacao |
| Source branch ja existe | `push_blocked` | snapshot read-only mostrando conflito | `false` | bloqueado salvo politica futura |
| Timeout durante push | `push_uncertain` | comando seguro, timeout, remote/branch/commit esperados | `true` ate verificacao read-only | bloqueado ate reconciliar remoto |
| Rede indisponivel | `push_failed` ou `push_uncertain` conforme momento | etapa `network`, erro sanitizado | `false` se nenhuma mutacao iniciou; caso contrario `true` | exige revalidacao remota |
| Branch remota criada, mas estado local nao registrado | `push_uncertain` e `remote_branch_residual` | branch, commit esperado, evidencia read-only posterior | `true` | bloqueado ate resolucao |
| Falha apos push confirmado | `pushed` com etapa posterior falha, ou attempt separado `push_succeeded` | remote branch e commit remoto | depende da proxima etapa | nao repetir push sem reconciliar |

Regras gerais:

- falha antes de executar Git nunca deve marcar `push_performed = true`;
- falha durante Git so pode marcar `push_performed = true` quando o resultado
  remoto for confirmado;
- resultado incerto deve usar `push_uncertain` e bloquear nova tentativa;
- branch remota residual deve marcar `manual_cleanup_required = true`;
- retry apos falha remota deve exigir nova validacao read-only recente;
- mensagens de erro devem ser sanitizadas para remover token, URL autenticada,
  headers e qualquer segredo.

## 7. Seguranca

Proibido na etapa de push controlado:

- `git push --force`;
- `git push --force-with-lease`;
- push de tags;
- push de multiplas refs;
- push para branch diferente da `source_branch` registrada;
- push para remote diferente do `remote_name` validado;
- push se a branch local divergir do commit registrado;
- push se source branch remota conflitar e a politica nao permitir;
- push se a working tree estiver inconsistente;
- push se houver `manual_cleanup_required`;
- push se o commit tiver arquivos fora do escopo governado;
- push com URL contendo token;
- token em response, log, artifact, exception ou stderr persistido;
- shell livre;
- `shell=True`;
- comandos arbitrarios;
- hooks ou filtros nao controlados;
- PR automatico acoplado ao push nesta etapa;
- merge;
- deploy.

O comando futuro deve ser construido com argumentos fixos, `cwd` controlado,
timeout, output limitado e sanitizacao. A referencia deve ser especifica, por
exemplo branch local registrada para branch remota de mesmo nome ou refspec
unico validado por guard. Nenhum payload do usuario pode virar comando livre.

## 8. Endpoint Futuro

Endpoint implementado:

```http
POST /remote-prs/{remote_pr_id}/push
```

Payload minimo:

```json
{
  "confirm_remote_mutation": true,
  "confirmation_phrase": "push forgedesk delivery",
  "expected_delivery_id": 123,
  "expected_commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "expected_source_branch": "forgedesk/task-123-change",
  "expected_target_branch": "main",
  "expected_remote_name": "origin"
}
```

Response minimo:

```json
{
  "remote_pr_id": 456,
  "git_delivery_id": 123,
  "status": "pushed",
  "push_performed": true,
  "pr_created": false,
  "remote_branch": "forgedesk/task-123-change",
  "remote_commit_sha": "0123456789abcdef0123456789abcdef01234567",
  "failure_stage": null,
  "failure_reason": null,
  "manual_cleanup_required": false,
  "mutates_remote": true
}
```

Em respostas bloqueadas ou falhas:

- `push_performed` deve ser `false` quando nenhuma mutacao ocorreu;
- `pr_created` deve continuar `false`;
- `mutates_remote` deve indicar que o endpoint e mutavel, mesmo quando uma
  chamada especifica for bloqueada antes do push;
- `failure_stage` deve indicar a etapa;
- `failure_reason` deve ser sanitizado;
- `manual_cleanup_required` deve ser `true` quando houver branch residual ou
  resultado incerto.

## 9. Testes Esperados

Uma implementacao futura de push controlado deve incluir testes para:

- bloqueia sem confirmacao;
- bloqueia confirmacao generica;
- bloqueia commit divergente;
- bloqueia branch divergente;
- bloqueia remote divergente;
- bloqueia target branch divergente;
- bloqueia `manual_cleanup_required = true`;
- bloqueia contexto stale;
- bloqueia review invalido, ausente ou stale;
- bloqueia local checks invalidos, ausentes ou stale;
- bloqueia lineage incompleto;
- bloqueia source branch remota ja existente;
- bloqueia token ausente;
- bloqueia permissao insuficiente;
- bloqueia snapshot de validacao remota ausente ou stale;
- bloqueia commit com arquivos fora do escopo;
- bloqueia divergencia entre `GitDelivery.changed_paths` e
  `PatchApplication.changed_paths`;
- bloqueia divergencia entre remote/branch/commit/URL e snapshot validado;
- executa push controlado com fake ou mocked subprocess;
- usa argumentos fixos e nao usa shell;
- nao usa force push;
- nao faz push de tags;
- nao faz push de multiplas refs;
- nao vaza token em response, log ou artifact;
- registra branch remota residual em falha incerta;
- marca `manual_cleanup_required` em timeout incerto;
- exige revalidacao remota apos falha de credencial/permissao;
- nao cria PR;
- nao faz merge;
- nao faz deploy.

Os testes nao devem depender de internet real. Provider e Git devem ser
mockados/fakeados para provar contrato, argumentos e auditoria. A implementacao
atual segue essa regra nos testes automatizados.

## 10. Stop Conditions

Nao iniciar ou repetir push quando:

- `GitDelivery` nao estiver committed;
- commit local estiver ausente ou divergente;
- branch local estiver ausente ou divergente;
- working tree estiver inconsistente;
- houver `manual_cleanup_required`;
- rollback local estiver inconsistente;
- lineage estiver incompleto;
- review/checks/staleness falharem;
- `RemotePullRequest` estiver ausente ou divergente;
- snapshot read-only remoto estiver ausente, stale, parcial ou insuficiente;
- credencial nao estiver validada remotamente;
- permissao remota estiver `unknown_without_mutation` ou invalida;
- target branch remota nao estiver validada;
- source branch remota existir sem politica explicita de atualizacao;
- confirmacao explicita estiver ausente, expirada ou divergente;
- comando exigiria shell livre, force push, tags ou multiplas refs;
- qualquer segredo apareceria em URL, log, artifact ou exception;
- a operacao tentaria criar PR, merge ou deploy junto com o push.

## 11. Criterio de Saida do Contrato

Este contrato esta pronto quando a implementacao de push controlado continuar
provando, por testes e auditoria, que consegue fazer push sem abrir PR remoto
na mesma etapa, sem merge, sem deploy, sem shell livre e sem vazamento de
token.

A implementacao futura deve conseguir responder de forma auditavel:

- qual `GitDelivery` autorizou o push;
- qual `RemotePullRequest` foi usado;
- qual snapshot remoto read-only foi considerado;
- quem/qual chamada confirmou a mutacao;
- qual remote, branch e commit foram enviados;
- se o push ocorreu ou nao;
- se existe branch remota residual;
- se cleanup manual e necessario;
- por que a operacao foi bloqueada ou falhou.

Enquanto esses pontos nao permanecerem verificaveis por testes e artifacts
sanitizados, o ForgeDesk nao deve tratar push como equivalente a PR criado.
