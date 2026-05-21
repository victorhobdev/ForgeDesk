# ForgeDesk — Fluxo Atual para Desenvolvimento de uma Feature

Status: documento de entendimento operacional
Data de referência: 2026-05-20
Escopo: caso de uso principal — desenvolver uma feature usando o estado atual do ForgeDesk

> Este documento descreve o ForgeDesk pelo caminho de uso mais importante: um cliente/desenvolvedor abre o projeto, descreve uma tarefa de feature e conduz essa tarefa até onde a plataforma consegue ir hoje.
>
> O objetivo não é listar todas as APIs nem todos os testes. O objetivo é responder: **o que acontece no sistema, quais partes são acionadas, o que já funciona, o que é parcial e onde o fluxo ainda para**.

---

## 1. Leitura rápida

O ForgeDesk hoje pode ser entendido como uma plataforma de entrega governada que evoluiu em camadas:

```text
Control Plane / Task Core
  -> Runtime Alpha read-only
  -> PatchProposal / PatchReview / PatchApplication
  -> GitDelivery local
  -> Remote PR prepare / validate / push / create PR / status sync
  -> Guided Delivery Flow
  -> Remote cleanup / reconciliation
  -> Merge governance
  -> Deploy governance apenas em contrato
```

Em termos de produto, o ForgeDesk já possui bastante backend operacional e uma UI guiada inicial, mas ainda não é uma fábrica autônoma completa.

A forma mais honesta de resumir o estado atual é:

```text
O ForgeDesk consegue governar uma feature desde task/contexto até PR remoto e merge governado,
com várias proteções de auditoria, staleness, review e checks.

Deploy real ainda não existe.
Provider runtime agent real ainda não está liberado por padrão.
Worker/scheduler/queue e shell livre continuam fora.
```

---

## 2. Caso de uso escolhido

### Caso: desenvolver uma feature

Exemplo de entrada do usuário:

> “Adicionar suporte a filtro por status na listagem de tasks.”

A experiência conceitual desejada é:

```text
Cliente abre o projeto
  -> escreve a tarefa
  -> ForgeDesk monta contexto
  -> agente diagnostica
  -> sistema gera/propoe patch
  -> patch é revisado
  -> patch é aplicado localmente
  -> checks rodam
  -> commit local é criado
  -> branch é publicada
  -> PR remoto é criado
  -> status/reviews são sincronizados
  -> merge é avaliado e, se permitido, executado
  -> deploy permanece fora por enquanto
```

Importante: “cliente abrindo um arquivo” não significa hoje que o ForgeDesk seja um editor de código completo. O fluxo canônico é orientado por **Project / Task / Briefing / TaskContext**. Se a UI permitir selecionar arquivos ou paths, isso alimenta escopo/contexto; se não permitir, essa parte ainda precisa ser representada por task, briefing, blocks e caminhos associados.

---

## 3. Legenda de status

| Status | Significado |
|---|---|
| Implementado | Existe no backend e/ou UI conforme o estado reportado. |
| UI parcial | Existe alguma visualização/ação na UI, mas não cobre tudo. |
| API/backend | Existe como endpoint/service/model, mas pode não ter UX completa. |
| Read-only | Consulta, readiness, preview ou validação sem mutação. |
| Mutação local | Altera working tree ou Git local. |
| Mutação remota | Altera algo no remoto, como push, PR ou merge. |
| Bloqueado/ausente | Ainda não existe ou está deliberadamente fora. |

---

## 4. Fluxo ponta a ponta atual

### Etapa 0 — Cliente abre o projeto e descreve a feature

**Intenção do usuário**

O cliente/desenvolvedor entra no ForgeDesk, escolhe um projeto e descreve a feature desejada.

**O que o sistema deveria receber**

- projeto;
- task;
- briefing;
- escopo desejado;
- arquivos/paths relevantes, se informados;
- critérios de aceite;
- restrições.

**Partes acionadas**

- Project / Task;
- Briefing;
- TaskBlock, se houver decomposição;
- ExecutionStrategy / ExecutionPlan, quando aplicável.

**Estado atual**

Implementado como parte do Control Plane / Task Core.

**Lacuna importante**

Se a ideia for literalmente “abrir um arquivo e escrever uma tarefa em cima daquele arquivo”, é preciso confirmar na UI atual se existe uma experiência de seleção/navegação de arquivo. Conceitualmente, o ForgeDesk já consegue trabalhar por task/contexto/paths; como editor de arquivo, não parece ser o foco principal atual.

---

### Etapa 1 — Control Plane monta o contexto da task

**O que acontece**

Depois que a task existe, o ForgeDesk consolida o estado necessário para decidir se algo pode avançar.

**Partes acionadas**

- TaskContext;
- GateDecision;
- GateState;
- readiness;
- execution readiness;
- permission preview;
- approval preview;
- dry-run planner;
- pre-execution checklist;
- staleness / effective_stale.

**Saída esperada**

Um contexto governado da task:

```text
Task + briefing + blocks + gates + plan + readiness + policy + context_hash
```

**Estado atual**

Implementado. Essa é a base histórica do ForgeDesk.

**O que ainda não é execução**

Permission preview, approval preview, dry-run planner e checklist continuam sendo avaliação/controle. Eles não significam, sozinhos, autorização para mutação.

---

### Etapa 2 — ExecutionRequest / ExecutionOperation

**O que acontece**

O usuário ou sistema registra a intenção de executar uma operação ligada à task.

**Partes acionadas**

- ExecutionRequest;
- ExecutionOperation;
- ExecutionApprovalRecord;
- ExecutionIntent;
- staleness check.

**Saída esperada**

Uma intenção/operação rastreável, ainda sem necessariamente executar algo perigoso.

**Estado atual**

Implementado.

**Regra de segurança**

Uma request/operation não deve virar tentativa se o contexto estiver stale ou fora do escopo permitido.

---

### Etapa 3 — Runtime Alpha read-only

**O que acontece**

O ForgeDesk cria uma tentativa de runtime controlada para diagnóstico/análise, ainda sem alterar o projeto real.

**Partes acionadas**

- Runtime Alpha;
- sandbox workspace;
- ExecutionAttempt;
- ExecutionResult;
- ExecutionLog;
- ExecutionArtifact;
- tool runner interno restrito;
- diagnostic_agent.

**Tipo de ação**

Read-only / sandboxed.

**Saída esperada**

- attempt registrada;
- result estruturado;
- logs;
- artifacts;
- diagnóstico da task.

**Estado atual**

Implementado.

**Limites atuais**

- sem shell livre;
- sem Git no Runtime Alpha;
- sem rede livre;
- sem secrets;
- sem alteração no working tree real.

---

### Etapa 4 — PatchProposal

**O que acontece**

O sistema transforma a análise/execução em uma proposta de alteração, normalmente em formato de diff/unified diff.

**Partes acionadas**

- PatchProposal;
- ExecutionArtifact;
- PatchDiffService / validação de diff;
- context_hash;
- path guard;
- limites de tamanho/paths.

**Tipo de ação**

Criação de artifact revisável. Não altera o working tree real.

**Saída esperada**

Uma proposta de patch vinculada a:

- task;
- execution attempt/result;
- artifact;
- context_hash;
- escopo de arquivos.

**Estado atual**

Implementado.

**Regra de segurança**

PatchProposal não aplica nada. Ela é proposta, não mudança efetiva.

---

### Etapa 5 — PatchReview / reviewer_agent

**O que acontece**

O patch proposto é revisado por fluxo governado. O reviewer atual é local/determinístico no estado reportado.

**Partes acionadas**

- PatchReview;
- reviewer_agent;
- artifact hash validation;
- review decision;
- findings.

**Tipo de ação**

Revisão/auditoria. Não altera arquivos.

**Saída esperada**

- revisão registrada;
- status/recomendação;
- bloqueios se artifact foi adulterado, stale ou inválido.

**Estado atual**

Implementado.

**Limite**

Review agent não deve ser confundido com permissão irrestrita de aplicação. Aplicar mudança ainda é outra etapa.

---

### Etapa 6 — PatchApplication

**O que acontece**

Depois de proposta e revisão, o ForgeDesk pode aplicar o patch no working tree real.

**Partes acionadas**

- PatchApplication;
- approval explícito;
- staleness check;
- WorkingTreeGuard / path guard;
- backup por arquivo;
- rollback por arquivo;
- logs/artifacts.

**Tipo de ação**

Mutação local no working tree.

**Saída esperada**

- arquivos alterados localmente;
- aplicação registrada;
- backup;
- possibilidade de rollback básico;
- artifact de aplicação.

**Estado atual**

Implementado.

**Riscos controlados**

- bloqueia patch stale;
- bloqueia path fora de escopo;
- bloqueia reaplicação indevida de forma auditável;
- rollback parcial é auditável.

---

### Etapa 7 — LocalCheckRun

**O que acontece**

O sistema executa checks locais permitidos, sem shell livre.

**Partes acionadas**

- LocalCheckRun;
- local check registry;
- artifacts/logs.

**Tipo de ação**

Validação local allowlisted.

**Saída esperada**

- status de checks;
- logs/artifacts;
- blockers se check falhar.

**Estado atual**

Implementado.

**Limite**

Não é test runner arbitrário. Não roda qualquer comando de usuário.

---

### Etapa 8 — GitDelivery local

**O que acontece**

Depois da aplicação e checks, o ForgeDesk cria branch/commit local controlado.

**Partes acionadas**

- GitDelivery;
- GitDeliveryService;
- Git guards;
- commit local;
- artifact de GitDelivery.

**Tipo de ação**

Mutação local em Git.

**Saída esperada**

- branch local;
- commit local;
- vínculo task -> proposal -> application -> git delivery;
- logs/artifacts.

**Estado atual**

Implementado.

**Limites**

- não é shell livre;
- usa subprocess controlado onde necessário;
- não faz push automaticamente;
- não faz merge/deploy.

---

### Etapa 9 — GitDeliveryRollback

**O que acontece**

Se necessário, o sistema pode criar rollback local por `git revert` controlado.

**Partes acionadas**

- GitDeliveryRollback;
- git revert controlado;
- audit artifact;
- manual cleanup flag em falha incerta.

**Tipo de ação**

Mutação local em Git.

**Estado atual**

Implementado.

**Limite**

Se rollback entra em estado inconsistente e `abort` falha, o sistema registra auditoria e pode exigir resolução manual.

---

### Etapa 10 — RemotePullRequest prepare

**O que acontece**

O sistema prepara um registro para futura entrega remota.

**Partes acionadas**

- RemotePullRequest;
- remote-pr prepare endpoint;
- readiness snapshot;
- credential snapshot sem segredo;
- GitRemoteGuard.

**Tipo de ação**

Preparação local. Não chama remoto.

**Estado atual**

Implementado.

---

### Etapa 11 — Remote validation read-only

**O que acontece**

O ForgeDesk valida informações do remoto sem mutação.

**Partes acionadas**

- remote-pr validate-remote;
- GitHubRemotePrProvider read-only;
- RemotePrCredentialService;
- validation snapshot.

**Tipo de ação**

Consulta remota read-only.

**Saída esperada**

- repo acessível;
- target branch validada;
- source branch conflict check;
- permissão inferida/validada quando possível;
- `unknown_without_mutation` quando não puder provar sem mutar.

**Estado atual**

Implementado GitHub-first.

**Limites**

- testes usam mocks/fakes;
- provider além de GitHub ainda não existe;
- token fica em memória.

---

### Etapa 12 — Controlled remote push

**O que acontece**

Depois de validação, o ForgeDesk pode publicar a branch/commit remoto via push governado.

**Partes acionadas**

- `POST /remote-prs/{remote_pr_id}/push`;
- RemotePullRequest;
- GitDeliveryService;
- subprocess controlado com `git push --porcelain`;
- refspec única;
- confirmation payload;
- audit artifact.

**Tipo de ação**

Mutação remota.

**Saída esperada**

- `push_performed=true`;
- `push_status=pushed`, se sucesso;
- `remote_branch`;
- `remote_commit_sha`;
- artifact de push.

**Estado atual**

Implementado.

**Limites**

- não cria PR;
- não faz merge;
- não faz deploy;
- cleanup remoto ainda pode ser manual se houver branch residual.

---

### Etapa 13 — Remote PR creation

**O que acontece**

Depois do push controlado, o sistema cria um PR remoto real.

**Partes acionadas**

- `POST /remote-prs/{remote_pr_id}/create-pr`;
- provider GitHub-first via API;
- confirmation payload;
- RemotePullRequest;
- PR audit artifact.

**Tipo de ação**

Mutação remota.

**Saída esperada**

- `pr_created=true`;
- `pr_url`;
- `pr_number` ou `remote_pr_id`;
- status inicial do PR;
- artifact auditável.

**Estado atual**

Implementado conforme a última execução reportada.

**Limites**

- não faz merge;
- não faz deploy;
- testes usam fake/mocks para provider remoto;
- precisa de credencial real para uso real.

---

### Etapa 14 — Remote PR status / review sync

**O que acontece**

O ForgeDesk atualiza o estado remoto do PR: status, checks, reviews e informações relacionadas.

**Partes acionadas**

- `POST /remote-prs/{remote_pr_id}/refresh-status`;
- provider GitHub-first;
- PR status snapshot;
- reviews/checks snapshot.

**Tipo de ação**

Consulta remota read-only.

**Estado atual**

Implementado.

**Limites**

- sync é manual, sem polling automático;
- não há worker/scheduler/queue.

---

### Etapa 15 — Guided Delivery Flow

**O que acontece**

O sistema mostra ao usuário a etapa atual da entrega, blockers, warnings, próximo passo e status de entidades relacionadas.

**Partes acionadas**

- `GET /tasks/{task_id}/guided-delivery-flow`;
- GuidedDeliveryFlowService;
- frontend Guided Delivery Flow;
- summaries de Patch, GitDelivery, RemotePullRequest e PR.

**Tipo de ação**

UI/read model e ações seguras, conforme implementado.

**Estado atual**

Implementado conforme execução reportada.

**Valor para o usuário**

Essa é a camada que começa a transformar o backend em produto compreensível: mostra onde a task está e qual é o próximo passo.

---

### Etapa 16 — Remote cleanup / reconciliation

**O que acontece**

Se push/PR/remoto ficam em estado incerto, o sistema permite reconciliar estado remoto e registrar resolução manual.

**Partes acionadas**

- `POST /remote-prs/{id}/reconcile-remote`;
- `POST /remote-prs/{id}/resolve-manual-cleanup`;
- RemotePullRequest reconciliation fields;
- artifacts/logs.

**Tipo de ação**

Read-only remoto + resolução manual auditável.

**Estado atual**

Implementado em modo seguro.

**Limites**

- cleanup remoto automático ainda não existe;
- se houver branch remota residual, pode exigir ação manual fora do ForgeDesk.

---

### Etapa 17 — Audit retention

**O que acontece**

O sistema expõe política/read model de retenção auditável.

**Partes acionadas**

- audit retention policy service;
- `GET /audit-retention/policy`;
- docs de retenção.

**Estado atual**

Implementado como policy/read model.

**Limite importante**

Cascades críticas ainda estão marcadas como `schema_change_deferred=true`. Antes de deletes administrativos reais, o projeto precisa de tombstone/RESTRICT/export ou política equivalente.

---

### Etapa 18 — Provider Runtime Agent

**O que acontece**

Existe uma camada inicial para provider runtime agent, mas bloqueada por padrão e testada com fake/mocks.

**Partes acionadas**

- ProviderRuntimeAgentService;
- provider agent registry;
- endpoint de invocation.

**Estado atual**

Implementado em alpha/bloqueado por padrão.

**Limites**

- provider real amplo ainda não está liberado;
- sanitização genérica de segredos futuros ainda é risco médio;
- agente não deve aplicar mudança diretamente.

---

### Etapa 19 — Multiagent Coordination

**O que acontece**

O sistema coordena agentes/roles de forma sequencial, com ownership e conflict detection.

**Partes acionadas**

- AgentAssignment;
- AgentConflict;
- AgentCoordinationService;
- role/capability policy;
- decision lineage.

**Estado atual**

Implementado em beta sequencial.

**Limites**

- não é multiagente distribuído;
- não há scheduler/worker;
- concorrência ampla continua fora.

---

### Etapa 20 — Merge governance

**O que acontece**

Depois do PR criado e status sincronizado, o ForgeDesk avalia e pode executar merge governado.

**Partes acionadas**

- merge readiness;
- `POST /remote-prs/{remote_pr_id}/merge`;
- provider GitHub-first;
- confirmation payload;
- merge artifact;
- RemotePullRequest merge fields.

**Tipo de ação**

Mutação remota crítica.

**Estado atual**

Implementado em fatia controlada conforme M8.1 reportado.

**Limites**

- método inicial: squash;
- sem deploy;
- sem auto-merge;
- sem shell/Git CLI;
- sem testes contra GitHub real no ambiente reportado.

---

### Etapa 21 — Deploy governance

**O que acontece hoje**

Deploy real não existe. Existe contrato de governança de deploy.

**Partes existentes**

- docs de Deploy Governance;
- flags/readiness indicando deploy desabilitado;
- blockers explícitos.

**Estado atual**

Bloqueado/ausente como execução real.

**O que falta antes de deploy real**

- ambientes explícitos;
- secrets policy madura;
- rollback de deploy;
- provider fake/dry-run;
- readiness/dry-run;
- política de promoção;
- auditoria e confirmação explícita;
- possivelmente worker/scheduler, dependendo do desenho.

---

## 5. Sequência visual resumida

```mermaid
sequenceDiagram
    actor User as Cliente/Dev
    participant UI as ForgeDesk UI
    participant CP as Control Plane
    participant RT as Runtime Alpha
    participant Patch as Patch Services
    participant Git as GitDelivery
    participant Remote as Remote PR Services
    participant Provider as GitHub Provider

    User->>UI: Descreve feature / cria task
    UI->>CP: Cria Task + Briefing
    CP->>CP: TaskContext, gates, readiness, policy, staleness
    CP->>RT: ExecutionRequest/Operation -> Attempt
    RT->>RT: Sandbox + diagnostic_agent
    RT-->>CP: Result + logs + artifacts
    CP->>Patch: Gera PatchProposal
    Patch->>Patch: PatchReview
    Patch->>Patch: PatchApplication local
    Patch->>Git: LocalCheckRun + GitDelivery local
    Git->>Remote: RemotePullRequest prepare
    Remote->>Provider: Validate remote read-only
    Provider-->>Remote: Remote snapshot
    Remote->>Provider: Controlled push
    Provider-->>Remote: Remote branch/commit
    Remote->>Provider: Create PR
    Provider-->>Remote: PR URL/status
    Remote->>Provider: Refresh PR status/reviews/checks
    Provider-->>Remote: Status snapshot
    Remote->>Provider: Governed merge
    Provider-->>Remote: Merge result
    Remote-->>UI: Guided Delivery Flow atualizado
    UI-->>User: Mostra estado, blockers e próximo passo
```

---

## 6. Onde o usuário ainda pode se perder

Mesmo com muitas camadas implementadas, o usuário ainda pode se perder em alguns pontos:

1. **Entrada da tarefa**: se a UI não guiar briefing/escopo/arquivos, o usuário pode não saber como escrever uma task boa.
2. **Ações disponíveis**: várias ações existem no backend, mas a UI precisa deixar claro quando cada uma aparece.
3. **Credencial GitHub**: uso real de remoto depende de env vars/configuração segura.
4. **Falhas remotas**: push/PR/merge podem gerar estados incertos que exigem reconciliação manual.
5. **Provider runtime agent**: existe alpha, mas não deve ser confundido com agente LLM livre para programar tudo sozinho.
6. **Deploy**: não existe. O fluxo termina em merge governado, não em produção.

---

## 7. O que falta para virar um caminho de produto mais claro

Para o caso de uso “desenvolver uma feature” ficar realmente compreensível, as próximas melhorias de produto deveriam focar em:

### 7.1 Entrada guiada da task

- template de feature;
- campos de critérios de aceite;
- paths/módulos impactados;
- riscos;
- definição de pronto;
- relação com arquivos selecionados, se houver file browser.

### 7.2 Guided Delivery Flow como fonte principal

A UI deveria sempre responder:

```text
Onde estou?
Qual foi a última etapa concluída?
Qual é o próximo passo seguro?
Por que não posso avançar?
Quais artifacts/logs provam o estado atual?
```

### 7.3 Ações com confirmação contextual

Para ações críticas, a UI deve pedir confirmação específica com:

- branch;
- commit;
- PR;
- target;
- método;
- impacto.

### 7.4 Documentação por jornada

Além dos contratos técnicos, criar docs por jornada:

- `FEATURE_DEVELOPMENT_FLOW_CURRENT_STATE.md`;
- `REMOTE_PR_DELIVERY_USER_FLOW.md`;
- `MERGE_GOVERNANCE_USER_FLOW.md`;
- `WHAT_IS_NOT_IMPLEMENTED.md`.

---

## 8. Conclusão

O ForgeDesk hoje já tem um caminho técnico robusto para desenvolver uma feature de forma governada até PR/merge remoto controlado. O que ainda falta não é apenas “mais backend”; falta tornar esse caminho evidente como experiência de produto.

O caso padrão de desenvolvimento de feature deve ser usado como bússola:

```text
Task clara
  -> contexto governado
  -> execução auditável
  -> proposta de patch
  -> revisão
  -> aplicação local
  -> checks
  -> commit
  -> push
  -> PR
  -> status/review sync
  -> merge governado
  -> deploy futuro bloqueado
```

Sempre que uma etapa futura for adicionada, ela deve responder:

- qual parte da jornada de feature ela melhora;
- que risco novo ela introduz;
- qual blocker ela remove;
- se ela torna o produto mais utilizável ou apenas mais complexo.
