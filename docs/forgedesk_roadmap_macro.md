# ForgeDesk — Roadmap Macro da Plataforma

> Documento estratégico/técnico de evolução da plataforma.
>
> Este roadmap descreve uma trajetória macro, não um plano fechado de implementação. Ele partiu do estado consolidado do ForgeDesk como **Control Plane / Task Core** e projeta os grandes horizontes necessários para transformar a plataforma em uma futura **Fábrica de Software Multiagente / Agentic Software Factory**.
>
> O documento diferencia fatos atuais, visão futura, dependências técnicas e trade-offs. Ele não define tickets, não autoriza runtime e não substitui auditorias ou contratos técnicos específicos.
>
> Atualizacao de estado: o estado implementado mais recente esta em `docs/CURRENT_STATE.md` e `docs/EXECUTION_PLANE_CONTRACT.md`. Hoje ja existe Runtime Alpha restrito, PatchProposal/PatchApplication, coordenacao sequencial minima e GitDelivery local; shell livre, push, PR remoto, merge, deploy, provider runtime e multiagente distribuido continuam fora.

---

## 1. Visão da Plataforma

### 1.1 O que o ForgeDesk é hoje

Hoje, o ForgeDesk é principalmente um **Control Plane local-first para tarefas de desenvolvimento de software**, com Runtime Alpha restrito e delivery local controlado.

Ele organiza uma task antes de qualquer execução real, consolidando:

- briefing;
- decomposição em blocos;
- estratégia/plano de execução;
- gates e decisões;
- estado vigente de gates;
- contexto consolidado da task;
- readiness flags;
- policy preview;
- approval preview;
- dry-run planner;
- checklist pré-execução;
- intenção persistida de execução;
- staleness/effective stale;
- trilha auditável básica.

Isso significa que o ForgeDesk atual ainda não é uma fábrica multiagente operacional ampla. Ele possui Runtime Alpha `read_only` com `diagnostic_agent`, attempts/results/logs/artifacts, proposta e aplicacao controlada de patch, coordenacao sequencial minima e GitDelivery local. Ele ainda nao possui shell livre, push/PR remoto, merge, deploy, provider runtime externo, fila, worker, scheduler ou multiagente distribuido.

O valor atual está em criar uma base governada para responder perguntas como:

- Qual é o contexto vigente da task?
- Quais gates foram aprovados, bloqueados ou substituídos?
- O plano ainda está alinhado ao briefing?
- O contexto mudou depois da intenção registrada?
- A operação proposta seria permitida pela política?
- O sistema está apenas planejando ou já executando?

### 1.2 O que o ForgeDesk pretende se tornar

A visão de longo prazo é uma **Fábrica de Software Multiagente governada**, onde agentes especializados possam participar do desenvolvimento de software de forma rastreável e controlada.

Exemplos de papéis futuros:

- coordenador/orquestrador;
- arquiteto;
- backend engineer;
- frontend engineer;
- database engineer;
- QA/test engineer;
- DevOps/infra;
- reviewer;
- release/delivery assistant.

O objetivo não é apenas “chamar um LLM para escrever código”. O objetivo é criar uma plataforma onde agentes possam trabalhar com:

- contexto compartilhado;
- fronteiras de decisão;
- source of truth explícito;
- histórico preservado;
- políticas de permissão;
- execução controlada;
- revisão humana quando necessário;
- evidências de execução;
- coordenação entre papéis;
- prevenção de conflitos;
- integração futura com Git, testes, PRs e deploy.

### 1.3 Control Plane vs Runtime Plane

Uma distinção central do ForgeDesk é a separação entre **Control Plane** e **Runtime Plane**.

O **Control Plane** responde:

- o que a task é;
- qual contexto está vigente;
- quais decisões foram tomadas;
- quais gates estão atuais;
- qual plano existe;
- qual política se aplicaria;
- qual intenção foi registrada;
- se o contexto ficou stale;
- se algo está pronto para avançar.

O **Runtime Plane** responderá futuramente:

- qual agente foi executado;
- quais ferramentas foram chamadas;
- quais comandos rodaram;
- quais arquivos foram lidos/escritos;
- quais logs foram gerados;
- quais artefatos foram produzidos;
- quais testes passaram/falharam;
- qual resultado foi obtido;
- como reverter ou revisar a operação.

O ForgeDesk atual está fortemente no Control Plane. O próximo salto de valor da plataforma é criar o menor Runtime Plane possível, sem abandonar as garantias já construídas.

### 1.4 Governança vs execução

Governança sem execução pode virar burocracia. Execução sem governança pode virar risco.

O ForgeDesk precisa equilibrar os dois lados:

- Governança demais, cedo demais: cria contratos, estados e documentos que não entregam valor operacional.
- Execução cedo demais: permite que agentes atuem com contexto velho, sem política real, sem evidência e sem rollback.

A tese da plataforma é que **agentes só são realmente úteis em projetos de software quando conseguem agir dentro de um sistema que mantém contexto, controle, histórico e responsabilidade**.

---

## 2. Estado Atual Consolidado

### 2.1 O que já existe

O estado atual consolidado do ForgeDesk inclui uma base robusta de Task Core / Control Plane.

Capacidades já estabelecidas:

- criação e gestão de projetos e tasks;
- lifecycle limitado de task;
- briefing e validação de briefing;
- decomposição em task blocks;
- execution plan/strategy;
- gates e gate state;
- task events;
- idempotency records;
- TaskContext consolidado;
- readiness e execution readiness informativos;
- permission preview;
- execution approval preview;
- dry-run planner read-only;
- pre-execution checklist;
- execution intent persistence;
- staleness/effective stale;
- health/diagnostics;
- registry read-only de providers/agent roles;
- frontend mínimo centrado em Task Core.

### 2.2 O que está sólido

As partes mais consolidadas são aquelas ligadas ao Control Plane:

- **TaskContext como read model**: reúne informações relevantes para avaliação, UI e futuras decisões.
- **GateDecision/GateState**: separa histórico de decisão e estado vigente.
- **Readiness flags**: informam prontidão sem fingir autorização operacional.
- **Permission preview**: classifica permissões hipotéticas sem executar.
- **Execution approval preview**: avalia elegibilidade para planejamento, não autorização para execução.
- **Dry-run planner**: constrói plano não-runtime com `calls_runtime = false`.
- **Checklist pré-execução**: valida condições antes de qualquer runtime futuro.
- **Execution Intent Persistence**: registra intenção/auditoria sem executar.
- **Staleness/effective_stale**: impede que contexto antigo pareça atual.

Essas capacidades criam a fundação para uma execução futura mais segura.

### 2.3 O que é preview/read-only

As seguintes capacidades ainda são avaliativas ou read-only:

- permission preview;
- execution approval preview;
- dry-run planner;
- pre-execution checklist;
- registry de providers/agent roles;
- diagnostics de runtime desabilitado;
- execution intent persistence.

Essas partes não executam agentes, não chamam ferramentas reais, não aplicam patches, não rodam shell e não operam Git.

### 2.4 O que ainda não existe

Ainda não existe:

- runtime executor;
- agent runtime;
- sandbox engine real;
- tool runner;
- shell runner controlado;
- Git operational layer;
- ExecutionAttempt;
- ExecutionResult;
- ExecutionArtifact;
- ToolCall/ToolResult persistidos;
- patch application;
- review workflow operacional;
- branch/commit/PR automation;
- queue;
- worker;
- scheduler;
- deploy pipeline;
- multiagent coordination engine;
- conflict resolution engine;
- RBAC/auth multiusuário.

Essas ausências são importantes porque definem a fronteira atual: o ForgeDesk ainda prepara e registra intenção, mas não realiza execução operacional.

### 2.5 Anti-runtime guarantees atuais

O estado atual protege explicitamente contra a introdução acidental de runtime:

- não há endpoint `/execute`, `/run` ou `/dispatch`;
- não há `ExecutionAttempt`/`ExecutionResult` operacional;
- não há status de task como `executing`, `running` ou `queued`;
- não há shell runner;
- não há Git operacional;
- não há agentes reais;
- não há queue/worker/scheduler;
- responses de execution intent expõem flags anti-runtime como `calls_runtime=false`.

Essas garantias foram úteis até aqui, mas no futuro precisarão evoluir: quando runtime for introduzido, a pergunta deixará de ser “como impedir qualquer execução?” e passará a ser “como permitir a menor execução segura possível?”.

---

## 3. Princípios Arquiteturais

Os princípios abaixo emergem do estado atual do ForgeDesk e da visão declarada da plataforma.

### 3.1 Context before action

Nenhuma ação futura deve acontecer sem contexto explícito.

O TaskContext existe porque agentes não devem operar apenas com uma instrução solta. Eles precisam saber:

- briefing vigente;
- blocos da task;
- plano de execução;
- gates atuais;
- decisões anteriores;
- riscos;
- readiness;
- permissões relevantes;
- se o contexto ficou stale.

### 3.2 Planning is not runtime

Planejar não é executar.

O ForgeDesk separa:

- plano;
- dry-run;
- approval preview;
- intenção persistida;
- operação planejada;
- execução real futura.

Essa separação evita que um resultado de planejamento seja tratado indevidamente como autorização para agir.

### 3.3 Approval is not execution

Um approval atual significa, no máximo, elegibilidade para planejamento ou avanço de controle.

Mesmo quando há `approved_for_planning`, isso não significa:

- executar shell;
- alterar arquivos;
- aplicar patch;
- operar Git;
- chamar agente runtime;
- abrir PR;
- fazer deploy.

No futuro, uma autorização operacional real precisará ser distinta, explícita e provavelmente vinculada a runtime, sandbox e policy enforcement.

### 3.4 Stale context invalidates execution

Se o contexto mudou, uma aprovação ou intenção anterior não deve continuar sendo tratada como atual.

O conceito de `effective_stale` é central: mesmo que uma linha persistida diga `current`, o sistema deve conseguir recomputar o hash do contexto atual e detectar divergência.

Esse princípio será ainda mais importante quando agentes começarem a executar.

### 3.5 Auditability first

A plataforma deve preservar rastreabilidade antes de permitir autonomia.

Cada ação futura precisa responder:

- quem ou qual agente iniciou;
- com qual contexto;
- com qual policy;
- com qual approval;
- em qual ambiente;
- quais ferramentas usou;
- quais outputs gerou;
- o que mudou;
- como revisar;
- como reverter.

### 3.6 Runtime capability must be incremental and constrained

Runtime não deve entrar como uma capacidade ampla de uma vez.

A introdução saudável deve ser incremental:

1. agente único;
2. sandbox;
3. leitura controlada;
4. logs/artifacts;
5. comandos allowlisted;
6. escrita isolada;
7. aplicação revisada;
8. Git controlado;
9. multiagente;
10. delivery.

### 3.7 Agents should not bypass governance

Agentes futuros não devem acessar diretamente ferramentas críticas sem passar por:

- TaskContext;
- policy;
- approval scope;
- staleness check;
- sandbox constraints;
- logs;
- artifacts;
- review.

O agente deve ser um participante do sistema, não um bypass do sistema.

### 3.8 Multiagent coordination requires shared source of truth

Vários agentes trabalhando juntos exigem uma fonte comum de estado.

Sem isso, surgem problemas como:

- agentes duplicando trabalho;
- decisões incompatíveis;
- alterações concorrentes no mesmo arquivo;
- reviewer avaliando contexto antigo;
- orquestrador sem visibilidade;
- perda de causalidade entre decisão e mudança.

O Control Plane atual é a primeira forma dessa fonte de verdade.

---

## 4. Macro-Horizontes da Plataforma

Os horizontes abaixo não são milestones fechados. Eles descrevem grandes regiões de evolução da plataforma. A ordem é lógica, mas não precisa ser rígida em todos os detalhes.

---

### Horizonte A — Control Plane Confiável

#### Objetivo

Consolidar o ForgeDesk como um Control Plane confiável para tasks, contexto, gates, policy preview, approval preview, dry-run, checklist e intenção auditável.

Esse horizonte representa o que o projeto construiu até agora. Ele deve servir como linha de corte para evitar expansão infinita de governança abstrata.

#### Capacidades entregues

- Task lifecycle;
- briefing;
- task blocks;
- execution plan;
- gates;
- GateDecision/GateState;
- TaskContext;
- readiness flags;
- permission preview;
- execution approval preview;
- dry-run read-only;
- pre-execution checklist;
- execution intent persistence;
- staleness/effective_stale;
- diagnostics anti-runtime;
- testes de contrato.

#### Principais entidades/serviços

- `Task`;
- `Briefing`;
- `TaskBlock`;
- `TaskExecutionPlan`;
- `GateDecision`;
- `GateState`;
- `TaskContextService`;
- `PermissionPolicyService`;
- `ExecutionApprovalPolicyService`;
- `DryRunExecutionPlannerService`;
- `PreExecutionReviewChecklistService`;
- `ExecutionApprovalRecord`;
- `ExecutionRequest`;
- `ExecutionOperation`;
- `ExecutionIntentService`.

#### Explicitamente fora

- agentes reais;
- runtime executor;
- shell runner;
- Git operacional;
- ExecutionAttempt/ExecutionResult;
- patch application;
- PR automation;
- queue/worker/scheduler;
- deploy.

#### Riscos

O maior risco é **governance theater**: continuar criando contratos e estados sem aproximar o sistema de agentes executando trabalho verificável.

Outros riscos:

- excesso de abstração;
- UI pouco útil;
- complexidade sem valor operacional;
- documentos divergindo do código;
- falsa sensação de progresso por aumento de cobertura contratual.

#### Trade-offs

A governança atual reduz risco futuro, mas tem custo. O retorno dessa estrutura só aparece quando agentes reais começarem a operar sob essas regras.

#### Critério de saída

O projeto deve reconhecer que o Control Plane mínimo já existe e que a próxima evolução relevante precisa conectar essa base a execução controlada.

#### Como prepara o próximo horizonte

O Control Plane fornece o contexto, policy, approval, dry-run, checklist, staleness e intenção necessários para que o primeiro agente real opere sem nascer como um processo solto e sem trilha.

---

### Horizonte B — Primeiro Agente Real Controlado

#### Objetivo

Criar o menor agente real possível, capaz de receber uma task e produzir um resultado auditável em ambiente isolado.

Esse horizonte é o primeiro teste prático da plataforma: o ForgeDesk deixa de apenas preparar e passa a observar um agente fazendo trabalho real, ainda sem tocar o projeto principal.

#### Capacidades entregues

- definição mínima de um agente real;
- execução de uma única task por um único agente;
- uso de TaskContext como input;
- sandbox/workspace temporário;
- output estruturado;
- logs básicos;
- artifact simples;
- ligação com `ExecutionRequest`/`ExecutionOperation`;
- resultado auditável;
- nenhuma alteração direta no working tree real.

O primeiro agente não precisa ser sofisticado. Ele pode começar como:

- agente de análise técnica;
- agente de revisão;
- agente de geração de patch proposto;
- agente de diagnóstico;
- agente de planejamento operacional mais concreto.

O ponto central é provar o fluxo:

```text
TaskContext → agente → resultado estruturado → auditoria
```

#### Principais entidades/serviços prováveis

- `AgentDefinition`;
- `AgentRun` ou `AgentInvocation`;
- `AgentOutput`;
- `ExecutionAttempt` inicial;
- `ExecutionResult` inicial;
- `ExecutionArtifact`;
- `SandboxWorkspace`;
- `AgentRuntimeService` ou `ExecutionRuntimeService`.

#### Explicitamente fora

- Git operacional;
- commit;
- push;
- PR;
- multiagente;
- alteração no projeto principal;
- shell amplo;
- comandos destrutivos;
- deploy;
- scheduler/worker robusto.

#### Riscos

- o agente virar um bypass do Control Plane;
- output do agente ser confundido com entrega aprovada;
- logs insuficientes;
- sandbox fraco;
- modelo de agente genérico demais cedo demais;
- tentar criar “todos os agentes” antes de provar um.

#### Trade-offs

Um agente pequeno entrega menos funcionalidade imediata, mas reduz risco. Um sistema genérico de agentes entrega flexibilidade aparente, mas pode aumentar abstração antes de haver aprendizado prático.

#### Critério de saída

Um agente consegue receber uma task/contexto aprovado para planejamento, operar em ambiente isolado e produzir resultado auditável sem alterar o projeto real.

#### Como prepara o próximo horizonte

Esse horizonte mostra quais informações, logs, artefatos e controles o Runtime Plane realmente precisa. Em vez de desenhar runtime no abstrato, o projeto aprende com o primeiro fluxo vivo.

---

### Horizonte C — Runtime Plane Controlado

#### Objetivo

Introduzir execução controlada de ferramentas, com policy enforcement real, sandbox, logs e resultados persistidos.

Este é o ponto em que o ForgeDesk começa a ter Runtime Plane de fato.

#### Capacidades entregues

- `ExecutionAttempt` persistido;
- `ExecutionResult` persistido;
- tool execution controlada;
- sandbox real;
- logs estruturados;
- artifacts referenciáveis;
- comandos allowlisted;
- file read controlado;
- file write apenas em workspace isolado;
- limites de tempo e tamanho;
- captura de stdout/stderr quando aplicável;
- registro de erro;
- policy enforcement real, não só preview;
- resultado revisável.

#### Principais entidades/serviços prováveis

- `ExecutionAttempt`;
- `ExecutionResult`;
- `ToolCall`;
- `ToolResult`;
- `ToolInvocationLog`;
- `ExecutionArtifact`;
- `SandboxSession`;
- `SandboxCommandRunner`;
- `ToolPolicyEnforcer`;
- `RuntimePolicyService`;
- `ExecutionLogRef`.

#### Explicitamente fora

- Git operacional externo;
- PR automático;
- deploy;
- multiagente concorrente;
- edição direta no working tree real;
- autonomia irrestrita;
- scheduler distribuído;
- execução remota complexa.

#### Riscos

- policy preview divergir do enforcement real;
- shell virar superfície ampla demais;
- isolamento insuficiente;
- logs capturarem dados sensíveis;
- runtime produzir artifacts difíceis de revisar;
- rollback ser apenas documental;
- comandos allowlisted crescerem rápido demais.

#### Trade-offs

Runtime controlado começa limitado e pode parecer lento. Porém, ele cria a base para execução confiável. Runtime amplo cedo demais traria utilidade aparente, mas poderia quebrar a proposta central de governança.

#### Critério de saída

Um agente consegue executar ferramentas limitadas em sandbox, registrar tentativa/resultado/logs/artifacts e produzir evidência suficiente para revisão.

#### Como prepara o próximo horizonte

Com attempt/result/logs/artifacts confiáveis, passa a ser possível considerar alterações controladas e revisão humana sobre outputs concretos.

---

### Horizonte D — Aplicação Controlada de Mudanças

#### Objetivo

Permitir que mudanças produzidas em sandbox sejam propostas, revisadas e eventualmente aplicadas ao projeto real de forma controlada.

Esse horizonte transforma outputs de agente em alterações candidatas, sem ainda assumir entrega automática.

#### Capacidades entregues

- proposta de patch;
- diff revisável;
- workspace isolation;
- validação antes de aplicar;
- aprovação explícita para aplicação;
- bloqueio se contexto estiver stale;
- aplicação controlada ao working tree;
- testes antes/depois;
- evidência de aplicação;
- rollback básico;
- vínculo entre patch, task, context hash, attempt e result.

#### Principais entidades/serviços prováveis

- `PatchProposal`;
- `PatchReview`;
- `ApplyChangeRequest`;
- `ApplyAttempt`;
- `ValidationRun`;
- `ReviewDecision`;
- `WorkingTreeGuard`;
- `RollbackPlan`;
- `ChangeArtifact`.

#### Explicitamente fora

- commit automático;
- push;
- PR automático;
- deploy;
- multiagente concorrente;
- merge complexo;
- autonomia total.

#### Riscos

- aplicar patch stale;
- testes insuficientes;
- revisão humana superficial;
- diffs grandes demais;
- rollback incompleto;
- alterações no working tree ficarem fora do modelo de auditoria;
- confundir “patch aplicado” com “feature aceita”.

#### Trade-offs

Aplicação controlada aumenta utilidade do ForgeDesk, mas também aumenta risco. Por isso deve depender de sandbox, attempts/results, artifacts e staleness confiáveis.

#### Critério de saída

Uma alteração gerada por agente pode ser revisada, aplicada ao projeto real e validada sem perder rastreabilidade.

#### Como prepara o próximo horizonte

Com patch proposal, review e aplicação controlada, o sistema passa a ter unidades de trabalho que podem ser divididas, revisadas e coordenadas por múltiplos agentes.

---

### Horizonte E — Coordenação Multiagente

#### Objetivo

Permitir que múltiplos agentes especializados trabalhem de forma coordenada, inicialmente em sequência ou com concorrência muito limitada.

O objetivo não é apenas “ter vários agentes”, mas evitar que agentes criem decisões incompatíveis ou sobrescrevam o trabalho uns dos outros.

#### Capacidades entregues

- papéis de agente reais;
- atribuição de blocos por especialidade;
- ownership por task block, path, módulo ou capability;
- coordinator agent;
- reviewer agent;
- outputs separados por agente;
- dependências entre outputs;
- decision lineage;
- conflict detection;
- revisão cruzada;
- integração controlada de resultados.

#### Principais entidades/serviços prováveis

- `AgentRole`;
- `AgentAssignment`;
- `TaskBlockOwnership`;
- `CoordinationPlan`;
- `AgentOutput`;
- `ReviewFinding`;
- `ConflictRecord`;
- `DependencyGraph`;
- `DecisionRecord`;
- `CoordinationService`;
- `AgentSupervisor`.

#### Explicitamente fora

- autonomia irrestrita;
- concorrência total sem locks;
- merge automático complexo;
- deploy automático;
- agentes alterando os mesmos arquivos sem policy;
- scheduler distribuído amplo.

#### Riscos

- orquestrador virar gargalo;
- agentes duplicarem trabalho;
- conflitos difíceis de resolver;
- excesso de mensagens sem decisão;
- reviewer sem autoridade clara;
- source of truth insuficiente;
- custos de execução crescerem rápido;
- coordenação virar mais complexa que a própria task.

#### Trade-offs

Multiagente pode aumentar qualidade e paralelismo, mas também aumenta complexidade. A plataforma só deve avançar para multiagente quando um agente único, runtime controlado e aplicação de mudanças estiverem minimamente provados.

#### Critério de saída

Dois ou mais agentes conseguem trabalhar sobre partes de uma task com ownership, revisão e integração controlada, sem perder contexto ou sobrescrever decisões.

#### Como prepara o próximo horizonte

Coordenação multiagente cria a base para workflows de entrega mais próximos de software real: branch, PR, testes, revisão e release.

---

### Horizonte F — Entrega Operacional Completa

#### Objetivo

Conectar a execução governada do ForgeDesk ao fluxo real de entrega de software: Git, branches, commits, PRs, testes, review workflows e possivelmente CI/CD.

Esse horizonte transforma a plataforma em uma fábrica de software operacional, não apenas um assistente de planejamento ou execução local.

#### Capacidades entregues

- Git operational layer;
- branch management;
- commit controlado;
- PR creation;
- test execution;
- review workflows;
- status checks;
- release readiness;
- rollback robusto;
- evidência de entrega;
- integração possível com CI/CD;
- auditoria fim-a-fim da task até o PR.

#### Principais entidades/serviços prováveis

- `GitOperation`;
- `BranchRecord`;
- `CommitRecord`;
- `PullRequestRecord`;
- `ReviewWorkflow`;
- `CIValidationRun`;
- `ReleaseReadiness`;
- `DeliveryRecord`;
- `RollbackExecution`;
- `GitPolicyService`.

#### Explicitamente fora

Nada aqui deve implicar deploy autônomo irrestrito. Mesmo em entrega completa, a plataforma pode manter fronteiras humanas para ambientes sensíveis.

#### Riscos

- Git virar mecanismo de execução em vez de evidência/delivery;
- PR automático sem revisão real;
- rollback complexo;
- divergência entre estado do ForgeDesk e estado do repositório;
- permissões de Git mal modeladas;
- CI/CD trazendo efeitos destrutivos indiretos;
- falsa sensação de autonomia segura.

#### Trade-offs

Git/PR entregam valor visível, mas trazem risco operacional. Esse horizonte deve ser consequência de runtime, review e policy enforcement, não substituto deles.

#### Critério de saída

O ForgeDesk consegue transformar uma task validada em uma mudança versionada, testada, revisável e rastreável.

#### Como prepara horizontes posteriores

A partir daqui, a plataforma pode evoluir para:

- execução distribuída;
- times multiusuário;
- políticas por organização;
- integrações com issue trackers;
- deploy governance;
- métricas de produtividade/qualidade;
- agent performance evaluation.

---

## 5. Runtime vs Governance

### 5.1 O que realmente exige governança antes

Algumas garantias são necessárias antes de runtime:

- contexto atual da task;
- identificação do briefing/plano usados;
- staleness detection;
- policy preview/enforcement;
- escopo da ação;
- registro de intenção;
- logs/artifacts;
- distinção entre planejamento e execução;
- bloqueio de ações fora de escopo;
- rollback ou pelo menos reversibilidade conceitual.

Sem essas garantias, um agente pode executar com base em contexto antigo, sem saber quem aprovou, qual plano seguiu ou como revisar o resultado.

### 5.2 O que pode ser simplificado

Algumas coisas não precisam nascer completas:

- RBAC multiusuário pode esperar enquanto o produto for local/single-user.
- Scheduler distribuído pode esperar até haver jobs assíncronos reais.
- Multiagente pode esperar até um agente único funcionar.
- Git operacional pode esperar até patch/review/sandbox estarem maduros.
- Deploy pode esperar até PR/testes/rollback estarem confiáveis.
- Policy model pode começar allowlist-based antes de virar sistema complexo de permissões.

### 5.3 O que seria excesso de burocracia

Exemplos de excesso nesta fase:

- criar muitos papéis de agente antes de haver agent runtime;
- criar workflows multiusuário antes de uso multiusuário;
- criar scheduler antes de existir tentativa assíncrona;
- expandir docs de execução sem implementar sandbox;
- criar estados de task para runtime sem runtime;
- detalhar Git sem permitir sequer patch controlado;
- tratar approval preview como se fosse autorização real.

### 5.4 Garantias mínimas antes do primeiro runtime

Antes do menor Runtime Plane, as garantias mínimas devem ser:

- task/contexto identificável;
- request/operation persistidos;
- staleness check;
- approval scope claro;
- policy decision disponível;
- ambiente isolado;
- logs capturáveis;
- resultado persistível;
- nenhuma alteração direta no projeto real por padrão.

### 5.5 Riscos de runtime cedo demais

Se runtime vier cedo demais, o ForgeDesk corre risco de virar:

- wrapper de LLM com shell;
- executor de comandos sem contexto;
- sistema que aplica patch sem revisão;
- ferramenta que perde histórico;
- plataforma onde agentes conflitam;
- sistema difícil de auditar;
- automação perigosa com aparência governada.

---

## 6. O Problema Central do ForgeDesk

### 6.1 Por que vários agentes trabalhando juntos é difícil

Software não é apenas produção de arquivos. Software envolve decisões interdependentes.

Vários agentes podem entrar em conflito por:

- alterar o mesmo arquivo;
- assumir arquiteturas diferentes;
- duplicar componentes;
- criar APIs incompatíveis;
- usar convenções diferentes;
- ignorar constraints de banco;
- passar testes locais mas quebrar integração;
- revisar contexto antigo;
- tomar decisões sem saber de decisões anteriores.

Sem coordenação, multiagente pode gerar mais retrabalho do que produtividade.

### 6.2 Por que contexto compartilhado importa

Agentes precisam operar sobre a mesma verdade.

Contexto compartilhado evita:

- perda de briefing;
- divergência entre plano e implementação;
- execução com gates obsoletos;
- decisões sem origem;
- mudanças sem rastreabilidade;
- reviewer avaliando algo diferente do que o executor viu.

O TaskContext atual é o primeiro passo para essa fonte compartilhada.

### 6.3 Por que execution lineage importa

Execution lineage responde à cadeia:

```text
task → contexto → intenção → operação → tentativa → ferramenta → resultado → artefato → revisão → entrega
```

Sem lineage, é difícil saber:

- por que algo mudou;
- quem decidiu;
- com qual contexto;
- qual agente atuou;
- qual comando rodou;
- quais testes foram executados;
- qual resultado foi aceito;
- qual parte pode ser revertida.

### 6.4 Por que approval, intenção e staleness existem

Esses conceitos existem para impedir uma falha comum em sistemas agentic:

> O agente age porque algo parecia aprovado, mas ninguém sabe se o contexto ainda era válido.

- Approval atual indica elegibilidade ou readiness, não execução.
- Intenção persistida registra vontade/auditoria, não runtime.
- Staleness mostra que o contexto mudou e que uma decisão anterior não deve ser usada cegamente.

### 6.5 Problemas que a plataforma tenta evitar

O ForgeDesk tenta evitar:

- execução sem contexto;
- execução com contexto stale;
- agentes conflitantes;
- alterações não rastreáveis;
- decisões invisíveis;
- aprovação implícita;
- shell/Git sem fronteira;
- patch aplicado sem revisão;
- multiagente sem ownership;
- automação que parece segura mas não é auditável.

---

## 7. Capacidades Ainda Ausentes

### 7.1 Ausentes por escolha de escopo atual

- runtime executor;
- shell runner;
- Git operacional;
- agents reais;
- queue;
- worker;
- scheduler;
- ExecutionAttempt;
- ExecutionResult;
- endpoint `/execute`;
- endpoint `/run`;
- endpoint `/dispatch`;
- `Task.status` operacional como `running` ou `queued`.

Essas ausências foram deliberadas para manter o Control Plane seguro durante a construção dos contratos.

### 7.2 Ausentes porque ainda não chegou a hora

- multiagent coordination engine;
- reviewer/coordinator real;
- patch application;
- PR workflow;
- branch management;
- CI/CD integration;
- distributed execution;
- retry/recovery model;
- advanced artifact storage;
- review workflow robusto.

Essas capacidades dependem de Runtime Plane e agentes básicos funcionando primeiro.

### 7.3 Ausentes porque dependem de decisões futuras

- modelo de sandbox;
- local runtime vs distributed runtime;
- central orchestration vs decentralized agents;
- RBAC/auth;
- secret handling;
- retention policy de logs/artifacts;
- autoridade de revisão;
- policy model operacional;
- strategy de integração Git;
- memory/context strategy;
- human-in-the-loop boundaries.

Essas decisões terão impacto arquitetural alto e não devem ser tomadas apenas por conveniência de curto prazo.

---

## 8. Riscos Estratégicos

### 8.1 Governance theater

O risco mais imediato é continuar expandindo governança sem conectar a plataforma a execução real.

Sinais de governance theater:

- mais contratos sem runtime;
- mais estados sem agente;
- mais docs sem fluxo vivo;
- mais previews sem enforcement;
- mais readiness sem resultado operacional.

A resposta não é remover governança. É fazer a governança pagar seu custo conectando-a ao primeiro agente real controlado.

### 8.2 Excesso de abstração cedo demais

Modelar todos os agentes, papéis, permissões e fluxos antes de provar um agente único pode gerar arquitetura artificial.

A plataforma deve aprender com um fluxo real antes de generalizar.

### 8.3 Runtime perigoso cedo demais

O risco oposto é abrir shell/Git/tool execution amplo sem sandbox, logs, artifacts e staleness.

Isso destruiria a diferença entre ForgeDesk e um wrapper de LLM com acesso a ferramentas.

### 8.4 Acoplamento excessivo

Se runtime, Git, agents e Task Core forem acoplados cedo demais, o sistema ficará difícil de evoluir.

A separação Control Plane / Runtime Plane deve continuar explícita.

### 8.5 Multiagente sem source of truth

Multiagente sem estado compartilhado pode gerar:

- conflito;
- duplicidade;
- decisões invisíveis;
- perda de ownership;
- revisão inconsistente;
- outputs incompatíveis.

### 8.6 Agente executando com contexto stale

Esse é um risco central. Um agente pode produzir output tecnicamente bom, mas inválido porque o briefing, plano ou gate mudou.

Por isso, staleness precisa continuar sendo tratado como bloqueio forte para runtime/aplicação.

### 8.7 Complexidade operacional

Runtime traz novos custos:

- isolamento;
- logs;
- artifacts;
- permissões;
- timeouts;
- limpeza de workspace;
- armazenamento;
- falhas parciais;
- retries;
- diagnósticos;
- segurança.

### 8.8 Dificuldade de rollback

Rollback é simples em contrato e difícil na prática.

O sistema precisará distinguir:

- rollback de arquivo em sandbox;
- rollback de patch aplicado;
- rollback de commit;
- rollback de PR;
- rollback de deploy.

### 8.9 Falsa sensação de autonomia

Um sistema pode parecer autônomo porque executa ações, mas ainda depender de revisão humana para qualidade e segurança.

O roadmap deve evitar vender autonomia antes de existir evidência de confiabilidade.

---

## 9. Possíveis Decisões Futuras

Esta seção não decide caminhos. Ela apenas mapeia perguntas técnicas importantes.

### 9.1 Orquestração central vs agentes descentralizados

Pergunta:

> O ForgeDesk terá um coordinator central que decide tudo, ou agentes terão autonomia local dentro de políticas?

Trade-off:

- centralização melhora controle e auditabilidade;
- descentralização pode aumentar flexibilidade e paralelismo.

### 9.2 Runtime local vs distribuído

Pergunta:

> O runtime deve começar apenas local ou já nascer preparado para execução remota?

Trade-off:

- local é mais simples e alinhado ao produto atual;
- distribuído exige auth, secrets, filas, workers, observabilidade e isolamento mais fortes.

### 9.3 Modelo de sandbox

Pergunta:

> Sandbox será diretório temporário, container, VM, worktree isolada ou outra estratégia?

Trade-off:

- diretório temporário é simples;
- container/VM aumenta isolamento;
- worktree ajuda com Git futuro, mas aproxima cedo demais de operação real.

### 9.4 Estratégia de Git

Pergunta:

> Git será evidência, delivery, mecanismo de aplicação ou tudo isso?

Trade-off:

- Git como delivery/review é natural;
- Git como runtime cedo demais pode confundir execução com entrega.

### 9.5 Autoridade de revisão

Pergunta:

> Quem pode aprovar aplicação de mudanças: humano, reviewer agent, policy automática ou combinação?

Trade-off:

- humano reduz risco;
- reviewer agent aumenta automação;
- policy automática exige confiança e observabilidade fortes.

### 9.6 Policy model operacional

Pergunta:

> A policy real será allowlist simples, matriz de permissões, capabilities por agente, ou regras contextuais?

Trade-off:

- allowlist é simples e auditável;
- regras contextuais são poderosas, mas mais difíceis de explicar.

### 9.7 RBAC/Auth

Pergunta:

> Quando o produto deixa de ser local/single-user e precisa de usuários, roles e permissões humanas?

Trade-off:

- adiar reduz complexidade;
- introduzir tarde demais pode exigir migrações difíceis.

### 9.8 Artifact storage

Pergunta:

> Logs e artifacts devem ser armazenados no banco, filesystem, object storage ou modelo híbrido?

Trade-off:

- banco facilita transação e consulta;
- filesystem/object storage escala melhor para arquivos grandes.

### 9.9 Memory/context strategy

Pergunta:

> Como agentes lembrarão decisões sem criar memória paralela divergente do TaskContext?

Trade-off:

- memória livre ajuda agentes;
- memória não governada cria risco de source of truth paralelo.

### 9.10 Retry/recovery model

Pergunta:

> Como lidar com tentativa falha, retry parcial e recuperação?

Trade-off:

- retry automático aumenta robustez;
- retry sem controle pode repetir ações perigosas.

### 9.11 Human-in-the-loop boundaries

Pergunta:

> Quais ações sempre exigem humano?

Possíveis candidatos:

- aplicar patch no projeto real;
- operar Git remoto;
- abrir PR;
- fazer deploy;
- acessar secrets;
- resolver conflito multiagente;
- aceitar risco alto.

---

## 10. Mapa Final da Evolução

### 10.1 Onde o projeto está hoje

O ForgeDesk está em um ponto de transição.

Ele já possui uma base considerável de Control Plane:

```text
task → briefing → gates → context → plan → policy preview → approval preview → dry-run → checklist → execution intent
```

Essa base é suficiente para impedir execução sem contexto e criar trilha antes de qualquer runtime.

Mas o sistema ainda não executa tarefas com agentes. Ele ainda não prova o valor operacional da fábrica multiagente.

### 10.2 O próximo salto real de valor

O próximo salto real de valor não é mais um contrato abstrato.

O próximo salto é:

```text
menor agente real possível + sandbox + resultado auditável
```

Isso não precisa significar Git, PR, multiagente ou deploy. Significa apenas colocar a primeira máquina da fábrica para funcionar com segurança.

### 10.3 O que transforma o ForgeDesk em plataforma viva

O ForgeDesk começa a virar uma plataforma viva quando consegue fechar este ciclo:

```text
TaskContext atual
↓
ExecutionRequest / ExecutionOperation
↓
Agent run controlado
↓
ExecutionAttempt / ExecutionResult
↓
Logs / artifacts
↓
Review
↓
Aplicação controlada ou nova iteração
```

Esse ciclo conecta governança com execução.

### 10.4 O que diferencia o ForgeDesk de um wrapper de LLM

Um wrapper de LLM normalmente recebe prompt, chama modelo e talvez execute ferramentas.

O ForgeDesk pretende ser diferente porque mantém:

- task como unidade de verdade;
- contexto consolidado;
- gates vigentes;
- histórico de decisões;
- staleness;
- policy;
- intention records;
- attempts/results futuros;
- artifacts/logs;
- revisão;
- coordenação multiagente;
- entrega rastreável.

A diferença central não é “usar agentes”. É **governar agentes em um fluxo de desenvolvimento real**.

### 10.5 Síntese da trajetória

A trajetória macro pode ser resumida assim:

```text
A. Control Plane confiável
   Estado, contexto, gates, policy, approval, dry-run, checklist e intenção.

B. Primeiro agente real controlado
   Um agente, uma task, sandbox, output auditável.

C. Runtime Plane controlado
   Attempts, results, tools, logs, artifacts, policy enforcement.

D. Aplicação controlada de mudanças
   Patch, review, validação, rollback básico.

E. Coordenação multiagente
   Papéis, ownership, reviewer, coordinator, conflitos, lineage.

F. Entrega operacional completa
   Git, branch, commit, PR, testes, CI/CD possível e rollback robusto.
```

### 10.6 Perguntas que devem continuar abertas

Antes de transformar este roadmap em implementação, algumas perguntas precisam permanecer explícitas:

- Qual é o menor agente real que prova valor?
- Qual sandbox é suficiente para a primeira execução?
- O primeiro runtime deve permitir shell ou apenas ferramentas internas?
- Como impedir que policy preview e enforcement real divirjam?
- Qual é o limite entre review humana e review agentic?
- Quando Git entra: antes ou depois de patch application estável?
- O que deve bloquear runtime se o contexto estiver stale?
- Como guardar logs/artifacts sem explodir complexidade?
- Quando auth/RBAC deixa de ser opcional?
- Como evitar que multiagente crie mais conflito do que produtividade?

---

## Conclusão

O ForgeDesk já fez a parte difícil de estabelecer uma base de controle, contexto e auditoria. Essa base é valiosa, mas seu valor só se materializa quando conecta a plataforma a agentes reais e execução controlada.

O risco agora não é falta de governança. O risco é continuar expandindo governança sem provar execução.

A próxima etapa estratégica da plataforma deve ser guiada por uma pergunta simples:

> Qual é o menor caminho seguro para um agente receber uma task, operar em sandbox e devolver um resultado auditável?

Essa pergunta mantém o ForgeDesk fiel à visão de Fábrica de Software Multiagente sem pular prematuramente para shell irrestrito, Git operacional, multiagente complexo ou delivery automático.
