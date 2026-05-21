# ForgeDesk — Análise de Know-how do SWE-AF para Reaproveitamento Inteligente

Status: análise técnica e estratégica do conteúdo do `swe_af.zip`  
Escopo: identificar agentes, fluxos, schemas, prompts, loops, padrões de execução e decisões arquiteturais do SWE-AF que podem ser reaproveitados no ForgeDesk sem copiar cegamente a implementação.  
Objetivo prático: orientar a evolução do ForgeDesk, especialmente o `Default Autonomous Agent Runtime`, agentes especializados, planning pipeline, coding loop, QA/review, multiagente, PR/CI e guided delivery.

---

## 1. Resumo Executivo

O pacote `swe_af.zip` contém uma implementação bastante rica de uma fábrica de software agentic. Ele não é apenas um conjunto de prompts; ele reúne um sistema completo com:

- pipeline de planejamento multiagente;
- pipeline de execução por issues;
- agentes especializados por papel;
- schemas estruturados para output;
- DAG de dependências;
- isolamento por worktrees;
- coding loop com review/QA/síntese;
- advisors para retry/adaptação/replanejamento;
- final verifier;
- criação de PR;
- observação de CI;
- correção de CI;
- resolução de PR;
- fast path para execução mais direta;
- adaptação para runtimes `claude_code`, `open_code` e `codex`.

Para o ForgeDesk, o maior valor do SWE-AF não é copiar código. O maior valor é extrair o seu **modelo mental de agentes**, seus **schemas de comunicação**, sua **orquestração por loops**, sua **separação de responsabilidades** e sua **estratégia de adaptação quando uma tarefa falha**.

O reaproveitamento correto deve seguir esta ideia:

```text
Não copiar SWE-AF como runtime paralelo.
Reinterpretar SWE-AF como biblioteca de padrões agentic para o ForgeDesk.
```

O ForgeDesk já possui coisas que o SWE-AF não tinha como produto principal:

- Task Core persistido;
- TaskContext;
- gates;
- Guided Delivery Flow;
- audit trail estruturado;
- PatchProposal/PatchApplication;
- GitDelivery local;
- Remote PR flow;
- merge governado;
- permissões/configuração por projeto;
- read models para UI.

Por isso, o caminho não é substituir ForgeDesk por SWE-AF. O caminho é adaptar as melhores ideias do SWE-AF para dentro do modelo atual do ForgeDesk.

A síntese recomendada é:

```text
SWE-AF oferece know-how de agentes e loops.
ForgeDesk oferece produto, persistência, governança, UI e delivery.
```

---

## 2. Inventário de Pastas Encontradas

O ZIP contém estas áreas principais:

```text
swe_af/
  app.py
  reasoners/
  prompts/
  execution/
  fast/
  runtime/
  tools/
```

### 2.1 `swe_af/app.py`

É o entrypoint completo do build agent. Ele orquestra um fluxo end-to-end:

```text
goal
→ clone/setup
→ planning
→ git init
→ approval/revision loop opcional
→ DAG execution
→ verification
→ fix cycles
→ finalization
→ optional GitHub PR
→ optional CI gate
```

Pontos relevantes para o ForgeDesk:

- o build começa de um `goal` textual;
- gera um `build_id` para isolar artifacts/workspaces;
- pode clonar repositório ou operar em `repo_path`;
- roda planejamento e git init em paralelo;
- tem revisão/approval do plano antes da execução;
- executa issues via DAG;
- roda verificação final;
- se a verificação falha, gera issues de correção;
- pode abrir PR e observar CI.

O que reaproveitar:

- ideia de build/invocation com `build_id`;
- separação entre planning, execution, verification e delivery;
- fix cycles após verification;
- build summary estruturado;
- artifacts por build.

O que não copiar diretamente:

- clone/reset hardcoded;
- `git reset --hard` e checkout agressivo;
- dependência em AgentField como runtime central;
- fluxo de aprovação via HAX;
- PR/CI acoplados demais ao build;
- git operations como parte interna do agent runtime, pois o ForgeDesk já tem GitDelivery e Remote PR flow próprios.

### 2.2 `swe_af/reasoners/`

Contém os reasoners/agentes principais.

Arquivos:

```text
reasoners/pipeline.py
reasoners/execution_agents.py
reasoners/schemas.py
```

Aqui está o catálogo principal de agentes.

### 2.3 `swe_af/prompts/`

Contém prompts por papel.

Arquivos importantes:

```text
product_manager.py
architect.py
tech_lead.py
sprint_planner.py
coder.py
qa.py
code_reviewer.py
qa_synthesizer.py
retry_advisor.py
issue_advisor.py
replanner.py
verifier.py
merger.py
integration_tester.py
github_pr.py
ci_fixer.py
pr_resolver.py
workspace.py
repo_finalize.py
```

Ponto importante: o SWE-AF separa muito bem **papel**, **prompt**, **schema** e **tools**. Essa separação deve ser reaproveitada no ForgeDesk.

### 2.4 `swe_af/execution/`

Contém o motor de execução:

```text
coding_loop.py
dag_executor.py
dag_utils.py
schemas.py
ci_gate.py
envelope.py
fatal_error.py
_replanner_compat.py
```

É a parte mais valiosa para entender como transformar agentes em fluxo executável.

### 2.5 `swe_af/fast/`

Contém um modo rápido:

```text
fast/app.py
fast/planner.py
fast/executor.py
fast/verifier.py
fast/prompts.py
fast/schemas.py
```

Esse fast path é especialmente relevante para o ForgeDesk agora, porque o produto está tentando sair de excesso de governança e ir para um agente que realmente faz a tarefa.

### 2.6 `swe_af/runtime/`

Contém adaptação de runtime:

```text
runtime/providers.py
runtime/codex_harness_patch.py
```

Ele normaliza runtimes e adapta o harness para `claude_code`, `open_code` e `codex`.

### 2.7 `swe_af/tools/`

Contém ferramenta auxiliar:

```text
tools/web_search.py
```

Menos central para o ForgeDesk agora.

---

## 3. Modelo Arquitetural do SWE-AF

O SWE-AF funciona como uma combinação de:

```text
AgentField app/router
+ reasoners por papel
+ prompts por papel
+ schemas Pydantic
+ harness provider/runtime
+ DAG executor
+ artifacts em filesystem
+ Git/worktree orchestration
```

Cada agente segue uma estrutura conceitual parecida:

```text
input estruturado
→ prompt do papel
→ schema de output
→ harness LLM/tool runtime
→ dict/Pydantic result
→ artifact/log/estado de execução
```

No ForgeDesk, isso deve virar:

```text
TaskContext / AgentInvocation
→ AgentRolePrompt
→ AgentOutputSchema
→ ProviderRuntimeAdapter
→ ExecutionArtifact / AgentResult / GuidedDeliveryFlow
```

A diferença central é que no ForgeDesk tudo deve ser integrado aos modelos e read models existentes, não virar um runtime paralelo.

---

## 4. Catálogo de Agentes do SWE-AF

Foram encontrados 24 reasoners principais no pipeline completo, além do fluxo fast.

### 4.1 Agentes de Planejamento

Arquivo: `swe_af/reasoners/pipeline.py`

| Agente SWE-AF | Função | Entrada típica | Saída típica | Reaproveitamento no ForgeDesk |
|---|---|---|---|---|
| `run_product_manager` | Transformar objetivo em PRD | goal, repo_path, contexto adicional | `PRD` | Refinamento de task/briefing |
| `run_architect` | Criar arquitetura técnica | PRD, repo_path, feedback | `Architecture` | Execution strategy / technical plan |
| `run_tech_lead` | Revisar arquitetura contra PRD | PRD, arquitetura implícita/contexto | `ReviewResult` | Gate/review técnico do plano |
| `run_sprint_planner` | Quebrar plano em issues executáveis | PRD + architecture | `SprintPlanOutput` / issues | TaskBlocks / AgentAssignments |

Esse pipeline é um dos pontos mais fáceis de adaptar porque o ForgeDesk já tem:

- task;
- briefing;
- task blocks;
- execution plan;
- gates;
- context.

A adaptação ideal é:

```text
run_product_manager → BriefingRefinementAgent
run_architect → ArchitecturePlanningAgent
run_tech_lead → TechnicalPlanReviewAgent
run_sprint_planner → TaskBlockPlannerAgent
```

Não é necessário copiar o formato exato do PRD. O ideal é mapear para os modelos existentes do ForgeDesk.

### 4.2 Agentes de Execução e Recuperação

Arquivo: `swe_af/reasoners/execution_agents.py`

| Agente SWE-AF | Função | Valor para ForgeDesk |
|---|---|---|
| `run_retry_advisor` | Diagnosticar falha de agente e decidir retry | Muito útil para loop autônomo M10 |
| `run_issue_advisor` | Adaptar issue após falha do coding loop | Muito útil para evitar travamento |
| `run_replanner` | Reestruturar DAG após falhas | Útil para multiagente e task replan |
| `run_issue_writer` | Escrever issue markdown detalhada | Adaptável para TaskBlock detail/artifacts |
| `run_verifier` | Verificação final contra PRD | Útil para acceptance verification |
| `run_git_init` | Preparar branch Git inicial | Parcialmente substituído por GitDelivery |
| `run_workspace_setup` | Criar worktrees por issue/nível | Útil conceitualmente; não copiar cru |
| `run_merger` | Merge de branches/níveis | Parcialmente substituído por Merge Governance |
| `run_integration_tester` | Testes de integração pós-merge | Útil para LocalCheckRun futuro |
| `run_workspace_cleanup` | Limpeza de worktrees/branches | Útil para cleanup governado futuro |
| `run_coder` | Implementar issue | Altíssima prioridade para M10 |
| `run_qa` | Aprofundar testes/QA | Alta prioridade depois do coder |
| `run_code_reviewer` | Revisar código | Alta prioridade para review agent real |
| `run_qa_synthesizer` | Consolidar QA + review e decidir ação | Muito valioso para loops |
| `generate_fix_issues` | Gerar issues de correção após verification | Útil para fix cycles |
| `run_repo_finalize` | Limpeza/finalização do repo | Útil, mas precisa adaptar com cuidado |
| `run_github_pr` | Criar PR GitHub | Já existe no ForgeDesk de forma mais governada |
| `run_ci_watcher` | Observar checks do PR | Similar ao status sync atual |
| `run_ci_fixer` | Corrigir CI quebrado | Futuro agente muito útil |
| `run_pr_resolver` | Resolver conflito/checks/comments em PR | Futuro agente de manutenção de PR |

### 4.3 Fluxo Fast

Arquivos:

```text
swe_af/fast/app.py
swe_af/fast/planner.py
swe_af/fast/executor.py
swe_af/fast/verifier.py
```

Reasoners fast:

| Reasoner | Função | Valor para ForgeDesk |
|---|---|---|
| `fast_plan_tasks` | Decomposição rápida em lista plana | Excelente para M10 inicial |
| `fast_execute_tasks` | Executa tarefas sequencialmente com coder | Excelente para loop simples |
| `fast_verify` | Verificação única final | Bom para primeira verificação |
| `fast.build` | Orquestra git_init → plan → execute → verify → finalize → PR | Boa referência de fluxo direto |

O fast path é menos robusto que o pipeline completo, mas mais alinhado ao que o ForgeDesk precisa agora: um agente padrão que sai do lugar e tenta implementar a feature.

---

## 5. Prompts Encontrados e Como Reaproveitar

O SWE-AF usa um arquivo de prompt por papel. Isso é uma boa prática.

### 5.1 Prompts de planejamento

| Arquivo | Papel | Reaproveitamento |
|---|---|---|
| `product_manager.py` | Refinar objetivo em PRD | Adaptar para Briefing Agent |
| `architect.py` | Planejamento técnico | Adaptar para Execution Strategy Agent |
| `tech_lead.py` | Revisão técnica do plano | Adaptar para Gate/Plan Review |
| `sprint_planner.py` | Dividir em issues | Adaptar para TaskBlock Planner |

O que aproveitar:

- estrutura de perguntas;
- foco em acceptance criteria;
- separação must-have/nice-to-have/out-of-scope;
- descrição de componentes;
- dependencies;
- files_to_create/files_to_modify;
- testing guidance.

O que adaptar:

- trocar PRD por Briefing/TaskContext;
- trocar issues por TaskBlocks;
- trocar níveis de execução por AgentAssignments;
- reduzir burocracia quando o usuário quiser ação direta.

### 5.2 Prompts de implementação

| Arquivo | Papel | Reaproveitamento |
|---|---|---|
| `coder.py` | Implementar issue | Prioridade máxima para Default Autonomous Agent |
| `qa.py` | QA/testes | Agente QA posterior |
| `code_reviewer.py` | Revisão de código | Reforçar reviewer_agent |
| `qa_synthesizer.py` | Decisão após QA+review | Decisor de loop |

O que aproveitar:

- coder deve produzir output estruturado;
- code reviewer deve identificar blocking vs non-blocking;
- QA deve separar falha de teste de gap de cobertura;
- synthesizer decide `fix`, `approve`, `block`.

Adaptação para ForgeDesk:

```text
Coder → DefaultAutonomousAgent implementer step
QA → AgentQualityCheck step
CodeReviewer → Review step / AgentReview
QASynthesizer → AgentLoopDecision
```

### 5.3 Prompts de recuperação

| Arquivo | Papel | Valor |
|---|---|---|
| `retry_advisor.py` | Decide retry após erro | Evita loop cego |
| `issue_advisor.py` | Adapta issue/scope/approach | Muito útil para falhas repetidas |
| `replanner.py` | Replaneja DAG | Útil para multiagente |
| `fix_generator.py` | Gera issues de correção | Útil após verificação final |

Esses prompts são mais importantes do que parecem. Eles transformam falha em ação estruturada.

No ForgeDesk, isso pode virar:

```text
AutonomousAgentFailureAdvisor
AutonomousAgentRetryDecision
TaskReplanAgent
AcceptanceFixIssueGenerator
```

### 5.4 Prompts de Git/Delivery/CI

| Arquivo | Papel | Reaproveitamento |
|---|---|---|
| `git_init.py` | Git init | Pouco reaproveitamento direto; ForgeDesk já tem GitDelivery |
| `merger.py` | Merge de branches | Reaproveitar raciocínio de conflito, não comandos |
| `github_pr.py` | PR GitHub | ForgeDesk já tem RemotePullRequest mais governado |
| `ci_fixer.py` | Corrigir CI | Futuro agente valioso |
| `pr_resolver.py` | Resolver PR | Futuro agente valioso |
| `integration_tester.py` | Testes pós-merge | Adaptar para LocalCheckRun/CI sync |
| `repo_finalize.py` | Limpeza final | Adaptar para cleanup governado |
| `workspace.py` | Setup/cleanup de workspace | Aproveitar conceitos com limites do ForgeDesk |

---

## 6. Schemas Encontrados e Valor para ForgeDesk

Os schemas são um dos maiores ativos do SWE-AF. Eles tornam a comunicação entre agentes previsível.

### 6.1 Schemas de planejamento

Arquivo: `swe_af/reasoners/schemas.py`

Principais schemas:

| Schema | Campos relevantes | Reuso ForgeDesk |
|---|---|---|
| `PRD` | validated_description, acceptance_criteria, must_have, nice_to_have, out_of_scope, assumptions, risks | Briefing estruturado |
| `Architecture` | summary, components, interfaces, decisions, file_changes_overview | Execution strategy |
| `ReviewResult` | approved, feedback, scope_issues, complexity_assessment, summary | Gate/review |
| `PlannedIssue` | name, title, description, acceptance_criteria, depends_on, provides, files_to_create, files_to_modify, testing_strategy, guidance, target_repo | TaskBlock/AgentAssignment |
| `PlanResult` | prd, architecture, review, issues, levels, file_conflicts, artifacts_dir, rationale | ExecutionPlan |

Adaptação recomendada:

```text
PRD → BriefingSnapshot / FeatureSpec
Architecture → TaskExecutionPlan.technical_design
PlannedIssue → TaskBlock + AgentAssignmentSeed
levels → CoordinationPlan.levels
file_conflicts → AgentConflict precheck
IssueGuidance → BlockExecutionGuidance
```

### 6.2 Schemas de execução

Arquivo: `swe_af/execution/schemas.py`

Principais:

| Schema | Valor |
|---|---|
| `DAGState` | Estado completo do plano em execução |
| `IssueResult` | Resultado por issue |
| `LevelResult` | Resultado por nível paralelo |
| `RetryAdvice` | Decisão de retry |
| `IssueAdvisorDecision` | Adaptação após falha |
| `ReplanDecision` | Replanejamento do DAG |
| `CoderResult` | Resultado do coder |
| `QAResult` | Resultado do QA |
| `CodeReviewResult` | Resultado do reviewer |
| `QASynthesisResult` | Decisão final do loop QA/review |
| `VerificationResult` | Verificação final |
| `MergeResult` | Resultado de merge interno |
| `IntegrationTestResult` | Resultado de testes de integração |
| `GitHubPRResult` | Resultado de PR GitHub |
| `CIWatchResult` | Status de checks do PR |
| `CIFixResult` | Resultado de correção de CI |
| `PRResolveResult` | Resultado de resolução de PR |
| `BuildConfig` / `ExecutionConfig` | Configuração detalhada |

### 6.3 Enums relevantes

Valores encontrados:

```text
AdvisorAction:
- retry_modified
- retry_approach
- split
- accept_with_debt
- escalate_to_replan

IssueOutcome:
- completed
- completed_with_debt
- failed_retryable
- failed_unrecoverable
- failed_needs_split
- failed_escalated
- skipped

ReplanAction:
- continue
- modify_dag
- reduce_scope
- abort

QASynthesisAction:
- fix
- approve
- block
```

Esses enums são muito bons para o ForgeDesk porque dão linguagem operacional ao agente.

Recomendação:

```text
Criar enums equivalentes no ForgeDesk para AgentLoopDecision e AgentTaskOutcome.
```

### 6.4 Schemas fast

Arquivo: `swe_af/fast/schemas.py`

| Schema | Valor |
|---|---|
| `FastTask` | Tarefa direta e pequena |
| `FastPlanResult` | Plano rápido e fallback |
| `FastTaskResult` | Resultado por tarefa fast |
| `FastExecutionResult` | Agregado da execução rápida |
| `FastVerificationResult` | Verificação simples |
| `FastBuildConfig` | Config rápida |
| `FastBuildResult` | Resultado final fast |

Para o ForgeDesk, o fast path deveria ser a base inicial do M10, porque é menos pesado que o pipeline completo.

---

## 7. Coding Loop: O Coração do Know-how

Arquivo: `swe_af/execution/coding_loop.py`

Este é um dos componentes mais importantes do pacote.

O arquivo declara explicitamente uma arquitetura de três loops:

```text
Inner loop: coder → review/QA → approve/fix/block
Middle loop: issue advisor adapta falhas
Outer loop: replanner reestrutura DAG
```

### 7.1 Dois caminhos de execução

O coding loop tem dois modos:

```text
Default path:
coder → code_reviewer

Flagged path:
coder → QA + code_reviewer → QA synthesizer
```

A decisão de usar QA mais profundo vem de `IssueGuidance.needs_deeper_qa`.

Isso é um padrão excelente.

Adaptação para ForgeDesk:

```text
Tarefa simples:
DefaultAutonomousAgent → lightweight reviewer

Tarefa arriscada:
DefaultAutonomousAgent → QA Agent + Reviewer Agent → Synthesizer
```

### 7.2 Iterações

Cada iteração:

1. lê memória/contexto compartilhado;
2. chama coder;
3. roda reviewer ou QA+reviewer+synthesizer;
4. registra artifacts;
5. atualiza memória;
6. decide approve/fix/block;
7. se fix, monta feedback rico para o coder;
8. detecta loop travado;
9. aceita com dívida quando há progresso não bloqueante;
10. falha quando não há caminho de recuperação.

Esse padrão deve ser adaptado quase diretamente, mas usando os modelos do ForgeDesk:

```text
DefaultAutonomousAgentInvocation
→ AgentIteration
→ AgentStepArtifact
→ AgentReviewResult
→ AgentLoopDecision
```

### 7.3 Memória de aprendizado

O coding loop escreve:

- `codebase_conventions`;
- `failure_patterns`;
- `bug_patterns`;
- `interfaces/{issue}`;
- `retros/{issue}`;
- `build_health`.

Isso é extremamente relevante.

ForgeDesk deve criar uma memória governada, não uma memória solta:

```text
ProjectLearningNote
CodebaseConvention
FailurePattern
InterfaceRegistryEntry
AgentRetro
BuildHealthSnapshot
```

Essas entidades poderiam alimentar futuras invocações sem depender de memória implícita do LLM.

### 7.4 Stuck loop detection

O SWE-AF detecta loop travado quando várias iterações consecutivas continuam pedindo fix sem bloquear. Ele pode aceitar com dívida se houve mudanças e os problemas não são bloqueantes.

Esse padrão é muito útil para não travar o ForgeDesk.

Adaptação recomendada:

```text
Se max_iterations esgotar, mas houve mudança e review não é bloqueante:
  status = completed_with_debt
  registrar debt_items
  continuar fluxo com warning
```

### 7.5 Artifacts por iteração

SWE-AF salva artifacts JSON por iteração:

```text
coder.json
qa.json
review.json
synthesis.json
```

ForgeDesk já tem ExecutionArtifact. Deve mapear isso para:

```text
agent_iteration_coder_result
agent_iteration_qa_result
agent_iteration_review_result
agent_iteration_synthesis_result
```

---

## 8. DAG Executor: Coordenação e Paralelismo

Arquivos:

```text
swe_af/execution/dag_executor.py
swe_af/execution/dag_utils.py
```

O DAG executor coordena issues planejadas.

### 8.1 Conceitos principais

- níveis topológicos;
- dependências entre issues;
- execução por nível;
- limite de concorrência (`max_concurrent_issues`);
- worktrees por issue;
- merge por nível;
- testes de integração por nível;
- cleanup de worktrees;
- checkpoint/resume;
- downstream skip quando uma issue falha;
- replan quando falhas extrapolam limite;
- memória compartilhada.

### 8.2 Funções-chave

| Função | Papel |
|---|---|
| `recompute_levels` | Topological sort |
| `find_downstream` | Encontrar dependentes transitivos |
| `apply_replan` | Aplicar decisão de replanejamento |
| `_execute_single_issue` | Executar uma issue |
| `_execute_level` | Executar nível de issues |
| `_skip_downstream` | Pular dependentes de falhas |
| `_invoke_replanner_*` | Chamar replanner |
| `run_dag` | Orquestrar execução geral |

### 8.3 Reaproveitamento para ForgeDesk

O ForgeDesk já tem:

- TaskBlock;
- AgentAssignment;
- AgentConflict;
- Multiagent Coordination;
- Guided Delivery Flow.

Logo, o DAG executor deve ser reinterpretado assim:

```text
PlannedIssue        → TaskBlock
levels              → CoordinationPlan levels
depends_on          → TaskBlockDependency
files_to_modify     → PathOwnership
file_conflicts      → AgentConflict
IssueResult         → AgentAssignmentResult
LevelResult         → CoordinationLevelResult
DAGState            → AgentCoordinationRunState
ReplanDecision      → CoordinationReplanDecision
```

### 8.4 O que não copiar diretamente

- git worktrees como default obrigatório;
- merge por nível antes do ForgeDesk mapear bem ownership;
- execução paralela ampla cedo demais;
- reset/checkout/cleanup agressivo;
- filesystem artifacts como única fonte de verdade.

### 8.5 O que copiar como ideia

- topological levels;
- downstream skip;
- checkpoint/resume;
- execution state snapshots;
- replan quando falha estrutural;
- limites de concorrência configuráveis;
- aceitar com dívida;
- issue advisor antes de replan amplo.

---

## 9. Fast Path: O Modelo Mais Adequado para o ForgeDesk Agora

O fast path é mais direto:

```text
git_init
→ fast_plan
→ fast_execute
→ fast_verify
→ finalize
→ optional PR
```

### 9.1 Por que é relevante

O ForgeDesk estava muito conservador. O fast path mostra como entregar valor com menos etapas:

```text
goal
→ tarefas pequenas
→ coder sequencial
→ verificação
→ resumo
```

Esse deveria ser o ponto de partida do `Default Autonomous Agent Runtime`.

### 9.2 Como adaptar

No ForgeDesk:

```text
Task
→ DefaultAutonomousAgentInvocation
→ FastTaskPlan
→ AgentTaskExecution loop
→ AgentVerification
→ GuidedDeliveryFlow
```

### 9.3 Diferença importante

O SWE-AF fast path chama `run_coder` diretamente e pode usar runtime/tools do AgentField. O ForgeDesk deve usar seus próprios serviços:

- ProjectFileReader;
- ProjectFileEditor;
- ProjectCommandRunner;
- ArtifactStorageService;
- GuidedDeliveryFlowService;
- DefaultAutonomousAgentInvocation.

---

## 10. Runtime e Provider Adapters

Arquivo: `swe_af/runtime/providers.py`

Runtimes suportados:

```text
claude_code
open_code
codex
```

Mapeamento:

```text
claude_code → claude / claude-code adapter
open_code   → opencode
codex       → codex
```

Arquivo: `swe_af/runtime/codex_harness_patch.py`

Esse arquivo adapta Codex para structured output nativo. Pontos importantes:

- schema JSON estrito;
- remoção de defaults;
- `additionalProperties=false`;
- output schema file;
- output last message;
- timeout;
- sandbox mode;
- tratamento de erro quando Codex tenta mexer em `.git` em sandbox read-only.

### Reaproveitamento para ForgeDesk

O ForgeDesk deve adotar a ideia, não o patch literal:

```text
ProviderRuntimeAdapter
→ structured output schemas
→ provider-specific output constraints
→ token/cost/timeout metrics
→ sanitized raw trace
```

Para o M10, isso sugere:

- todo agente deve ter output schema;
- provider real deve ser uma dependência injetável;
- fake provider deve usar o mesmo schema;
- prompts devem ser versionados;
- resposta bruta deve ser sanitizada;
- custos/turnos devem ser registrados.

---

## 11. Tools do SWE-AF e Tradução para ForgeDesk

SWE-AF usa ferramentas do harness como:

```text
Read
Write
Edit
Bash
Glob
Grep
```

No ForgeDesk, isso não deve virar shell livre nem tool system paralelo.

Tradução recomendada:

| SWE-AF Tool | ForgeDesk equivalente |
|---|---|
| Read | ProjectFileReader |
| Write | ProjectFileWriter / FileEditPlan |
| Edit | ProjectFileEditor com diff |
| Bash | ProjectCommandRunner allowlisted/configurado |
| Glob | ProjectFileDiscovery |
| Grep | ProjectSearchService |

O comando `Bash` do SWE-AF é poderoso demais para copiar literalmente. O ForgeDesk deve oferecer command runner de projeto com:

- cwd controlado;
- output limitado;
- timeout;
- env sanitizado;
- comando configurado/allowlisted;
- artifact;
- status;
- audit trail.

---

## 12. Estratégia de Reaproveitamento Inteligente

### 12.1 Não copiar código bruto

Não devemos copiar arquivos inteiros do SWE-AF porque:

- ele depende de AgentField;
- usa modelo de artifacts filesystem-first;
- usa git/worktree/CLI mais agressivamente;
- tem lógica de clone/reset que não combina com ForgeDesk;
- não usa os modelos atuais do ForgeDesk;
- não conversa diretamente com Guided Delivery Flow;
- não respeita as entidades persistidas já criadas no ForgeDesk.

### 12.2 Copiar padrões

O que deve ser reaproveitado:

```text
1. Catálogo de papéis
2. Schemas de output
3. Estrutura de prompts por papel
4. Coding loop
5. QA/reviewer/synthesizer
6. Retry/issue advisor/replanner
7. Fast path
8. DAG levels/dependencies
9. CI watcher/fixer/resolver como visão futura
10. Memory/context feed-forward
```

### 12.3 Adaptar para o ForgeDesk

Cada componente SWE-AF deve ser reencarnado como serviço/modelo do ForgeDesk:

```text
SWE-AF reasoner → ForgeDesk AgentRole + AgentService method
SWE-AF schema   → ForgeDesk schema/model/artifact payload
SWE-AF prompt   → ForgeDesk prompt template versionado
SWE-AF artifact → ExecutionArtifact / AgentArtifact
SWE-AF DAG      → TaskBlock / AgentAssignment / CoordinationPlan
SWE-AF coding loop → DefaultAutonomousAgentInvocation iterations
```

---

## 13. Mapeamento SWE-AF → ForgeDesk

| SWE-AF | ForgeDesk atual/futuro | Prioridade |
|---|---|---|
| `PRD` | Briefing / FeatureSpec | Alta |
| `Architecture` | ExecutionPlan technical design | Média/Alta |
| `PlannedIssue` | TaskBlock | Alta |
| `IssueGuidance` | TaskBlock execution guidance | Alta |
| `CoderResult` | AutonomousAgentIterationResult | Muito alta |
| `QAResult` | AgentQAResult / LocalCheck augmentation | Alta |
| `CodeReviewResult` | PatchReview / AgentReview | Alta |
| `QASynthesisResult` | AgentLoopDecision | Muito alta |
| `RetryAdvice` | AgentRetryDecision | Alta |
| `IssueAdvisorDecision` | AgentFailureAdaptation | Alta |
| `ReplanDecision` | CoordinationReplanDecision | Média/Alta |
| `VerificationResult` | FeatureAcceptanceVerification | Alta |
| `DAGState` | AgentCoordinationRunState | Média |
| `CIWatchResult` | RemotePRStatusSync / CI snapshot | Média |
| `CIFixResult` | Future CIFixAgentResult | Futuro |
| `PRResolveResult` | Future PRResolverAgentResult | Futuro |

---

## 14. Agentes Recomendados para o ForgeDesk

### 14.1 Primeira onda: M10 Default Autonomous Agent

Agentes/papéis a adaptar primeiro:

1. **Fast Planner**
   - baseado em `fast_plan_tasks`;
   - transforma task em tarefas menores;
   - pode começar simples.

2. **Coder Agent**
   - baseado em `run_coder` e `coder.py`;
   - implementa arquivos;
   - registra files_changed, summary, tests.

3. **Lightweight Reviewer**
   - baseado em `run_code_reviewer`;
   - usado após uma iteração;
   - decide se há blocker.

4. **Loop Synthesizer**
   - baseado em `run_qa_synthesizer`;
   - decide approve/fix/block.

5. **Verifier**
   - baseado em `run_verifier` / `fast_verify`;
   - verifica critérios da task.

Esses cinco já dão um agente muito mais forte que a primeira fatia atual.

### 14.2 Segunda onda: Falhas e adaptação

Adicionar:

- Retry Advisor;
- Issue Advisor;
- Replanner;
- Fix Issue Generator;
- memory feed-forward.

Objetivo:

```text
O agente não deve apenas falhar; ele deve entender a falha e escolher adaptação.
```

### 14.3 Terceira onda: Multiagente real

Adicionar:

- Product Manager Agent;
- Architect Agent;
- Tech Lead Agent;
- Sprint Planner Agent;
- QA Agent;
- Code Reviewer Agent;
- Coordinator/Synthesizer.

Aqui ForgeDesk começa a se aproximar da visão de fábrica multiagente.

### 14.4 Quarta onda: PR/CI maintenance

Adicionar futuramente:

- CI Watcher;
- CI Fixer;
- PR Resolver;
- Repo Finalizer.

Esses só fazem sentido depois que PR/merge/status remoto estiverem maduros.

---

## 15. Como Redesenhar o M10 com o SWE-AF

O M10 atual já começou com:

- `DefaultAutonomousAgentInvocation`;
- leitura de arquivos;
- edição direta;
- command runner;
- fallback edits;
- Guided Delivery Flow.

Com SWE-AF, o M10 deveria evoluir para:

```text
DefaultAutonomousAgentInvocation
  → FastPlannerStep
  → AgentTaskLoop[1..N]
      → CoderStep
      → ReviewStep
      → optional QAStep
      → SynthesisStep
      → Retry/AdaptationStep
  → VerificationStep
  → DeliverySuggestionStep
```

### 15.1 Nova estrutura de dados recomendada

Criar ou adaptar:

```text
AutonomousAgentRun
AutonomousAgentPlan
AutonomousAgentTask
AutonomousAgentIteration
AutonomousAgentStep
AutonomousAgentReview
AutonomousAgentDecision
AutonomousAgentMemoryNote
AutonomousAgentDebtItem
AutonomousAgentVerification
```

Se não quiser muitas tabelas agora, usar:

```text
DefaultAutonomousAgentInvocation
+ JSON fields versionados
+ artifacts por step
```

Mas com schemas claros.

### 15.2 Novo fluxo de invocação

```text
POST /tasks/{task_id}/autonomous-agent/invocations
  input:
    goal/task context
    autonomy config
    command/test config
    max iterations
    optional target paths

  backend:
    load TaskContext
    discover files
    fast plan
    run task loop
    run verification
    persist result
    update Guided Delivery Flow
```

### 15.3 Estados recomendados

```text
planning
planned
coding
reviewing
fixing
verifying
completed
completed_with_debt
failed_retryable
failed_unrecoverable
needs_human
blocked
```

Esses estados podem se inspirar em `IssueOutcome`.

---

## 16. Reaproveitamento de Prompts sem Ctrl-C/Ctrl-V

A estratégia correta para prompts:

1. Ler o prompt SWE-AF.
2. Extrair a intenção do papel.
3. Remover dependências de AgentField/tools específicos.
4. Reescrever em termos de ForgeDesk:
   - TaskContext;
   - Guided Delivery Flow;
   - ProjectFileReader;
   - ProjectCommandRunner;
   - ExecutionArtifact;
   - DefaultAutonomousAgentInvocation;
   - allowed autonomy config.
5. Manter schema de output estruturado.
6. Versionar prompt.

Exemplo conceitual:

```text
SWE-AF Coder Prompt:
"Implement this issue using Read/Write/Edit/Bash..."

ForgeDesk Coder Prompt:
"Given TaskContext, selected files, current run state, and allowed actions,
produce structured file edits, command plan, risks, and verification notes.
Do not assume you can access tools outside the ForgeDesk service layer."
```

Não devemos copiar frases que instruem o agente a usar ferramentas que o ForgeDesk não oferece.

---

## 17. O Que Não Devemos Aproveitar Agora

### 17.1 Bash amplo

SWE-AF usa `Bash` em vários agentes. No ForgeDesk, isso deve ser traduzido para command runner com configuração. Mesmo se o produto for localhost/teste, ainda é melhor não misturar o agente com shell irrestrito.

### 17.2 Git worktree como núcleo obrigatório

Worktrees são úteis, mas aumentam complexidade. O ForgeDesk já tem GitDelivery, RemotePullRequest e merge governado. Worktrees podem ser uma otimização futura para multiagente, não base obrigatória do M10.

### 17.3 HAX approval loop

O app completo tem um fluxo de aprovação externa. ForgeDesk já tem seus próprios gates e Guided Delivery Flow. Não copiar.

### 17.4 PR/CI fix automático inteiro

`CI Fixer` e `PR Resolver` são úteis, mas devem vir depois. Agora o foco é agente implementador padrão.

### 17.5 Reset/checkout/cleanup agressivos

SWE-AF tem trechos de clone/reset/checkout/cleanup que fazem sentido no ambiente deles, mas não devem ser transplantados para o ForgeDesk sem adaptação.

---

## 18. Componentes do SWE-AF por Prioridade de Reuso

### Prioridade 1 — Reusar já no M10

| Componente | Motivo |
|---|---|
| `fast_plan_tasks` | Planejamento rápido e direto |
| `FastTask` / `FastPlanResult` | Schema simples para decomposição |
| `run_coder` | Base do implementer agent |
| `CoderResult` | Output do agente implementador |
| `run_code_reviewer` | Review leve no loop |
| `CodeReviewResult` | Gate de qualidade do loop |
| `QASynthesisResult` | Decisão approve/fix/block |
| `IssueOutcome` | Estados úteis de resultado |
| coding loop | Mecânica de iteração |

### Prioridade 2 — Próxima evolução

| Componente | Motivo |
|---|---|
| `run_qa` | QA agent |
| `run_qa_synthesizer` | decisão entre QA/review |
| `run_verifier` | acceptance verification |
| `RetryAdvice` | retry inteligente |
| `IssueAdvisorDecision` | adaptação de falhas |
| memory feed-forward | aprendizado por projeto |

### Prioridade 3 — Multiagente

| Componente | Motivo |
|---|---|
| `run_product_manager` | briefing refinado |
| `run_architect` | plano técnico |
| `run_tech_lead` | review de arquitetura |
| `run_sprint_planner` | TaskBlocks |
| DAG levels | coordenação |
| file conflicts | AgentConflict |
| Replanner | reestruturação |

### Prioridade 4 — Delivery/CI futuro

| Componente | Motivo |
|---|---|
| `run_ci_watcher` | status remoto/CI |
| `run_ci_fixer` | correção de CI |
| `run_pr_resolver` | manutenção de PR |
| `run_repo_finalize` | cleanup |
| `integration_tester` | checks avançados |

---

## 19. Proposta de Roadmap de Integração do Know-how SWE-AF

### M10.1 — Agent Loop Schema Upgrade

Objetivo:

- adaptar `CoderResult`, `CodeReviewResult`, `QASynthesisResult`, `IssueOutcome`;
- registrar iterações com schema;
- atualizar Guided Delivery Flow para mostrar steps.

### M10.2 — Fast Planner Integration

Objetivo:

- adicionar planejamento rápido da task;
- converter task em `AutonomousAgentTask[]`;
- permitir fallback `implement-goal`.

### M10.3 — Coder Provider Integration

Objetivo:

- reescrever prompt de coder para ForgeDesk;
- usar provider real/fake com schema;
- aplicar edições via ForgeDesk file editor;
- rodar command runner.

### M10.4 — Reviewer Loop

Objetivo:

- adicionar reviewer agent real;
- decidir approve/fix/block;
- feedback volta para coder.

### M10.5 — QA/Synthesis Path

Objetivo:

- tarefas marcadas como arriscadas rodam QA + reviewer;
- synthesizer decide ação.

### M10.6 — Retry Advisor

Objetivo:

- quando comando/teste falha, advisor decide retry/adapt/needs_human.

### M10.7 — Verification

Objetivo:

- verificar critérios de aceite da task;
- gerar fix tasks quando necessário.

### M10.8 — Memory/Project Learning

Objetivo:

- conventions;
- failure patterns;
- bug patterns;
- interface registry;
- build health.

### M11 — Multiagent SWE-AF Adapted Planning

Objetivo:

- PM/Architect/TechLead/SprintPlanner adaptados para TaskBlocks.

### M12 — PR/CI Agents

Objetivo:

- CI watcher/fixer;
- PR resolver;
- merge/deploy future integration.

---

## 20. Arquitetura Recomendada para ForgeDesk

### 20.1 Serviços novos/adaptados

```text
AutonomousAgentPlannerService
AutonomousAgentCoderService
AutonomousAgentReviewerService
AutonomousAgentQAService
AutonomousAgentSynthesizerService
AutonomousAgentRetryAdvisorService
AutonomousAgentVerifierService
ProjectFileDiscoveryService
ProjectFileEditorService
ProjectCommandRunnerService
AgentPromptRegistryService
AgentMemoryService
```

### 20.2 Schemas novos/adaptados

```text
AutonomousAgentTask
AutonomousAgentPlan
AutonomousAgentIteration
AutonomousAgentCoderResult
AutonomousAgentReviewResult
AutonomousAgentQAResult
AutonomousAgentSynthesisResult
AutonomousAgentRetryDecision
AutonomousAgentVerificationResult
AutonomousAgentDebtItem
ProjectLearningNote
```

### 20.3 Guided Delivery Flow

Deve mostrar:

- current autonomous agent run;
- plan tasks;
- current iteration;
- coder summary;
- review summary;
- QA status;
- command output;
- files changed;
- debt items;
- next action;
- needs human;
- suggested delivery step.

---

## 21. Exemplo de Fluxo Adaptado para ForgeDesk

```text
Usuário cria task: "Adicionar filtro por status na lista de tickets"

ForgeDesk:
1. carrega TaskContext
2. AutonomousAgentPlanner gera tarefas:
   - localizar lista de tickets
   - identificar estado/filtro existente
   - adicionar UI/control logic
   - adicionar testes
3. Coder executa tarefa 1/2/3
4. CommandRunner roda teste configurado
5. Reviewer avalia resultado
6. Se review pede fix, coder recebe feedback
7. Se aprovado, verifier checa critérios
8. Se completed/completed_with_debt, Guided Flow sugere GitDelivery/PR
9. GitDelivery/Remote PR/Merge seguem serviços existentes
```

Esse fluxo usa know-how do SWE-AF sem transformar o ForgeDesk em SWE-AF.

---

## 22. Diferenças Filosóficas entre SWE-AF e ForgeDesk

### SWE-AF

```text
Agent-first execution engine.
Goal entra, agentes tentam construir tudo.
Artifacts em filesystem.
Git/worktrees são parte do motor.
```

### ForgeDesk

```text
Product/control-plane-first platform.
Task é unidade persistida.
Guided Flow mostra progresso.
Runtime, agentes, patch, Git, PR e merge são serviços rastreáveis.
```

### Adaptação correta

```text
Usar SWE-AF para tornar agentes do ForgeDesk mais capazes.
Não substituir ForgeDesk por SWE-AF.
```

---

## 23. Riscos ao Reaproveitar SWE-AF

### Risco 1 — Criar runtime paralelo

Se copiarmos SWE-AF inteiro, ForgeDesk perde coerência.

Mitigação:

```text
Tudo deve passar por TaskContext, Invocation, Artifact, Guided Flow.
```

### Risco 2 — Reintroduzir shell amplo sem controle

SWE-AF usa Bash. ForgeDesk deve usar command runner configurado.

### Risco 3 — Duplicar Git/PR/merge

ForgeDesk já tem GitDelivery/RemotePullRequest/Merge. Não copiar GitHub PR agent diretamente.

### Risco 4 — Prompts desalinhados

Prompts SWE-AF falam com ferramentas AgentField. Reescrever para ferramentas ForgeDesk.

### Risco 5 — Muitas tabelas cedo demais

Pode-se começar com JSON artifacts versionados antes de normalizar tudo.

### Risco 6 — Multiagente complexo antes do coder funcionar

Priorizar coder loop antes de PM/Architect/SprintPlanner completo.

---

## 24. Decisão Recomendada

A melhor decisão para o ForgeDesk é:

```text
Usar o SWE-AF como blueprint de capacidades agentic,
mas implementar as capacidades como serviços, schemas e artifacts nativos do ForgeDesk.
```

O próximo passo prático deveria ser:

```text
M10.1 — Adaptar CoderResult + FastPlanResult + CodeReviewResult + LoopDecision
para DefaultAutonomousAgentInvocation.
```

Depois:

```text
M10.2 — Reescrever prompt de coder para ForgeDesk e conectar provider real/fake.
M10.3 — Implementar loop coder → reviewer → fix/approve/block.
M10.4 — Adicionar QA/synthesizer para tarefas de risco.
M10.5 — Adicionar retry/issue advisor.
```

---

## 25. Checklist de Reaproveitamento por Arquivo

### `swe_af/reasoners/pipeline.py`

Reaproveitar:

- papéis PM/Architect/TechLead/SprintPlanner;
- sequência planejamento → revisão → issues;
- schemas de planejamento.

Não copiar:

- AgentField router;
- prompts sem adaptação;
- uso direto de harness.

### `swe_af/reasoners/execution_agents.py`

Reaproveitar:

- catálogo de execution agents;
- coder/reviewer/QA/synthesizer;
- retry/advisor/replanner;
- verifier;
- PR/CI agents como futuro.

Não copiar:

- Bash/tool calls sem tradução;
- GitHub/CI/merge logic que conflita com serviços atuais.

### `swe_af/execution/coding_loop.py`

Reaproveitar muito:

- inner/middle/outer loop;
- default vs flagged path;
- stuck detection;
- accept with debt;
- memory feed-forward;
- iteration artifacts.

Adaptar:

- call_fn → ForgeDesk provider/service invocations;
- artifacts filesystem → ExecutionArtifact;
- issue → TaskBlock/AutonomousAgentTask.

### `swe_af/execution/dag_executor.py`

Reaproveitar conceitos:

- levels;
- skip downstream;
- replan;
- checkpoint;
- concurrency caps;
- execution state.

Não copiar diretamente:

- worktree/branch orchestration;
- merge by level;
- git cleanup.

### `swe_af/execution/dag_utils.py`

Reaproveitar quase diretamente como lógica conceitual:

- topo sort;
- downstream lookup;
- apply replan.

Mas adaptar aos modelos do ForgeDesk.

### `swe_af/fast/*`

Reaproveitar bastante para M10:

- simple planner;
- sequential executor;
- one-pass verification;
- fallback task;
- timeouts.

### `swe_af/prompts/*`

Reaproveitar como fonte de intenção.

Não copiar literalmente.

### `swe_af/runtime/*`

Reaproveitar ideias:

- provider normalization;
- structured output;
- provider-specific handling;
- timeout/error handling.

Não copiar patch de AgentField se ForgeDesk não usa AgentField.

### `swe_af/execution/ci_gate.py`

Reaproveitar futuramente:

- CI polling logic;
- check classification;
- failed logs excerpt;
- head SHA anchoring.

Não usar agora se o ForgeDesk ainda não quer worker/polling.

---

## 26. Conclusão

O `swe_af.zip` contém o know-how que faltava para transformar o ForgeDesk de uma plataforma governada em uma fábrica agentic mais capaz.

O conteúdo mais importante não é uma função isolada. É o conjunto de padrões:

```text
papéis especializados
+ output estruturado
+ coding loop
+ QA/review/synthesis
+ retry/adapt/replan
+ DAG levels
+ fast path
+ CI/PR maintenance
```

O ForgeDesk deve aproveitar isso de forma criteriosa:

- adaptar schemas;
- reescrever prompts para TaskContext e serviços ForgeDesk;
- usar ExecutionArtifact/Guided Flow como trilha;
- manter Git/PR/Merge nos serviços atuais;
- usar o fast path para fazer o agente trabalhar rápido;
- evoluir para pipeline multiagente depois que o coder loop estiver sólido.

O próximo passo técnico recomendado é:

```text
M10.1 — SWE-AF Coder Loop Adaptation
```

com foco em:

- FastPlanner;
- CoderResult;
- CodeReviewResult;
- QASynthesisResult;
- IterationHistory;
- completed_with_debt;
- retry/fix/approve/block;
- artifacts por iteração;
- Guided Delivery Flow.

Essa é a forma mais inteligente de reaproveitar o SWE-AF sem importar sua arquitetura inteira nem perder as características do ForgeDesk.

---

## 27. Atualizacao M10.1 No ForgeDesk

O M10.1 implementou a primeira adaptacao nativa do know-how SWE-AF no
`DefaultAutonomousAgentInvocation`.

Foi adaptado:

- planner rapido antes da edicao;
- schemas nativos para plano, candidatos, iteracoes, resultado de comando,
  retry decision, review e final result;
- file discovery limitado;
- loop coder -> command feedback -> retry;
- deteccao simples de falha repetida;
- review leve final;
- sintese final persistida;
- exibicao ampliada no Guided Delivery Flow.

Nao foi copiado:

- runtime AgentField;
- prompts literais;
- `Bash` amplo;
- DAG executor;
- worktree orchestration;
- CI fixer/PR resolver;
- provider real obrigatorio;
- worker/scheduler/queue.

Decisao mantida:

```text
SWE-AF permanece blueprint de padroes agentic.
ForgeDesk mantem entidades, services, artifacts e read models proprios.
```
