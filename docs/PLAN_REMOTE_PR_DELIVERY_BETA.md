# Remote PR Delivery Beta

Status: prepare + validacao remota read-only + push controlado + criacao de PR remoto + status sync read-only implementados como fatias separadas
Escopo: ForgeDesk / Governed Local Delivery Alpha / PR remoto controlado
Marco anterior: Governed Local Delivery Alpha consolidado
Regra central: transformar `remote-pr-readiness` em entrega remota por etapas explicitas, rastreaveis e seguras, sem merge, sem deploy e sem push implicito. A fatia atual ja permite criar PR remoto apos push controlado e sincronizar status/reviews/checks de forma read-only.

---

## 1. Estado Atual

### 1.0 Fatias seguras implementadas em 2026-05-19

O milestone avancou por quatro fatias seguras: preparacao local, validacao
remota read-only, push remoto controlado, criacao de PR remoto e status sync
read-only. Push e PR creation sao mutacoes remotas separadas e confirmadas;
status sync nao muta o remoto.

Incluido agora:

- modelo persistido `RemotePullRequest`;
- migration `0023_remote_pull_requests`;
- migration `0024_remote_pr_read_only_validation`;
- contrato de credencial sem segredo, baseado em deteccao de env var;
- guard local `GitRemoteGuard` para remote name, URL sanitizada, branches,
  commit, branch corrente, escopo de paths e cleanup pendente;
- provider GitHub-first read-only para validacao de repositorio, credencial,
  permissao inferida, target branch e conflito de source branch;
- `GET /git-deliveries/{delivery_id}/remote-pr-readiness` endurecido com
  `readiness_scope = local_preflight_only` e reflexo do ultimo snapshot remoto;
- `POST /git-deliveries/{delivery_id}/remote-prs/prepare` para registrar
  intencao auditavel sem remoto;
- `POST /git-deliveries/{delivery_id}/remote-prs/validate-remote` para
  consultas read-only explicitas;
- `POST /remote-prs/{remote_pr_id}/push` para executar `git push` governado,
  com confirmacao especifica, refspec unica e audit trail;
- `POST /remote-prs/{remote_pr_id}/create-pr` para criar PR remoto real via API
  GitHub-first depois de `push_status = pushed`;
- `POST /remote-prs/{remote_pr_id}/refresh-status` para status/reviews/checks
  read-only;
- artifact `remote_pr_creation_report` e campos de PR creation em
  `RemotePullRequest`;
- respostas explicitas com `mutates_remote = false`, `pushes = false`,
  `creates_remote_pr = false`, `push_performed = false` e `pr_created = false`.

Nas rotas prepare/readiness/validate-remote, continuam verdadeiras as flags
sem mutacao remota. No endpoint de push, `mutates_remote = true` e
`push_performed` so vira `true` quando o resultado do push e confirmado.

Continua propositalmente fora desta fatia:

- merge/review mutavel/deploy;
- validacao remota mutavel;
- merge;
- deploy;
- shell livre;
- comandos arbitrarios;
- worker, scheduler ou queue;
- provider runtime agent.

### 1.1 GitDelivery local existente

O ForgeDesk ja possui Git delivery local governado:

- depende de `PatchApplication` aplicada;
- depende de lineage governado entre task, proposal, application e delivery;
- cria branch local controlada;
- cria commit local controlado;
- registra branch, commit, arquivos afetados, logs, artifacts e status;
- bloqueia Git quando existem sinais de staleness ou estado inconsistente;
- nao usa Git para aplicar patch;
- nao faz push;
- nao abre PR remoto;
- nao faz merge;
- nao faz deploy.

O Git local tambem possui endurecimentos de seguranca ja consolidados:

- branch/ref guard;
- comandos Git fixos e controlados;
- `subprocess` sem `shell=True`;
- `cwd` controlado;
- timeout e limite de output;
- bloqueio de hooks e filtros aplicaveis;
- bloqueio de caminhos fora de escopo;
- registro de falhas parciais;
- sinalizacao de `manual_cleanup_required` quando a operacao pode deixar residuo local, como branch criada antes da falha.

### 1.2 Remote PR readiness existente

O ForgeDesk ja possui preview/readiness para PR remoto.

Esse readiness continua somente local/preflight no GET:

- nao faz push;
- nao abre PR;
- nao chama remoto automaticamente;
- nao executa merge;
- nao executa deploy;
- nao agenda trabalho em background.

O endpoint separado `validate-remote` pode chamar o provider em modo read-only.
Ele nao cria branch, nao faz push, nao abre PR e nao altera remoto.

O readiness atual valida ou expõe condicoes como:

- GitDelivery local existente;
- application aplicada;
- proposal/review/local checks coerentes;
- staleness/effective stale;
- branch local;
- commit local;
- status de checks locais;
- ausencia de cleanup manual pendente;
- rollback local inconsistente;
- remote name seguro;
- remote URL sanitizada;
- target branch seguro;
- presenca/configuracao basica de credencial, sem expor segredo;
- limite explicito de que `credential_configured` nao significa permissao remota validada.

### 1.3 Garantias ja existentes

As garantias herdadas do milestone anterior sao:

- lineage governado: task -> attempt/result -> artifact -> proposal -> review -> application -> local checks -> GitDelivery local -> readiness;
- staleness bloqueia operacoes relevantes;
- review e local checks sao pre-condicoes para delivery;
- artifacts/logs preservam evidencia auditavel;
- agentes deterministico-locais nao aplicam mudanca diretamente;
- multiagente atual e sequencial, local e com ownership basico;
- nao existe shell livre;
- nao existe execucao arbitraria de comandos;
- PR remoto real existe apenas via endpoint separado apos push confirmado;
- push controlado e PR creation sao confirmados e auditaveis;
- nao existe merge automatico;
- nao existe deploy.

### 1.4 Lacunas restantes apos PR remoto real

Ainda faltam capacidades antes de tratar PR remoto como fluxo completo:

- politica de credencial remota segura e explicita alem de env var detectada;
- validacao remota de permissao para providers alem de GitHub;
- escolha entre API remota e CLI para criacao de PR;
- validacao remota mutavel ou garantias que a API read-only nao consegue
  provar, como `unknown_without_mutation`;
- refresh read-only de status, checks e reviews do PR;
- tratamento de tentativas operacionais reais alem do prepare;
- politica para branch remota residual;
- garantia de que o push contem somente arquivos/commit do GitDelivery governado;
- garantia de que o `GitDelivery` continua dentro do escopo da
  `PatchApplication` validada;
- teste de que readiness local nao e confundido com autorizacao remota.

---

## 2. Objetivo do Milestone

O objetivo do `Remote PR Delivery Beta` e permitir que uma entrega local governada vire PR remoto real de forma explicita, rastreavel e segura.

O PR remoto deve depender de:

- GitDelivery local valido;
- lineage completo e consistente;
- review valido;
- local checks validos;
- staleness/effective stale nao ativo;
- credencial remota configurada de forma segura;
- remote repository validado;
- permissao remota validada antes de push/PR;
- confirmacao explicita para operacao remota.

O milestone nao deve transformar PR remoto em merge, deploy ou automacao irrestrita. O PR e apenas uma entrega revisavel em remoto.

---

## 3. Escopo Incluido

O milestone inclui:

- credencial explicita e referenciada sem exposicao de segredo;
- validacao de remote repository;
- validacao de branch local;
- validacao de commit local;
- validacao de branch base remota;
- validacao de permissao remota;
- push controlado somente com confirmacao explicita;
- criacao de PR remoto apos push controlado confirmado;
- campos de PR remoto real preenchidos somente pela etapa separada de criacao;
- logs e artifacts sanitizados;
- vinculo task -> proposal -> application -> git delivery -> remote PR;
- bloqueio quando `manual_cleanup_required = true`;
- bloqueio quando context/proposal/application/git delivery estiver stale;
- bloqueio quando review estiver ausente, invalido ou stale;
- bloqueio quando local checks estiverem ausentes, invalidos ou stale;
- bloqueio quando lineage estiver incompleto;
- bloqueio quando arquivos do commit excederem o escopo governado;
- registro de falha apos push e antes da criacao do PR;
- registro de branch remota residual quando cleanup remoto nao for seguro.

O push deve ser tratado como acao operacional separada, explicita e auditavel, nunca como efeito colateral escondido do readiness.

---

## 4. Escopo Fora

Fica fora deste milestone:

- merge automatico;
- deploy;
- CI/CD destrutivo;
- shell livre;
- comandos arbitrarios;
- secrets hardcoded;
- worker/scheduler/queue;
- provider runtime agent;
- multiagente distribuido;
- execucao concorrente irrestrita;
- force push;
- rebase remoto;
- delete automatico de branch remota sem contrato explicito;
- aprovacao operacional implicita a partir de review tecnico.

---

## 5. Decisoes Tecnicas Abertas

### 5.1 Como representar credencial sem expor segredo?

Opcao conservadora:

- persistir apenas `credential_ref`, provider, account/repo scope, status e timestamps;
- nunca persistir token bruto;
- nunca gravar token em logs/artifacts;
- ler segredo de mecanismo externo/configurado em runtime;
- expor apenas flags como `credential_configured` e `credential_validated_remotely`.

Decisao pendente:

- fonte de segredo suportada no Beta: variavel de ambiente, secret manager local, configuracao administrativa existente ou conector futuro.

### 5.2 Como validar permissao remota?

Opcao conservadora:

- fazer chamada de API read-only/autorizacao minima antes do push;
- validar acesso ao repositorio;
- validar permissao de criar branch/push e PR;
- registrar somente metadados sanitizados.

Decisao atual da fatia read-only:

- GitHub API e chamada somente com `GET`;
- permissao suficiente e inferida por `permissions.admin`, `permissions.maintain`
  ou `permissions.push`;
- ausencia desses campos retorna `remote_permission_status =
  unknown_without_mutation` e nao vira permissao total;
- target branch e source branch sao consultadas por endpoints read-only.

### 5.3 GitHub primeiro ou interface generica?

Opcao conservadora:

- definir uma interface `RemotePrProvider`;
- implementar primeiro `GitHubRemotePrProvider` se o produto priorizar GitHub;
- manter o contrato independente de provider no banco e nos schemas.

Decisao atual:

- GitHub-first, com provider pequeno e contrato independente o bastante para
  outro provider futuro;
- provider unsupported retorna blocker sem chamada mutavel.

### 5.4 PR via API ou CLI?

Opcao conservadora:

- usar API para criacao/consulta de PR;
- usar Git CLI somente para `push`, com argumentos fixos, branch guard, `cwd` controlado, timeout e output limitado;
- nao usar shell;
- nao usar comandos arbitrarios.

Decisao pendente:

- se existe biblioteca/provider oficial no stack atual que reduza superficie de CLI.

### 5.5 Como registrar status remoto?

Opcao conservadora:

- persistir snapshot do status retornado na criacao;
- permitir refresh read-only manual no futuro;
- nao criar polling, worker ou scheduler neste milestone.

Decisao pendente:

- quais status remotos entram no contrato Beta: `created`, `open`, `closed`, `merged_detected_read_only`, `unknown`.

### 5.6 Como lidar com falha apos push mas antes do PR?

Opcao conservadora:

- registrar `RemotePrAttempt` como `pushed_pr_failed`;
- registrar remote branch, remote commit SHA conhecido, etapa da falha, erro sanitizado e artifact de diagnostico;
- marcar `manual_cleanup_required = true`;
- bloquear nova tentativa ate resolucao explicita ou reutilizacao segura da branch remota.

Decisao pendente:

- se o Beta tera cleanup remoto explicito ou apenas registro de pendencia manual.

### 5.7 Como lidar com branch remota residual?

Opcao conservadora:

- nao apagar branch remota automaticamente no Beta;
- registrar branch residual e acao manual requerida;
- futuro endpoint de cleanup deve ser separado, confirmado e auditado.

Decisao pendente:

- politica de nomes de branch remota e expiracao operacional.

### 5.8 Como impedir push de arquivos fora do escopo?

Opcao conservadora:

- antes do push, comparar commit local com `GitDelivery.changed_paths`;
- validar que os arquivos do commit sao subconjunto do escopo da `PatchApplication`;
- bloquear dirty paths fora do escopo;
- bloquear se o commit local nao for o commit registrado no GitDelivery;
- bloquear se a branch atual/local nao bater com o registro;
- bloquear se houver `manual_cleanup_required`.

Decisao pendente:

- estrategia exata para diff de commit sem abrir comandos Git perigosos.

---

## 6. Stop Conditions

Nao avancar para PR remoto real se:

- nao houver credencial segura;
- nao houver confirmacao explicita;
- o remote repository nao for validado;
- a permissao remota nao for validada;
- GitDelivery local estiver inconsistente;
- houver `manual_cleanup_required`;
- local checks estiverem ausentes, falhos ou stale;
- review estiver ausente, rejeitado ou stale;
- lineage estiver incompleto;
- houver staleness em task, proposal, application ou git delivery;
- o commit local nao existir;
- a branch local nao bater com o registro;
- o commit incluir arquivos fora do escopo;
- houver dirty paths fora do escopo;
- houver risco de push indevido;
- a operacao depender de shell livre;
- a operacao depender de merge/deploy;
- o provider remoto exigir permissao que nao pode ser validada com seguranca.

---

## 7. Entidades e Servicos Provaveis

### 7.1 Entidades

- `RemotePullRequest`
  - registro principal do PR remoto;
  - implementado nesta fatia como registro preparatorio;
  - vincula task, git delivery, provider inferido, remote, branches, commit,
    readiness snapshot, snapshot de validacao remota read-only e flags de push/PR
    sempre falsas.

- `RemotePrAttempt`
  - registra cada tentativa operacional;
  - ainda nao implementado nesta fatia;
  - estados esperados: `blocked`, `validating`, `pushing`, `push_succeeded`, `creating_pr`, `created`, `failed`, `pushed_pr_failed`;
  - inclui etapa da falha, erro sanitizado e flags de cleanup.

- `RemotePrArtifact`
  - artifact sanitizado de readiness, push report, PR creation report e failure report.

- `RemoteCredentialStatus`
  - snapshot sem segredo;
  - implementado nesta fatia como contrato derivado de env var, sem persistir token;
  - campos esperados: provider, credential_ref, configured, validated_remotely, permission_summary, checked_at.

- `RemotePrReadiness`
  - response/contrato de readiness remoto;
  - substitui ou estende o readiness atual sem confundir preflight local com validacao remota.

### 7.2 Servicos

- `RemotePrDeliveryService`
  - orquestra readiness remoto, push controlado e criacao de PR.

- `GitRemoteGuard`
  - valida remote, branch, ref, commit, escopo de paths, dirty state e comandos Git permitidos.
  - implementado nesta fatia para validacoes locais antes de qualquer push futuro.

- `RemoteCredentialService`
  - resolve credencial por referencia;
  - nao retorna segredo para camadas de log/schema;
  - nesta fatia resolve token apenas em memoria para o provider read-only.

- `RemotePrProvider`
  - interface para provider remoto;
  - implementacao inicial: GitHub read-only.

---

## 8. Endpoints Provaveis

- `GET /git-deliveries/{delivery_id}/remote-pr-readiness`
  - preview/readiness;
  - pode evoluir para diferenciar `local_preflight` de `remote_permission_checked`;
  - nao faz push;
  - nao cria PR.

- `POST /git-deliveries/{delivery_id}/remote-pr`
  - acao operacional explicita;
  - exige confirmacao de push e PR;
  - exige expected branch/commit/context hash;
  - cria tentativa auditavel;
  - pode retornar bloqueio, falha auditavel ou PR criado.

- `POST /git-deliveries/{delivery_id}/remote-prs/prepare`
  - implementado nesta fatia;
  - valida readiness local forte;
  - cria `RemotePullRequest` com `ready_for_remote_creation` ou `blocked`;
  - retorna `calls_remote = false`;
  - nao executa push;
  - nao cria PR.

- `POST /git-deliveries/{delivery_id}/remote-prs/validate-remote`
  - implementado nesta fatia;
  - exige credencial configurada;
  - chama provider suportado somente com consultas read-only;
  - atualiza/cria `RemotePullRequest` com `remote_validation_snapshot`;
  - retorna `mutates_remote = false`;
  - nao executa push;
  - nao cria PR.

- `GET /remote-prs/{remote_pr_id}`
  - leitura do registro remoto;
  - inclui lineage, status, artifacts, attempts e riscos;
  - nao faz refresh remoto automatico se isso exigir polling/background.

Payloads operacionais devem evitar qualquer token bruto. Campos de confirmacao devem ser explicitos, por exemplo:

- `confirm_remote_push: true`;
- `confirm_remote_pr_creation: true`;
- `expected_git_delivery_id`;
- `expected_commit_sha`;
- `expected_branch_name`;
- `target_base_branch`;
- `approval_reason`;
- `approved_by` quando houver modelo de usuario/sistema.

---

## 9. Testes Esperados

Testes obrigatorios para o milestone:

- bloqueia sem credencial;
- bloqueia com credencial ausente/incompleta;
- bloqueia sem confirmacao explicita;
- bloqueia com `manual_cleanup_required`;
- bloqueia staleness;
- bloqueia review ausente;
- bloqueia review stale;
- bloqueia local checks ausentes;
- bloqueia local checks falhos;
- bloqueia local checks stale;
- bloqueia lineage incompleto;
- bloqueia permissao remota invalida;
- bloqueia remote repository divergente;
- bloqueia branch local divergente;
- bloqueia commit local divergente;
- bloqueia commit com arquivo fora do escopo;
- bloqueia dirty path fora do escopo;
- cria PR remoto somente apos push controlado;
- registra branch remota e commit remoto apos push;
- registra falha apos push e antes do PR;
- marca cleanup manual quando branch remota residual existir;
- nao faz merge;
- nao faz deploy;
- nao usa shell livre;
- nao usa `shell=True`;
- nao expõe token em response, log ou artifact;
- preserva audit trail completo;
- readiness sem credencial retorna bloqueado;
- readiness com credencial configurada nao afirma permissao remota sem validacao real;
- endpoint GET readiness nao executa push/PR;
- endpoint GET remote PR nao executa operacao remota destrutiva.

Buscas estaticas de seguranca devem continuar cobrindo:

- `/execute`;
- `/run`;
- `/dispatch`;
- `subprocess`;
- `os.system`;
- `shell=True`;
- `git push`;
- `git merge`;
- `git reset`;
- `git checkout`;
- `git clean`;
- `httpx`;
- `requests`;
- `secret`;
- `token`;
- `deploy`;
- `worker`;
- `scheduler`;
- `queue`.

Cada ocorrencia deve ser classificada como codigo ativo, teste, doc, falso positivo ou risco.

---

## 10. Criterio de Saida

O `Remote PR Delivery Beta` so estara concluido quando:

- uma GitDelivery local governada puder virar PR remoto rastreavel;
- a operacao exigir confirmacao explicita;
- a operacao exigir credencial segura;
- a permissao remota for validada antes de push/PR;
- o push for controlado, nao implicito e sem force push;
- o PR remoto registrar URL, ID, provider, repo, branches, commit e status;
- logs/artifacts forem sanitizados e suficientes para auditoria;
- falhas parciais forem registradas com etapa, comando seguro, erro sanitizado e cleanup requerido;
- branch remota residual for tratada como pendencia auditavel;
- staleness, review, local checks, lineage e escopo de paths bloquearem a operacao quando invalidos;
- nao houver merge automatico;
- nao houver deploy;
- nao houver shell livre;
- nao houver bypass de policy/staleness/review/audit trail.

---

## Ordem Recomendada de Implementacao

1. Consolidar contrato de credencial e provider sem segredo persistido.
2. Endurecer `remote-pr-readiness` para separar preflight local de validacao remota.
3. Criar modelos persistidos de `RemotePullRequest`, `RemotePrAttempt` e artifacts.
4. Implementar `GitRemoteGuard` com testes de remote, branch, commit e path scope.
5. Implementar validacao remota de permissao sem push.
6. Implementar push controlado com confirmacao explicita. Concluido como
   primeira mutacao remota governada.
7. Implementar criacao de PR via provider API.
8. Implementar tratamento de falhas apos push e antes do PR.
9. Atualizar lineage/read models/docs.
10. Rodar auditoria de seguranca antes de declarar o milestone fechado.

---

## Riscos Principais

- token ou permissao remota vazar em log/artifact;
- readiness ser interpretado como autorizacao operacional;
- push remoto acontecer com commit divergente do GitDelivery registrado;
- push incluir arquivo fora do escopo governado;
- falha apos push deixar branch remota residual sem trilha clara;
- provider API e Git local divergirem sobre branch/commit;
- permissao remota ser validada de forma fraca;
- PR remoto ser confundido com autorizacao de merge/deploy.

---

## Recomendacao

Nao iniciar merge/deploy ainda.

A proxima fatia segura deve sincronizar status/reviews/checks do PR de forma
read-only, mantendo credencial, permissao remota, branch/commit guard, lineage e
testes de bloqueio como pre-condicoes.
