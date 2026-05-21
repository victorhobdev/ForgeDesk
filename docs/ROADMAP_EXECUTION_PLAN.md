# ForgeDesk - Plano de Execucao Macro Executavel

Status: plano macro operacional para execucao autonoma por Codex
Data de referencia: 2026-05-20
Fonte operacional: codigo, migrations, rotas, schemas, services, testes e docs atuais

Este documento substitui o plano macro anterior como fonte de direcao de
execucao. Ele nao e backlog granular, mas tambem nao e apenas estrategia: ele
define a ordem operacional para um agente/Codex continuar implementando o
roadmap com autonomia, avancando enquanto nao houver blocker real.

Regra central:

```text
Executar continuamente o proximo passo seguro do roadmap.
Nao parar apos contrato, auditoria ou milestone se o proximo passo implementavel
estiver claro e nao houver blocker real.
```

O estado real atual passou do Control Plane puro para:

```text
Control Plane / Task Core
  -> Runtime Alpha read-only
  -> Governed Local Delivery Alpha
  -> Remote PR Delivery Beta
     -> prepare remoto
     -> validacao remota read-only
     -> push remoto controlado
     -> criacao real de PR remoto
     -> status/review sync read-only
     -> guided delivery flow alpha usavel na UI
```

## 1. Contrato de Execucao Autonoma para Codex

Este plano deve ser usado como contrato de execucao continua.

### 1.1 Missao do executor

Ao receber este documento, o executor deve:

1. inspecionar o repositorio;
2. confirmar o estado atual contra codigo, migrations, rotas, schemas, services,
   testes e docs;
3. identificar o primeiro milestone pendente na fila de execucao;
4. implementar a menor fatia vertical segura desse milestone;
5. adicionar ou atualizar testes;
6. atualizar docs canonicos;
7. rodar validacoes adequadas;
8. se tudo passar e nao houver blocker, continuar para o proximo passo do mesmo
   milestone ou para o proximo milestone;
9. parar somente se encontrar blocker real.

O executor nao deve parar apenas porque concluiu uma etapa documental,
contratual ou uma subfase. Se o contrato criado deixa a implementacao segura e
as dependencias estao disponiveis, ele deve seguir implementando.

### 1.2 O que e blocker real

Parar somente se ocorrer pelo menos uma das condicoes abaixo:

- a proxima acao exige segredo/credencial real indisponivel para ser executada
  fora de testes/mocks;
- a proxima acao exige decisao arquitetural irreversivel sem opcao conservadora;
- a implementacao segura exige shell livre, comando arbitrario, merge, deploy,
  worker/scheduler/queue ou permissao ampla fora do escopo atual;
- ha risco concreto de alterar arquivos fora do escopo governado;
- ha risco concreto de vazar token/secret em response, logs, stderr ou artifact;
- ha risco concreto de corromper audit trail, migrations ou historico;
- testes revelam regressao grave que nao pode ser corrigida de forma segura no
  escopo atual;
- a proxima mutacao remota nao consegue ser simulada/testada com fake/mocks e
  exigiria remoto real para validar o comportamento essencial;
- o codigo real contradiz o plano de tal forma que avancar quebraria contrato
  implementado.

### 1.3 O que nao e blocker

Nao parar por estes motivos:

- falta de UI para backend ja implementavel;
- ausencia de credencial real quando a implementacao pode ser feita com contrato,
  mocks/fakes e bloqueio em runtime sem credencial;
- necessidade de criar migration;
- necessidade de criar docs ou contrato antes da implementacao;
- necessidade de escolher nome de classe/servico seguindo padrao existente;
- teste quebrado por mudanca propria, se corrigivel;
- falta de provider alem de GitHub quando o milestone permite GitHub-first;
- falta de internet nos testes, se provider puder ser mockado;
- fim de uma subetapa se o proximo passo esta claro;
- desejo de pedir confirmacao para detalhe conservador.

### 1.4 Regra de contrato -> implementacao

Quando o proximo milestone exigir contrato e o contrato ainda nao existir:

1. criar ou atualizar o contrato;
2. validar consistencia com docs existentes;
3. se o contrato nao revelar blocker real, implementar a primeira fatia segura
   no mesmo ciclo;
4. testar;
5. documentar;
6. continuar.

Nao parar apos criar apenas o contrato, exceto se o contrato revelar blocker
real.

### 1.5 Regra de auditoria -> continuidade

Auditorias sao checkpoints, nao destino final.

Depois de uma auditoria:

- corrigir blockers/highs;
- corrigir mediums que bloqueiem o proximo milestone;
- documentar lows e riscos residuais;
- se nao houver blocker, continuar executando o roadmap.

Nao entrar em hardening lateral indefinido. Hardening deve existir para remover
risco que bloqueia o proximo passo, nao para substituir progresso de roadmap.

### 1.6 Ordem de validacao minima

Apos mudancas backend:

- rodar testes focados da area alterada;
- rodar contratos/migrations relevantes;
- rodar `python -m pytest` no backend antes de concluir milestone ou antes de
  cruzar nova fronteira de risco.

Apos mudancas frontend:

- rodar testes frontend;
- rodar build frontend.

Apos qualquer mudanca envolvendo runtime, Git, remoto, token, shell ou deploy,
rodar buscas estaticas e interpretar resultados:

```text
git push
push
pull request
subprocess
shell=True
os.system
git merge
git reset
git checkout
git clean
httpx
requests
token
secret
/execute
/run
/dispatch
deploy
worker
scheduler
queue
```

Cada ocorrencia relevante deve ser classificada como codigo ativo, teste, doc,
falso positivo ou risco.

### 1.7 Entrega obrigatoria de cada ciclo

Ao final de cada ciclo, responder com:

1. milestone/subetapa executado;
2. o que foi implementado;
3. o que ficou propositalmente fora;
4. arquivos alterados;
5. migrations criadas/alteradas;
6. endpoints/schemas criados/alterados;
7. services/models criados/alterados;
8. testes adicionados/alterados;
9. comandos executados;
10. resultado final backend;
11. resultado final frontend, se aplicavel;
12. buscas estaticas e interpretacao;
13. riscos restantes;
14. se houve blocker real;
15. proximo passo que foi iniciado ou que deve continuar.

Se nao houver blocker, a resposta deve deixar claro por que parou. Parar apenas
por ter concluido uma subetapa nao e suficiente.

## 2. Estado Atual em Uma Linha

ForgeDesk possui Control Plane, Runtime Alpha read-only, patch/review/apply
local governado, GitDelivery local, local checks, rollback local, readiness,
validacao remota read-only, push remoto controlado, criacao real de PR remoto
via API GitHub-first, refresh read-only de status/reviews/checks remotos e
guided delivery flow alpha usavel na UI. Ainda nao possui merge, deploy, shell
livre, worker/scheduler/queue ou provider runtime agent amplo.

## 3. Linha de Evolucao Ja Implementada

### 3.1 Blocos 0-5 - Runtime Alpha

Status: concluidos no escopo Runtime Alpha.

Entregue:

- baseline do Control Plane / Task Core;
- contrato Runtime Alpha;
- sandbox workspace temporario;
- ExecutionAttempt, ExecutionResult, ExecutionLog e ExecutionArtifact;
- tool runner interno restrito;
- `diagnostic_agent` read-only;
- policy de runtime restrita;
- bloqueio de shell livre, Git no runtime, rede, secrets e queue.

Resultado estrategico:

```text
TaskContext -> Runtime Alpha read-only -> attempt/result/log/artifact
```

### 3.2 Blocos 6-10 - Governed Local Delivery Alpha

Status: concluidos no escopo local/alpha.

Entregue:

- PatchProposal como diff artifact;
- PatchReview com `reviewer_agent` local/deterministico;
- PatchApplication com aprovacao explicita, backup e rollback por arquivo;
- AgentAssignment e AgentConflict para coordenacao sequencial minima;
- GitDelivery local com branch/commit controlados;
- LocalCheckRun allowlisted;
- GitDeliveryRollback local via `git revert` controlado;
- Governed Delivery Lineage read-only;
- UI read-only de lineage governado.

Resultado estrategico:

```text
attempt/result
  -> PatchProposal
  -> PatchReview
  -> PatchApplication
  -> LocalCheckRun
  -> GitDelivery local
```

### 3.3 Remote PR Delivery Beta

Status: em andamento.

Implementado:

- `RemotePullRequest`;
- migration `0023_remote_pull_requests.py`;
- `POST /git-deliveries/{delivery_id}/remote-prs/prepare`;
- migration `0024_remote_pr_read_only_validation.py`;
- `POST /git-deliveries/{delivery_id}/remote-prs/validate-remote`;
- readiness remoto com reflexo de snapshot read-only;
- provider GitHub-first read-only;
- migration `0025_remote_pr_controlled_push.py`;
- `POST /remote-prs/{remote_pr_id}/push`;
- audit artifact `remote_pr_push_report`;
- campos de push: `push_performed`, `pushed_at`, `remote_branch`,
  `remote_commit_sha`, `push_status`, `remote_branch_residual`;
- contrato `docs/REMOTE_PR_CREATION_CONTRACT.md`;
- migration `0026_remote_pr_creation.py`;
- `POST /remote-prs/{remote_pr_id}/create-pr`;
- provider GitHub-first via API para criacao de PR;
- audit artifact `remote_pr_creation_report`;
- campos de PR creation: `provider`, `pr_created_at`, `pr_title`,
  `pr_body_artifact_id`, `pr_creation_status`, URL, numero e ID remoto.

Garantias do push controlado:

- exige confirmacao explicita;
- exige GitDelivery committed;
- exige readiness e validacao remota read-only recente;
- exige credencial, permissao, target branch e source branch sem conflito;
- exige review/check/staleness/lineage validos;
- usa refspec unica e explicita;
- usa `shell=False`, timeout e output limitado;
- nao faz force push;
- nao envia tags;
- nao envia multiplas refs;
- nao cria PR;
- nao faz merge;
- nao faz deploy;
- marca `manual_cleanup_required` quando ha estado incerto ou branch residual.

Garantias da criacao de PR:

- exige push controlado confirmado;
- exige branch/commit remoto coerentes;
- exige validacao remota read-only recente e permissao comprovada;
- exige confirmacao explicita;
- usa API GitHub-first, sem shell/CLI;
- nao faz merge;
- nao faz deploy;
- sanitiza falhas e artifacts para nao vazar token.

## 4. Mapa Macro Atualizado

```text
A. Control Plane confiavel
   Status: implementado como Task Core.

B. Runtime Alpha read-only
   Status: implementado para diagnostico em sandbox.

C. Governed Local Delivery Alpha
   Status: consolidado com patch/review/apply/local checks/GitDelivery local.

D. Remote PR Delivery Beta
   Status: em andamento.
   Implementado: prepare, validate-remote read-only, controlled push,
   Remote PR Creation Beta.
   Proximo: Remote PR Status / Review Sync Beta.

E. Remote PR Creation Beta
   Status: implementado como M1.

F. Remote PR Status / Review Sync Beta
   Status: implementado como M2.

G. Guided Delivery Flow Alpha
   Status: concluido em fatia alpha usavel com read model ampliado e UI
   segura, sem merge/deploy/shell.

H. Provider Runtime Agent Alpha
   Status: futuro, depois de delivery governado estar navegavel.

I. Merge Governance
   Status: futuro, sem deploy.

J. Deploy Governance
   Status: futuro e fora do escopo atual.
```

## 5. Fila de Execucao Continua

O executor deve seguir esta fila. Se concluir um item e nao houver blocker,
deve avancar para o proximo.

### M0 - Confirmar Estado Operacional Antes de Avancar

Objetivo: impedir trabalhar sobre premissa desatualizada.

Passos:

1. ler `docs/CURRENT_STATE.md`, este documento, o handoff atual e contratos de
   Remote PR;
2. verificar migrations ate `0026`;
3. verificar rotas de Remote PR prepare/validate/push/create-pr;
4. confirmar que PR creation existe e que status/review sync ainda nao existe;
5. confirmar que merge/deploy/shell livre continuam ausentes;
6. rodar teste leve ou suite completa se houver suspeita de divergencia.

Criterio de saida:

- estado confirmado;
- primeira pendencia real identificada como `Remote PR Status / Review Sync Beta`.

Nao parar aqui se o estado estiver confirmado.

### M1 - Remote PR Creation Beta

Objetivo: criar PR remoto real apos push controlado bem-sucedido, sem merge e
sem deploy.

Status: implementado no M1. A proxima fronteira executavel e M2.

#### M1.1 Contrato, se ausente ou desatualizado

Criar/atualizar `docs/REMOTE_PR_CREATION_CONTRACT.md`.

O contrato deve definir:

- PR creation e etapa separada de push;
- PR creation depende de `push_status = pushed` e `push_performed = true`;
- exige branch remota e commit remoto consistentes;
- exige revalidacao remota read-only recente;
- exige confirmacao explicita especifica;
- nao faz merge;
- nao faz deploy;
- token so em memoria;
- provider inicial GitHub-first;
- API do provider, sem CLI/shell.

Nao parar depois de criar o contrato se ele nao revelar blocker.

#### M1.2 Modelo e migration

Evoluir `RemotePullRequest` ou criar entidade auxiliar somente se necessario.

Campos esperados:

- `pr_created`;
- `pr_created_at`;
- `pr_url`;
- `pr_number`;
- `remote_pr_id`;
- `pr_title`;
- `pr_body_artifact_id` ou referencia equivalente;
- `pr_status` ou `pr_creation_status`;
- `pr_failure_stage`;
- `pr_failure_reason`;
- `manual_cleanup_required`;
- `provider`.

Nao adicionar campos de merge/deploy como se fizessem parte deste marco.

#### M1.3 Provider GitHub de criacao de PR

Implementar GitHub-first para criar PR via API.

Regras:

- usar token apenas em memoria;
- nao logar token;
- nao persistir token;
- nao retornar token;
- nao usar shell;
- nao usar CLI;
- sanitizar erros do provider;
- usar mocks/fakes nos testes;
- nao depender de internet real na suite.

#### M1.4 Endpoint de criacao de PR

Criar endpoint, por exemplo:

```text
POST /remote-prs/{remote_pr_id}/create-pr
```

Payload deve exigir:

- `confirm_remote_pr_creation = true`;
- `expected_remote_branch`;
- `expected_remote_commit_sha`;
- `expected_target_branch`;
- `expected_provider`;
- `title`;
- `body` ou artifact/body template;
- confirmacao textual se o padrao do projeto exigir.

Confirmacao generica deve ser rejeitada.

Response deve incluir:

- `pr_created`;
- `pr_url`;
- `pr_number`;
- `remote_pr_id`;
- `provider`;
- `failure_stage`;
- `failure_reason`;
- `manual_cleanup_required`;
- `mutates_remote = true`.

#### M1.5 Preconditions obrigatorias

Bloquear se:

- RemotePullRequest inexistente;
- RemotePullRequest nao preparado;
- `push_performed != true`;
- `push_status != pushed`;
- `remote_branch` ausente;
- `remote_commit_sha` ausente;
- branch remota nao aponta para commit esperado;
- `manual_cleanup_required = true`;
- branch residual/incerta bloqueante;
- validacao remota read-only ausente ou stale;
- credencial ausente;
- permissao remota insuficiente;
- target branch remota ausente;
- source branch remota ausente;
- source branch associada a PR conflitante, se validavel;
- staleness true;
- review/local checks invalidos;
- lineage incompleto;
- confirmacao divergente.

#### M1.6 Failure handling

Tratar e testar:

- credencial ausente;
- credencial expirada;
- permissao insuficiente;
- branch remota ausente;
- branch remota divergente;
- target branch ausente;
- source branch nao publicada;
- PR ja existente;
- API timeout;
- API erro;
- resposta ambigua;
- PR possivelmente criado mas persistencia local falhou;
- token em erro remoto;
- rate limit.

Para estado incerto:

- registrar falha sanitizada;
- marcar `manual_cleanup_required` se necessario;
- bloquear nova tentativa ate reconciliacao ou revalidacao conforme contrato.

#### M1.7 Testes obrigatorios

Adicionar testes para:

- bloqueia sem push;
- bloqueia `push_status` diferente de `pushed`;
- bloqueia branch remota ausente;
- bloqueia commit remoto divergente;
- bloqueia target branch ausente;
- bloqueia sem confirmacao explicita;
- bloqueia confirmacao divergente;
- bloqueia cleanup pending;
- bloqueia stale;
- bloqueia review/local checks invalidos;
- cria PR com provider fake;
- nao faz merge;
- nao faz deploy;
- nao usa shell;
- nao usa CLI arbitrario;
- nao vaza token;
- trata PR ja existente;
- trata resposta ambigua da API;
- registra falha auditavel.

#### M1.8 Criterio de saida

Remote PR Creation Beta esta concluido quando:

- uma entrega publicada por push controlado pode virar PR remoto real;
- PR URL/ID/numero/status sao persistidos;
- nao ha merge;
- nao ha deploy;
- nao ha shell livre;
- token nao vaza;
- tests backend completos passam;
- docs canonicos foram atualizados.

Se M1 concluir sem blocker, avancar para M2.

### M2 - Remote PR Status / Review Sync Beta

Objetivo: consultar e refletir status do PR remoto ja criado, de forma
read-only.

Status: implementado no M2 como refresh manual read-only.

Escopo:

- endpoint para refresh/read-only status do PR;
- provider GitHub-first;
- status de PR aberto/fechado/merged apenas como informacao;
- checks/statuses remotos read-only, se suportado;
- comentarios/reviews remotos read-only, se seguro e util;
- nao fazer merge;
- nao aprovar PR;
- nao criar deploy;
- atualizar lineage com snapshot remoto.

Passos:

1. criar/atualizar contrato se ausente;
2. adicionar campos/snapshot de status se necessario;
3. implementar provider read-only com mocks;
4. criar endpoint de refresh, por exemplo `POST /remote-prs/{id}/refresh-status`;
5. garantir `mutates_remote = false`;
6. atualizar docs/testes.

Criterio de saida:

- ForgeDesk consegue mostrar estado remoto do PR criado sem fazer merge/deploy.

Se M2 concluir sem blocker, avancar para M3.

### M3 - Guided Delivery Flow Alpha

Objetivo: tornar utilizavel o que ja existe, organizando UI/API em um fluxo
orientado por proximo passo permitido.

Status: concluido em fatia alpha usavel com
`GET /tasks/{task_id}/guided-delivery-flow` ampliado e secao UI Guided Delivery
Flow.

Este milestone existe para evitar que o projeto vire apenas backend com muitos
endpoints.

Escopo:

- read model de `next_action` por task;
- status consolidado da task no fluxo governado;
- blockers explicados;
- links para attempts, proposals, applications, checks, deliveries e remote PR;
- UI read-only melhorada ou UI operacional minima somente para acoes ja
  implementadas e seguras;
- nenhuma nova capacidade perigosa.

Resultado executado:

- read model retorna task, current stage, recommended step, available/blocked
  actions, blockers, warnings, lineage summary, artifact/log refs e status de
  PatchProposal, PatchReview, PatchApplication, LocalCheckRun, GitDelivery,
  RemotePullRequest, push, PR creation e snapshot remoto;
- flags de seguranca permanecem falsas para merge, deploy, shell e
  worker/scheduler;
- frontend carrega e renderiza Guided Delivery Flow;
- frontend permite apenas refresh do guided flow e refresh read-only de status
  remoto quando o backend habilitar essa acao;
- frontend nao renderiza controles de merge, deploy, shell livre,
  worker/scheduler/queue.

Acoes que podem ser expostas na UI somente se ja forem seguras por backend:

- iniciar diagnostic attempt;
- criar/revisar patch proposal;
- aplicar patch aprovado;
- rodar local check allowlisted;
- criar GitDelivery local;
- preparar RemotePullRequest;
- validar remoto read-only;
- executar push controlado;
- criar PR remoto, se M1 ja estiver concluido.

Toda acao operacional na UI deve:

- mostrar confirmacao explicita quando houver mutacao;
- mostrar blockers;
- nunca esconder staleness;
- nunca permitir merge/deploy.

Criterio de saida:

- um usuario consegue seguir o caminho principal sem montar manualmente todos os
  endpoints.

Se M3 concluir sem blocker, avancar para M4.

### M4 - Remote Branch Cleanup / Manual Reconciliation Beta

Status: concluido em fatia conservadora.

Objetivo: tratar estados remotos residuais/incertos sem abrir comandos
perigosos.

Escopo:

- contrato de reconciliacao manual/remota criado em
  `docs/REMOTE_PR_RECONCILIATION_CONTRACT.md`;
- reconciliacao read-only via `POST /remote-prs/{remote_pr_id}/reconcile-remote`;
- resolucao manual auditavel via
  `POST /remote-prs/{remote_pr_id}/resolve-manual-cleanup`;
- cleanup remoto automatico ficou propositalmente fora desta fatia;
- nunca usar force push;
- nunca apagar branch sem confirmacao explicita e prova de escopo;
- nunca afetar target branch.

Criterio de saida:

- estados `manual_cleanup_required` possuem caminho operacional claro.
- `RemotePullRequest` persiste snapshot/status de reconciliacao e detalhes de
  resolucao manual.

Se M4 concluir sem blocker, avancar para M5.

### M5 - Audit Retention / Immutable Records Beta

Status: concluido em fatia conservadora.

Objetivo: reduzir risco de perda de audit trail por cascades ou delete
administrativo futuro.

Escopo:

- definir records auditaveis criticos;
- avaliar FKs/cascades;
- expor `GET /audit-retention/policy` como read model de politica;
- reforcar ausencia de DELETE operacional e cleanup automatico em testes;
- adiar RESTRICT/tombstone/snapshot materializado porque alterar cascades
  historicas exigiria politica administrativa mais ampla;
- manter migrations seguras: nenhuma migration criada nesta fatia;
- nao criar sistema pesado de storage se nao for necessario.

Criterio de saida:

- delete administrativo futuro nao apaga evidencias criticas sem politica
  explicita.
- risco de cascade fica visivel como `schema_change_deferred = true` e warning
  `critical_records_still_have_cascade_foreign_keys`.

Se M5 concluir sem blocker, avancar para M6.

### M6 - Provider Runtime Agent Alpha

Status: concluido em fatia segura com fake/mocks e bloqueio runtime real sem client.

Objetivo: introduzir agente com provider externo somente depois que delivery
local/remoto estiver governado e navegavel.

Escopo inicial:

- contrato de provider/model criado em
  `docs/PROVIDER_RUNTIME_AGENT_CONTRACT.md`;
- segredo apenas por env/config segura e sanitizado no output;
- runtime real bloqueia sem credencial e sem client provider injetado;
- prompt/output estruturado;
- payload bruto de input nao e retornado, apenas resumo sanitizado;
- agente nao aplica mudanca diretamente;
- output exige review antes de virar PatchProposal/Review/Application.

Nao implementar se:

- risco de vazar prompt/secret;
- custo/retry nao tiver limite;
- output puder bypassar patch/review/apply;
- nao houver forma de testar com fake provider.

Criterio de saida:

- um agent provider externo consegue produzir output estruturado sem aplicar
  diretamente e sem bypassar o fluxo governado.
- `POST /provider-runtime-agent/invocations` executa com fake provider em testes e
  fica bloqueado por padrao sem provider runtime client.

### M7 - Multiagente Coordenado Ampliado

Status: concluido em fatia sequencial sem distribuicao.

Objetivo: evoluir de coordenacao sequencial minima para papeis mais uteis sem
concorrencia perigosa.

Escopo:

- roles/capabilities adicionados para `coordinator_agent:coordinate` e
  `provider_runtime_agent:structured_review`;
- ownership por path/task block/capability;
- conflict detection ampliado para path, task block e capability;
- decision lineage persistido em metadata de assignment/conflito;
- execucao sequencial coordenada;
- sem scheduler distribuido inicialmente.

Criterio de saida:

- dois ou mais papeis conseguem participar do fluxo sem perder ownership,
  contexto ou audit trail.
- nao cria worker, scheduler, queue ou execucao distribuida.

### M8 - Merge Governance

Status: M8 read-only concluido; M8.1 Governed Mutable Merge Beta iniciado em
fatia controlada, sem deploy.

Objetivo: preparar merge governado depois de PR creation/status/review estarem
confiaveis.

Escopo implementado:

- contrato em `docs/MERGE_GOVERNANCE_CONTRACT.md`;
- `GET /remote-prs/{remote_pr_id}/merge-readiness`;
- readiness forte avalia PR criado, estado aberto, draft, reviews/checks,
  mergeability, snapshot recente, lineage, local checks, cleanup, branch/head SHA
  e permissao remota;
- `POST /remote-prs/{remote_pr_id}/merge`;
- metodo inicial permitido: `squash`;
- provider GitHub-first via API, sem shell/CLI;
- confirmacao explicita com PR, branch, target, head SHA e metodo;
- audit artifact `remote_pr_merge_report`;
- `deploy_enabled=false` e sem deploy.

Escopo:

- merge somente com PR existente;
- checks/reviews remotos validos;
- confirmacao explicita;
- sem deploy;
- sem auto-merge.

Nao implementar antes de M1 e M2 estarem concluidos.

### M10 - Default Autonomous Agent Runtime

Status: M10.1 implementado em fatia vertical; prioridade antes de deploy.

Contrato: `docs/DEFAULT_AUTONOMOUS_AGENT_RUNTIME.md`.

Objetivo: tornar o agente desenvolvedor autonomo o modo padrao do ForgeDesk para
localhost/projetos de teste, reduzindo aprovacoes manuais de microetapas e
mantendo governanca como audit trail, limites de escopo, logs, artifacts,
configuracao e controle de dano.

Escopo:

- provider runtime agent real configuravel;
- agente implementador padrao;
- leitura de arquivos do projeto;
- edicao direta controlada dentro do projeto;
- command runner de projeto, sem shell livre;
- execucao de testes/build reais allowlisted;
- loop limitado de tentativa/correcao;
- integracao com Guided Delivery Flow;
- logs/artifacts/diff automaticos;
- commit/PR/merge conforme configuracao;
- menos aprovacao manual por microetapa.

Primeira fatia implementada:

- `POST /tasks/{task_id}/autonomous-agent/invocations`;
- modelo `DefaultAutonomousAgentInvocation`;
- migration `0031_autonomous_agent_coder_loop`;
- settings `AUTONOMOUS_AGENT_*`;
- leitura de arquivos relativos ao projeto;
- escrita direta controlada quando `allow_file_write=true`;
- command runner allowlisted com `cwd` no projeto, `shell=False`, timeout,
  output limitado e sanitizacao;
- planner rapido nativo;
- file discovery limitado por termos/extensoes, ignorando diretorios grandes;
- loop coder/test/retry com limite de iteracoes;
- retry advisor deterministico com deteccao de falha repetida;
- review leve final;
- resultado final estruturado;
- fallback por `fallback_file_edits`;
- Guided Delivery Flow mostra ultima execucao autonoma, plano, arquivos lidos,
  candidatos, arquivos alterados, comandos, iteracoes, retry decisions, review,
  resultado final e diff.
- UI minima do Guided Delivery Flow renderiza plano/resultado/comandos/retry do
  agente.

SWE-AF adaptado:

- aproveitado como blueprint de schemas, coder loop, retry/review e sintese;
- nao copiado como codigo cru;
- nao criou runtime paralelo, DAG completo, worker, scheduler ou shell livre.

Fora:

- deploy real;
- worker/scheduler distribuido, se nao for necessario;
- atuacao fora do projeto selecionado;
- vazamento de secrets;
- push/merge em repo errado;
- comando sem `cwd` controlado;
- loops sem limite.

Criterio de saida:

- o usuario cria uma task e consegue acionar o agente padrao para ler, editar,
  testar e registrar evidencia no projeto local/teste, acompanhando tudo pelo
  Guided Delivery Flow.

### M9 - Deploy Governance

Status: contrato inicial criado; implementacao bloqueada e rebaixada para depois
de M10.

Contrato: `docs/DEPLOY_GOVERNANCE_CONTRACT.md`.

Objetivo: futuro. Fora do escopo atual.

Nao implementar deploy enquanto o Default Autonomous Agent Runtime, merge,
review/checks, rollback, ambientes e politica de secrets nao estiverem maduros.

Resultado:

- deploy permanece indisponivel;
- nao ha endpoint de deploy;
- nao ha provider de deploy;
- proxima etapa exige merge mutavel governado, ambientes, rollback remoto e
  politica de secrets antes de qualquer implementacao.

Blocker real para continuar alem do contrato:

- implementar deploy agora exigiria abrir capacidade explicitamente fora do
  escopo seguro atual.

## 6. Fronteiras Permanentes de Seguranca

Estas fronteiras continuam valendo para todos os milestones:

- shell livre continua proibido;
- command runner de projeto e permitido apenas com allowlist, `cwd` controlado,
  timeout, output limitado e audit trail;
- comandos arbitrarios continuam proibidos;
- deploy continua fora ate milestone proprio;
- merge nao pode ser implicito em PR;
- PR nao pode ser implicito em push;
- push nao pode ser implicito em readiness;
- provider runtime agent pode aplicar mudanca somente via Default Autonomous
  Agent Runtime e dentro do projeto selecionado;
- worker/scheduler/queue nao entram sem contrato proprio;
- token/secret nunca pode aparecer em response, log, stderr ou artifact;
- staleness bloqueia acoes operacionais;
- manual cleanup pending bloqueia novas mutacoes relacionadas;
- audit trail deve existir para toda mutacao local ou remota.

## 7. O Que Esta Fora Agora

Explicitamente fora do estado atual:

- refresh de status/reviews remotos do PR, ate M2 ser implementado;
- merge;
- deploy;
- shell livre;
- comandos arbitrarios;
- push force;
- push de tags;
- push de multiplas refs;
- provider runtime agent amplo;
- worker/scheduler/queue operacional;
- multiagente distribuido;
- PR UI operacional, ate M3 ou milestone especifico;
- RBAC multiusuario;
- retencao imutavel completa, ate M5;
- cleanup remoto automatizado, ate M4 ou contrato especifico.

Essas ausencias sao fronteiras de seguranca, nao esquecimento de
implementacao.

## 8. Leituras Canonicas

Estado atual:

- `docs/CURRENT_STATE.md`;
- `docs/HANDOFF_GOVERNED_LOCAL_AND_REMOTE_PR_BETA.md`;
- este documento.

Contratos de delivery:

- `docs/GIT_DELIVERY_CONTRACT.md`;
- `docs/REMOTE_PR_READINESS_CONTRACT.md`;
- `docs/REMOTE_PR_CONTROLLED_PUSH_CONTRACT.md`;
- `docs/PLAN_REMOTE_PR_DELIVERY_BETA.md`;
- futuro `docs/REMOTE_PR_CREATION_CONTRACT.md`.

Contratos de runtime e auditoria:

- `docs/EXECUTION_PLANE_CONTRACT.md`;
- `docs/RUNTIME_ALPHA_CONTRACT.md`;
- `docs/AUDIT_RETENTION_POLICY.md`;
- `docs/ARTIFACT_LIFECYCLE_CONTRACT.md`.

## 9. Stop Conditions Globais

Nao avancar para PR creation se:

- push nao estiver confirmado;
- `manual_cleanup_required = true`;
- validacao remota estiver stale;
- permissao remota nao estiver comprovada;
- branch remota estiver ausente, divergente ou residual/incerta;
- target/source divergirem do snapshot validado;
- contexto, review, local checks ou lineage estiverem invalidos;
- a implementacao exigir merge, deploy, shell livre ou comando arbitrario.

Nao avancar para merge se:

- PR creation nao estiver implementada e auditada;
- status/reviews/checks remotos nao estiverem claros;
- merge exigir bypass de confirmacao explicita;
- houver risco de deploy indireto.

Nao avancar para provider runtime agent se:

- segredo/model config nao estiver seguro;
- logs puderem vazar prompt/secret;
- output puder aplicar mudanca diretamente;
- custo/retry/timeout nao tiverem limite.

Nao avancar para deploy se:

- merge governance nao existir;
- rollback e seguranca operacional nao estiverem definidos;
- ambientes/secrets/politicas nao estiverem modelados.

## 10. Regra Final

```text
O ForgeDesk ja executa entrega local governada, push remoto controlado e
criacao real de PR remoto sem merge/deploy. O proximo salto executavel e
sincronizar status/reviews remotos de forma read-only, depois produto guiado,
depois cleanup/retention, depois provider agents.
```
