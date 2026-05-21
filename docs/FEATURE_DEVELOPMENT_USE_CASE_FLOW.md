# Feature Development Use Case Flow

Status: mapa operacional do estado atual
Escopo: caso de uso padrao de desenvolvimento de feature no ForgeDesk
Data de referencia: 2026-05-20

## 1. Objetivo Deste Arquivo

Este documento explica o funcionamento atual do ForgeDesk a partir de um caso
de uso unico e comum: um usuario/operador quer desenvolver uma feature em um
projeto existente.

Ele descreve:

- o que o sistema se propoe a coordenar;
- quais partes existem hoje;
- quais partes seriam acionadas em sequencia;
- onde o fluxo para por governanca;
- quais capacidades ainda estao ausentes ou bloqueadas por contrato.

Este documento nao substitui os contratos canonicos. Ele e uma leitura guiada
para entender o produto em movimento.

## 1.1 Convencao De Rotulos

Para evitar ambiguidade, este documento usa os seguintes rotulos:

- `Ausencia atual` ou `Pendencia futura`:
  algo desejavel, planejado ou necessario que ainda nao foi implementado.
- `Fronteiras desta etapa` ou `Fora de escopo por design`:
  algo que nao deve acontecer nesta etapa por seguranca e governanca.
- `Garantias atuais`, `Garantias desta etapa` ou `Garantias de seguranca`:
  protecoes ativas que a etapa ja aplica hoje.
- `Limitacao operacional atual` ou `Estado parcial`:
  limitacao de comportamento atual que nao e abertura para acao insegura.

## 2. Conceito Atual Do Produto

Conceitualmente, o ForgeDesk caminha para ser um control plane local-first para
desenvolvimento de software governado.

Na pratica atual, ele e:

- um Task Core para registrar uma demanda de trabalho;
- um Control Plane para validar gates, briefing, decomposicao, estrategia,
  contexto e lineage;
- um Runtime Alpha read-only para diagnostico auditavel;
- um Default Autonomous Agent Runtime em primeira fatia, que passa a ser o modo
  padrao desejado para localhost/projetos de teste;
- um fluxo controlado de proposta, revisao e aplicacao de patch;
- um fluxo de delivery local Git controlado;
- um fluxo remoto GitHub-first para prepare, validacao read-only, push
  controlado, criacao de PR, status sync, reconciliacao manual/read-only e
  merge governado;
- um conjunto de read models para orientar o operador, principalmente Guided
  Delivery Flow e Governed Delivery Lineage.

O sistema esta sendo reorientado para agente autonomo por padrao. A autonomia
nao significa shell livre nem ausencia de limites: o agente atua dentro do
projeto selecionado, com command runner allowlisted, logs, artifacts, diff,
timeout e configuracao de permissoes.

## 3. Atores Do Caso De Uso

```text
Usuario/Operador
Frontend ForgeDesk
Backend API
Banco de dados
Runtime Alpha read-only
Reviewer agent deterministico
Git local controlado
Provider remoto GitHub-first
```

Papel de cada ator:

| Ator | Papel hoje |
| --- | --- |
| Usuario/Operador | Cria task, informa contexto, confirma acoes mutaveis e interpreta blockers. |
| Frontend ForgeDesk | Exibe Task Core e Guided Delivery Flow minimo; nao cobre todos os endpoints existentes. |
| Backend API | Orquestra validacoes, estados, artifacts, audit trail e endpoints seguros. |
| Banco de dados | Guarda tasks, gates, intents, attempts, artifacts, patches, delivery, PR remoto, merge e lineage. |
| Runtime Alpha | Executa diagnostico read-only em sandbox temporario, sem alterar o projeto real. |
| Reviewer agent | Revisa PatchProposal de forma local/deterministica antes da aplicacao. |
| Git local controlado | Cria branch/commit/revert em caminhos governados, sem shell livre. |
| Provider GitHub-first | Consulta e muta remoto somente nos endpoints governados. |

## 4. Premissa Do Exemplo

O usuario/operador abre o projeto e identifica uma tarefa:

```text
Implementar a feature "adicionar filtro por status na lista de tickets".
```

`Cliente` pode ser a origem da demanda (quem pediu a feature), mas nao e
necessariamente quem opera o ForgeDesk no fluxo diario.

Importante: hoje o ForgeDesk nao e um editor de codigo completo. O operador
pode abrir arquivos no IDE, entender o codigo e escrever a tarefa no ForgeDesk,
mas o sistema ainda nao oferece um editor in-app para modificar qualquer arquivo
livremente.

Mudancas reais no projeto entram apenas pelo fluxo governado:

```text
PatchProposal -> PatchReview -> PatchApplication -> GitDelivery -> LocalCheckRun
-> RemotePullRequest -> merge governado
```

Novo fluxo padrao em M10:

```text
Task -> Default Autonomous Agent -> leitura de arquivos -> plano curto
-> edicao direta controlada -> command runner allowlisted -> logs/artifacts
-> Guided Delivery Flow -> commit/PR/merge conforme configuracao
```

O fluxo governado antigo continua existindo. `PatchProposal` e `PatchReview`
podem continuar como caminho conservador/configuravel, mas deixam de ser a unica
forma conceitual de o produto trabalhar.

## 5. Sequencia Principal

### 5.1 Projeto E Task

O operador registra ou seleciona um projeto e cria uma task.

Endpoints atuais relevantes:

```http
POST /projects
POST /projects/{project_id}/tasks
GET /tasks/{task_id}/context
GET /tasks/{task_id}/guided-delivery-flow
```

Objetos acionados:

- `Project`;
- `Task`;
- `TaskEvent`;
- `TaskContext`;
- `GuidedDeliveryFlow`.

Resultado esperado:

- a task existe no banco;
- o sistema passa a ter um identificador operacional para todo o trabalho;
- eventos e contexto inicial ficam auditaveis.

Ausencia atual:

- nao ha criacao automatica de feature a partir de texto livre;

Fronteiras desta etapa:

- criar uma task nao edita o projeto real;
- criar uma task nao executa comandos;
- agentes e alteracoes reais entram apenas em etapas posteriores do fluxo governado.

### 5.1.1 Caminho Padrao M10 - Default Autonomous Agent

Depois da task criada, o caminho padrao desejado passa a ser acionar o agente
autonomo.

Endpoint atual:

```http
POST /tasks/{task_id}/autonomous-agent/invocations
```

Objetos acionados:

- `DefaultAutonomousAgentInvocation`;
- `TaskContext`;
- artifacts/logs gerenciados;
- `GuidedDeliveryFlow`.

Resultado esperado:

- o agente carrega o contexto da task;
- faz file discovery limitado quando nao ha `read_paths` explicito;
- le arquivos permitidos do projeto;
- produz plano curto;
- edita arquivos dentro do projeto quando `allow_file_write=true`;
- roda comando allowlisted quando `allow_project_commands=true`;
- usa retry advisor deterministico quando o comando falha;
- registra review leve e resultado final estruturado;
- registra diff, candidatos, arquivos lidos/alterados, comandos, output,
  retry decisions e iteracoes;
- atualiza o Guided Delivery Flow.

Garantias desta etapa:

- path precisa permanecer dentro do projeto selecionado;
- command runner usa `cwd` controlado, timeout e `shell=False`;
- output e artifacts sao limitados/sanitizados;
- deploy continua bloqueado;
- provider real bloqueia com motivo claro se nao houver credencial/client.
- falha repetida vira `needs_human` em vez de loop infinito.

Pendencias futuras:

- provider real com client/custo/retry completos;
- commit/PR/merge automaticos conforme configuracao;
- UI operacional completa;
- rollback local mais ergonomico para edicoes diretas.

Adaptacao SWE-AF em M10.1:

- aproveita o modelo mental de coder loop, retry advisor, review leve e
  sintese final;
- nao copia codigo cru, prompts nem runtime paralelo do SWE-AF;
- nao adiciona DAG executor, worker/scheduler ou shell livre.

### 5.2 Qualification Gate

O operador ou fluxo chama a qualificacao para classificar se a task esta pronta
para seguir.

Endpoint atual:

```http
POST /tasks/{task_id}/qualify
```

Objetos acionados:

- `GateState`;
- `GateDecision`;
- `TaskEvent`.

Resultado esperado:

- o sistema registra a decisao do gate;
- se a task nao estiver qualificada, o Guided Delivery Flow mostra blocker ou
  proximo passo de correcao.

Fronteiras desta etapa:

- qualification classifica e valida a task;
- nao executa codigo;
- nao aplica alteracao no projeto.

### 5.3 Briefing Da Feature

O operador descreve objetivo, contexto, restricoes, criterios de aceite e
expectativa de entrega.

Endpoints atuais:

```http
POST /tasks/{task_id}/briefing
POST /tasks/{task_id}/briefing/validate
```

Objetos acionados:

- `Briefing`;
- `GateState`;
- `GateDecision`;
- `TaskContext`;
- `TaskEvent`.

Resultado esperado:

- o sistema separa pedido bruto de briefing validado;
- o contexto fica pronto para decomposicao.

Limitacao operacional atual:

- o ForgeDesk nao garante sozinho que o briefing esta correto do ponto de vista
  de produto; ele registra e valida estrutura/estado conforme os contratos.

### 5.4 Decomposicao Em Blocos

A feature e quebrada em blocos de trabalho.

Endpoints atuais:

```http
POST /tasks/{task_id}/blocks
POST /tasks/{task_id}/decomposition/validate
```

Objetos acionados:

- `TaskBlock`;
- `GateState`;
- `GateDecision`;
- `TaskContext`;
- `TaskEvent`.

Resultado esperado:

- o trabalho deixa de ser uma task monolitica;
- o sistema passa a ter blocos para ownership, conflitos e lineage.

Capacidade futura nao implementada:

- nao existe scheduler que distribui blocos para workers;
- nao existe execucao paralela distribuida.

### 5.5 Estrategia De Execucao

O sistema registra a estrategia pretendida para executar a feature.

Endpoints atuais:

```http
POST /tasks/{task_id}/execution-strategy
POST /tasks/{task_id}/execution-strategy/validate
POST /tasks/{task_id}/execution-requests
```

Objetos acionados:

- `TaskExecutionPlan`;
- `ExecutionApprovalRecord`;
- `ExecutionRequest`;
- `ExecutionOperation`;
- `GateState`;
- `GateDecision`.

Resultado esperado:

- a intencao operacional fica registrada;
- o plano pode listar operacoes pretendidas e riscos;
- nada e executado ainda por esse registro.

Garantias desta etapa:

- `ExecutionRequest` e planning-only;
- nao autoriza shell livre;
- nao autoriza comando arbitrario;
- nao autoriza alteracao direta do projeto real.

### 5.6 Runtime Alpha Read-only

Se o trabalho seguir para diagnostico, o Runtime Alpha pode executar apenas
ferramentas internas permitidas em sandbox temporario.

O Runtime Alpha e a base segura de execucao auditavel. Ele nao representa o
estagio final dos agentes. Agentes mais completos entram depois como Provider
Runtime Agent e agentes especializados, mas ainda dentro das mesmas fronteiras
de governanca: TaskContext, policy, staleness, logs, artifacts, review e
aplicacao controlada. Mesmo com evolucao de agentes, o fluxo nao deve permitir
edicao livre do projeto nem bypass de PatchProposal/PatchApplication.

Objetos acionados:

- `ExecutionAttempt`;
- `ExecutionResult`;
- `ExecutionLog`;
- `ExecutionArtifact`.

Garantias atuais:

- modo read-only;
- sandbox temporario controlado;
- sem shell;
- sem Git;
- sem rede;
- sem secrets;
- sem aplicacao de patch;
- sem alteracao do projeto real.

Resultado esperado:

- logs e artifacts de diagnostico;
- possivel material para uma proposta futura.

Pendencias futuras:

- agent provider/LLM real ainda nao esta ativo por padrao;
- agentes especializados mais autonomos ainda dependem de contratos adicionais
  de seguranca e governanca.

### 5.7 PatchProposal

Quando existe uma proposta de mudanca, ela entra como diff persistido.

Endpoint atual:

```http
POST /execution-attempts/{attempt_id}/patch-proposals
```

Objetos acionados:

- `PatchProposal`;
- `ExecutionArtifact`;
- `TaskEvent`.

Resultado esperado:

- o diff fica auditavel;
- a proposta ainda nao altera o projeto real;
- staleness e hashes podem ser avaliados antes da aplicacao.

Fronteiras desta etapa:

- proposal nao aplica mudanca;
- proposal nao altera working tree;
- aplicacao so ocorre depois, via PatchApplication aprovada.

### 5.8 PatchReview

A proposta passa por revisao controlada.

Endpoints atuais:

```http
POST /patch-proposals/{proposal_id}/reviews
PATCH /patch-proposals/{proposal_id}/review-status
```

Objetos acionados:

- `PatchReview`;
- `PatchProposal`.

Resultado esperado:

- o `reviewer_agent` local/deterministico emite decisao estruturada;
- a proposta pode ficar aceita, rejeitada, bloqueada ou pendente;
- o Guided Delivery Flow usa esse estado para liberar ou bloquear proximos
  passos.

Fronteiras desta etapa:

- review emite decisao ou recomendacao estruturada;
- review nao aplica patch, nao faz merge e nao faz deploy;
- aprovacao operacional continua separada.

### 5.9 PatchApplication

Somente depois de proposta aceita e confirmacao explicita, o ForgeDesk pode
aplicar o patch no projeto real.

Endpoint atual:

```http
POST /patch-proposals/{proposal_id}/applications
```

Objetos acionados:

- `PatchApplication`;
- `ExecutionArtifact`;
- backups por arquivo;
- `TaskEvent`.

Garantias atuais:

- confirmacao explicita;
- validacao de path;
- stale check;
- backup;
- rollback por arquivo em falha;
- aplicacao local controlada.

Resultado esperado:

- o working tree local passa a conter a mudanca;
- a aplicacao fica auditavel.

Garantias de seguranca:

- nao ha aplicacao sem review;
- nao ha aplicacao por comando arbitrario;
- nao ha deploy apos aplicar patch.

### 5.10 Coordenacao Multiagente Sequencial

Se houver mais de um papel/assignment, o sistema registra ownership e conflitos.

Endpoint atual:

```http
POST /tasks/{task_id}/agent-assignments
```

Objetos acionados:

- `AgentAssignment`;
- `AgentConflict`.

Resultado esperado:

- conflitos por path, task block e capability podem bloquear trabalho;
- decision lineage fica registrado;
- assignments stale nao bloqueiam o contexto atual.

Capacidade futura nao implementada:

- nao existe multiagente distribuido;
- nao existe worker/scheduler/queue;
- nao existe execucao concorrente automatica.

### 5.11 GitDelivery Local

Depois de patch aplicado, o sistema pode criar branch e commit local governados.

Endpoints atuais:

```http
POST /patch-applications/{application_id}/git-deliveries
POST /git-deliveries/{delivery_id}/rollback
```

Objetos acionados:

- `GitDelivery`;
- `GitDeliveryRollback`;
- `ExecutionArtifact`;
- `TaskEvent`.

Resultado esperado:

- branch local controlada;
- commit local controlado;
- rollback local via revert commit quando autorizado.

Garantias desta etapa:

- nao usa shell livre;
- nao usa `git reset`;
- rollback nao e reset destrutivo;
- nao faz push nesta etapa;
- nao cria PR nesta etapa;
- nao faz deploy.

Fronteiras desta etapa:

- GitDelivery nao e shell runner;
- commit so ocorre dentro do fluxo governado;
- push remoto e etapa separada;
- PR remoto e etapa separada;
- deploy continua fora.

### 5.12 LocalCheckRun

O sistema pode executar checks locais allowlisted.

Endpoints atuais:

```http
POST /patch-applications/{application_id}/local-checks
POST /git-deliveries/{delivery_id}/local-checks
```

Objetos acionados:

- `LocalCheckRun`;
- `ExecutionArtifact`.

Resultado esperado:

- check local auditavel;
- resultado resumido para readiness e Guided Delivery Flow.
- a execucao pode ocorrer depois de PatchApplication;
- a execucao pode ocorrer depois de GitDelivery;
- o gatilho segue policy e estado do fluxo.

Garantias atuais:

- apenas checks internos allowlisted;
- sem shell livre;
- sem comando arbitrario.

Fronteiras desta etapa:

- nao ha caixa de texto para rodar qualquer comando;

Pendencia futura:

- executor mais amplo de testes/CI local ainda nao existe.

### 5.13 Remote PR Readiness, Prepare E Validate Remote

Com delivery local e checks, o sistema pode preparar uma entrega remota.

Endpoints atuais:

```http
GET /git-deliveries/{delivery_id}/remote-pr-readiness
POST /git-deliveries/{delivery_id}/remote-prs/prepare
POST /remote-prs/{remote_pr_id}/validate-remote
```

Objetos acionados:

- `RemotePullRequest`;
- snapshots sanitizados;
- artifacts de validacao.

Resultado esperado:

- readiness mostra se a entrega pode virar PR remoto;
- prepare cria uma intencao auditavel sem chamar remoto;
- validate-remote consulta repositorio, permissao inferida, target branch e
  conflito de source branch de forma read-only.

Garantias atuais:

- token apenas em memoria;
- snapshots sanitizados;
- nenhuma mutacao remota em validate-remote.
- validate-remote e read-only;
- nao faz push;
- nao cria PR;
- nao faz merge;
- nao faz deploy.

### 5.14 Controlled Push

Se o preflight remoto permitir, o sistema pode fazer push governado da branch.

Endpoint atual:

```http
POST /remote-prs/{remote_pr_id}/push
```

Objetos acionados:

- `RemotePullRequest`;
- `ExecutionArtifact`;
- snapshots de push.

Resultado esperado:

- branch remota criada/atualizada por refspec unica;
- `push_status = pushed` quando confirmado;
- artifact auditavel.

Garantias atuais:

- confirmacao explicita;
- branch, commit e remote esperados precisam casar;
- cleanup pendente, staleness, divergencia e permissao invalida bloqueiam;
- nao cria PR automaticamente;
- nao faz merge;
- nao faz deploy.

Fronteiras desta etapa:

- push nao cria PR automaticamente;
- push nao faz merge;
- push nao faz deploy;
- PR creation e etapa separada.

### 5.15 Remote PR Creation

Depois do push governado, o sistema pode criar o PR remoto real via API.

Endpoint atual:

```http
POST /remote-prs/{remote_pr_id}/create-pr
```

Objetos acionados:

- `RemotePullRequest`;
- provider GitHub-first;
- artifact auditavel.

Resultado esperado:

- `pr_created = true`;
- `pr_url`, `pr_number`, `remote_pr_id` e status ficam persistidos;
- a task passa a ter PR remoto rastreavel.

Garantias atuais:

- confirmacao explicita;
- push precisa estar confirmado;
- validacao remota precisa ser recente;
- branch e commit precisam casar;
- token permanece em memoria;
- erro remoto e sanitizado.

Fronteiras desta etapa:

- criar PR nao faz merge;
- criar PR nao faz deploy.
- merge governado e etapa posterior e separada.

### 5.16 Remote PR Status Sync

Depois que o PR existe, o status remoto pode ser sincronizado.

Endpoint atual:

```http
POST /remote-prs/{remote_pr_id}/refresh-status
```

Objetos acionados:

- `RemotePullRequest`;
- snapshots de reviews/checks/status.

Resultado esperado:

- estado do PR fica atualizado;
- reviews e checks resumidos entram no read model;
- merge readiness passa a ter dados para avaliar.

Garantias atuais:

- read-only;
- nao muda PR;
- nao faz merge;
- nao faz deploy.

Pendencia futura:

- nao ha polling por worker/scheduler;
- operador ou fluxo precisa chamar refresh.

### 5.17 Remote Cleanup / Reconciliation

Se houver estado remoto residual, push incerto ou necessidade manual, o sistema
usa reconciliacao segura.

Endpoints atuais:

```http
POST /remote-prs/{remote_pr_id}/reconcile
POST /remote-prs/{remote_pr_id}/resolve-manual-cleanup
```

Objetos acionados:

- `RemotePullRequest`;
- artifact de reconciliacao;
- resolucao manual auditavel.

Resultado esperado:

- branch remota residual e inspecionada de forma read-only;
- operador pode registrar resolucao manual;
- blockers impedem continuidade enquanto cleanup pendente for relevante.

Garantias atuais:

- reconciliacao e read-only para inspecao;
- nao apaga branch remota automaticamente;
- nao faz cleanup remoto mutavel perigoso;
- nao faz deploy.

Pendencia futura:

- cleanup remoto governado e automatizado ainda nao existe;
- worker/background reconciliation ainda nao existe.

### 5.18 Merge Readiness E Merge Governado

Quando o PR remoto esta aberto, atualizado e aprovado, o sistema avalia merge.

Endpoints atuais:

```http
GET /remote-prs/{remote_pr_id}/merge-readiness
POST /remote-prs/{remote_pr_id}/merge
```

Objetos acionados:

- `RemotePullRequest`;
- provider GitHub-first;
- artifact de merge;
- snapshots de readiness.

Pre-condicoes principais:

- PR criado e aberto;
- PR nao draft;
- status remoto recente;
- reviews aprovados;
- checks aprovados;
- sem checks pending/failing;
- mergeability comprovada;
- head SHA esperado precisa casar;
- source/target branch precisam casar;
- lineage local completo;
- local checks validos;
- sem cleanup pendente;
- confirmacao explicita e especifica.

Resultado esperado:

- merge remoto governado por API;
- metodo inicial conservador `squash`;
- status e metadata de merge persistidos.

Garantias atuais:

- merge nao usa shell;
- merge nao usa Git CLI;
- merge nao ativa auto-merge;
- merge nao implica deploy;
- deploy_enabled permanece false.

Pendencias futuras:
- rollback remoto pos-merge ainda nao existe;
- nao ha deploy pos-merge;
- suporte a metodos alem de `squash` ainda nao existe;
- nao ha reconciliacao automatica em background depois do merge.

### 5.19 Finalizacao Hoje

No estado atual, uma feature pode chegar ate:

```text
Task governada -> Patch aplicado -> Commit local -> Checks locais -> Push
controlado -> PR remoto -> Status sync -> Merge governado
```

O fim operacional atual e o merge governado e auditavel do PR remoto.

Pendencia futura:

- deploy real ainda nao existe;
- rollback de deploy ainda nao existe;
- promocao de ambiente ainda nao existe;
- scheduler/worker pos-merge ainda nao existe;
- monitoramento automatico de release ainda nao existe.

Deploy Governance existe apenas como contrato. Portanto, se o usuario espera
"feature em producao", essa parte ainda esta ausente.

## 6. Visao Em Sequencia

```mermaid
sequenceDiagram
    participant O as Operador
    participant UI as Frontend
    participant API as Backend API
    participant DB as Banco
    participant RT as Runtime Alpha
    participant RV as Reviewer Agent
    participant G as Git Local
    participant GH as GitHub Provider

    O->>UI: escreve task de feature
    UI->>API: POST /projects/{project_id}/tasks
    API->>DB: cria Task e TaskEvent

    O->>UI: qualifica, briefing, decomposicao, estrategia
    UI->>API: endpoints de gates
    API->>DB: GateState, GateDecision, TaskContext

    UI->>API: cria ExecutionRequest
    API->>DB: intent planning-only

    UI->>API: inicia diagnostico permitido
    API->>RT: Runtime Alpha read-only
    RT->>DB: logs/artifacts/results

    UI->>API: registra PatchProposal
    API->>DB: diff persistido
    API->>RV: revisao deterministica
    RV->>DB: PatchReview

    O->>UI: confirma aplicacao
    UI->>API: POST /patch-proposals/{id}/applications
    API->>DB: PatchApplication auditavel

    O->>UI: confirma delivery local
    UI->>API: POST /patch-applications/{id}/git-deliveries
    API->>G: branch/commit local controlado
    API->>DB: GitDelivery

    UI->>API: run local check allowlisted
    API->>DB: LocalCheckRun

    UI->>API: prepare/validate/push/create PR
    API->>GH: validate read-only, push governado, create PR API
    API->>DB: RemotePullRequest

    UI->>API: refresh status e merge readiness
    API->>GH: status read-only
    API->>DB: snapshots reviews/checks

    O->>UI: confirma merge governado
    UI->>API: POST /remote-prs/{id}/merge
    API->>GH: squash merge API
    API->>DB: merge metadata

    Note over API,GH: Sem deploy, sem shell livre, sem worker/scheduler
```

## 7. Tabela De Estado Por Etapa

| Etapa | Existe hoje | Mutacao | Saida principal | Fronteira ou limitacao atual |
| --- | --- | --- | --- | --- |
| Criar task | Sim | Banco | `Task`, `TaskEvent` | Nao implementa feature sozinho. |
| Qualification | Sim | Banco | `GateDecision` | Nao executa codigo. |
| Briefing | Sim | Banco | briefing validado | Nao substitui decisao de produto. |
| Decomposicao | Sim | Banco | `TaskBlock` | Sem scheduler/worker. |
| Estrategia | Sim | Banco | `ExecutionRequest` planning-only | Nao executa comandos. |
| Runtime Alpha | Sim | Sandbox read-only + banco | logs/artifacts | Sem shell, Git, rede, secrets ou patch. |
| PatchProposal | Sim | Banco | diff auditavel | Nao altera working tree. |
| PatchReview | Sim | Banco | decisao estruturada | Sem LLM amplo aplicando mudanca. |
| PatchApplication | Sim | Arquivos locais controlados + banco | patch aplicado | Exige review/confirmacao; sem deploy. |
| Agent coordination | Sim | Banco | ownership/conflitos | Sequencial; sem distribuicao. |
| GitDelivery | Sim | Git local controlado + banco | branch/commit | Sem push automatico. |
| LocalCheckRun | Sim | Banco/artifacts | check allowlisted | Sem comando arbitrario. |
| Remote prepare | Sim | Banco | intencao auditavel | Sem remoto mutavel. |
| Validate remote | Sim | Provider read-only + banco | snapshot remoto | Sem push/PR/merge. |
| Controlled push | Sim | Remoto controlado + banco | branch remota | Exige confirmacao; sem PR automatico. |
| Create PR | Sim | API remota + banco | PR URL/numero/status | Sem merge/deploy. |
| Refresh PR status | Sim | Provider read-only + banco | reviews/checks/status | Sem polling automatico. |
| Reconciliation | Sim | Read-only + banco | estado residual/manual | Sem delete remoto automatico. |
| Merge readiness | Sim | Read-only + banco | blockers/readiness | Nao muda remoto. |
| Merge governado | Sim | API remota + banco | merge metadata | Somente `squash`; sem deploy. |
| Deploy | Contrato apenas | Nenhuma | blocker/ausencia | Nao implementado. |

## 8. Guided Delivery Flow No Caso De Uso

Durante todo o fluxo, o operador deveria consultar:

```http
GET /tasks/{task_id}/guided-delivery-flow
```

Esse read model agrega:

- estado atual da task;
- proximo passo recomendado;
- acoes disponiveis;
- acoes bloqueadas;
- blockers;
- warnings;
- artifacts/logs recentes;
- status de PatchProposal, PatchReview e PatchApplication;
- status de LocalCheckRun;
- status de GitDelivery;
- status de RemotePullRequest;
- push status;
- PR URL/numero/status;
- snapshots de checks/reviews remotos;
- flags de seguranca.
- status da ultima invocation do Default Autonomous Agent;
- plano do agente;
- arquivos candidatos;
- arquivos lidos/alterados;
- comandos executados;
- iteracoes e diff final.
- retry decisions, review leve e resultado final estruturado.

Flags esperadas no fluxo:

```text
deploy_enabled=false
shell_enabled=false
worker_scheduler_enabled=false
```

Depois de M8.1, merge governado existe por endpoint proprio, mas deploy continua
desabilitado e separado.

## 9. Fronteiras, Limitacoes E Pendencias Importantes

### 9.1 Fronteiras De Seguranca Intencionais

- Shell livre e fora de escopo por design.
Shell livre significa permitir que usuario ou agente envie comandos arbitrarios
para o sistema operacional, como `npm test`, `python script.py`,
`git checkout`, `rm` e similares.
Isso e ausente por design porque abriria uma superficie de risco muito grande.
O ForgeDesk usa ferramentas e checks allowlisted, com policy, logs, timeout e
escopo controlado. Se algum runner de comandos existir no futuro, ele deve ser
um contrato proprio, com allowlist, sandbox, auditoria e limites. Ele nao deve
nascer como shell livre.
- Agente nao edita livremente o projeto nem bypassa
  PatchProposal/PatchApplication.
- Merge sem confirmacao explicita nao e permitido.
- Deploy automatico nao e permitido.
- Cleanup remoto automatico perigoso nao e permitido.

### 9.2 Limitacoes Operacionais Atuais

- frontend ainda nao cobre toda a operacao avancada disponivel no backend;
- status sync remoto depende de chamada manual, sem polling recorrente;
- testes contra remoto real nao sao executados por contrato;
- provider remoto esta em modo GitHub-first nesta fase.

### 9.3 Pendencias Futuras Reais

- editor in-app completo para operacao de desenvolvimento;
- deploy real, rollback de deploy e promocao de ambiente;
- policy de ambientes e secrets para deploy governado;
- worker/scheduler/queue para escala e automacao;
- cleanup remoto governado com seguranca operacional;
- provider runtime agent real seguro com contratos adicionais;
- retencao imutavel completa de auditoria;
- RBAC/multiusuario, caso seja incorporado ao roadmap de produto.

Queue e uma fila de trabalhos. Worker e um processo que consome trabalhos da
fila e executa em background. Scheduler agenda execucoes, retries ou rotinas
recorrentes.
Hoje o ForgeDesk opera de forma sequencial e controlada, sem background
distribuido, o que e suficiente para o fluxo governado atual.
Worker/scheduler/queue sao capacidades futuras para escala e automacao, mas so
devem entrar preservando TaskContext, policy, staleness, ownership, logs,
artifacts e audit trail.

## 10. Como Ler O Estado Final De Uma Feature

Para entender onde uma feature esta hoje, comece por:

1. `GET /tasks/{task_id}/guided-delivery-flow`
2. `GET /tasks/{task_id}/governed-delivery-lineage`
3. `GET /tasks/{task_id}/context`
4. registros associados de `PatchProposal`, `PatchReview`, `PatchApplication`,
   `GitDelivery`, `LocalCheckRun` e `RemotePullRequest`
5. `GET /remote-prs/{remote_pr_id}/merge-readiness`, se ja houver PR remoto

Se o fluxo mostrar deploy como proximo passo esperado pelo negocio, isso deve
ser tratado como ausencia atual do produto, nao como falha de execucao.

## 11. Resumo Curto

Hoje o ForgeDesk consegue governar uma feature desde a task ate o merge remoto
controlado, desde que cada etapa tenha sido validada e confirmada.

Ele ainda nao entrega a feature em producao, nao edita codigo livremente por
agente amplo, nao roda shell arbitrario, nao distribui trabalho por workers e
nao executa cleanup remoto perigoso automaticamente.
