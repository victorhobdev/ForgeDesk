# PLAN P19-P24 — Control Plane Hardening / Execution Readiness Preparation

Status: plano de execucao proposto  
Escopo: ForgeDesk / Task Core / Control Plane  
Marco anterior: P1-P18 Control Plane Foundation concluido apos correcoes pos-auditoria  
Proximo bloco: P19-P24  
Regra central: preparar o ForgeDesk para futura execucao/agentes sem implementar execucao real.

---

## 1. Objetivo do plano

Este documento define o plano operacional para executar os pacotes P19 ate P24 do ForgeDesk.

A fase anterior fechou a fundacao do Control Plane:

- Task Core;
- Briefing;
- GateDecision historico;
- GateState vigente;
- artifact revisions;
- context snapshots;
- snapshot hash;
- source metadata;
- TaskEvent audit log;
- idempotencia basica;
- UI minima de contexto/gates/eventos.

Esta fase deve endurecer o ciclo de vida e preparar o sistema para uma futura camada de execucao, mas ainda sem implementar agentes, execucao de codigo, Git operacional, filas, workers ou scheduler.

Resumo da fase:

```text
P19-P24 = Control Plane Hardening / Execution Readiness Preparation
```

Objetivo final da fase:

```text
lifecycle claro + risk gate formal + readiness de execucao sem executar + policy de seguranca + registries skeleton + observabilidade operacional minima
```

---

## 2. Regras globais obrigatorias

Estas regras valem para todos os pacotes P19-P24.

### 2.1 Execucao sequencial

Executar um pacote por vez, nesta ordem:

```text
P19 — Lifecycle Hardening / Planning State Contract
P20 — Risk Gate Formal
P21 — Execution Readiness Contract
P22 — Permission / Safety Policy
P23 — Provider & Agent Registry Skeleton
P24 — Observability / Operations Hardening
```

Nao avancar para o proximo P sem:

1. concluir o P atual;
2. atualizar docs quando necessario;
3. adicionar/ajustar testes;
4. rodar validacoes obrigatorias;
5. reportar resultado;
6. confirmar que nao ha bloqueio.

### 2.2 Fora de escopo absoluto da fase

Nao implementar:

- agentes reais;
- runtime de execucao;
- execucao de codigo;
- Git operacional;
- branch/commit/push/PR;
- filas;
- workers;
- scheduler;
- review automatico real;
- delivery real;
- memoria vetorial;
- UI de agente executor;
- permissao real de executar alteracoes destrutivas.

Nao reativar `legacy/`.

Nao tratar `readiness` como autorizacao operacional.

Nao tratar `TaskExecutionPlan` como execucao.

Nao tratar `execution_strategy + continue` como permissao para executar codigo.

### 2.3 Fonte de verdade atual

Durante esta fase, preservar os contratos atuais:

```text
Task.status = macroestado da Task
GateState = estado vigente operacional por gate
GateDecision = historico/auditoria
TaskContext = read model consolidado
TaskEvent = trilha operacional/auditoria leve
readiness = leitura derivada informativa
```

### 2.4 Validacoes obrigatorias por pacote

Apos cada pacote backend:

```bash
python -m pytest
```

Se o pacote alterar frontend:

```bash
pnpm --dir frontend test
pnpm --dir frontend build
```

Ao final da fase P19-P24:

```bash
python -m pytest
pnpm --dir frontend test
pnpm --dir frontend build
```

### 2.5 Criterios de parada

Parar imediatamente e reportar se ocorrer qualquer um destes casos:

1. testes falharem;
2. migration ficar ambigua;
3. plano conflitar com codigo real;
4. implementacao exigir refatoracao ampla;
5. houver necessidade de agentes/execucao/Git/filas/workers para prosseguir;
6. houver risco de reativar `legacy/`;
7. readiness/context comecar a ser usado como autoridade de execucao;
8. GateState e GateDecision voltarem a competir como fontes vigentes;
9. mudanca exigir alteracao de contrato sem atualizar docs/testes.

---

## 3. Estado inicial considerado para P19

Este plano incorpora a pre-analise P19 ja executada.

### 3.1 Hygiene check observado

Estado observado:

- worktree muito sujo, com muitas alteracoes/untracked/deleted;
- `docs/CURRENT_STATE.md` aparece como deleted e esta ausente no filesystem;
- `docs/PLAN_P14_P18_CONTROL_PLANE_FOUNDATION.md` esta ausente no filesystem;
- referencias a `CURRENT_STATE.md` existem em docs e testes;
- testes backend falharam por ausencia de `docs/CURRENT_STATE.md`;
- frontend test/build passaram.

Resultado da pre-analise:

```text
python -m pytest -> 3 failed, 146 passed
causa principal: docs/CURRENT_STATE.md ausente
pnpm --dir frontend test -> 4 passed
pnpm --dir frontend build -> passou
```

### 3.2 Recomendacao incorporada

Antes de implementar mudancas de lifecycle, P19 deve restaurar/recriar `docs/CURRENT_STATE.md` como documento operacional vivo.

Nao e obrigatorio restaurar `docs/PLAN_P14_P18_CONTROL_PLANE_FOUNDATION.md`, pois o handoff P1-P18 ja cobre o fechamento historico do marco.

### 3.3 Decisao de arquitetura para P19

A pre-analise recomendou a Opcao C:

```text
Manter Task.status como macroestado.
Usar GateState + TaskContext/readiness como estado fino de planejamento.
Nao adicionar novos Task.status persistidos na P19.
```

Isto significa que P19 nao deve criar estados persistidos como:

- `decomposition_ready`;
- `strategy_ready`;
- `planning_ready`.

Esses estados podem ser discutidos no futuro como valores derivados de contexto, mas nao devem virar enum persistido agora.

---

## 4. Pacote P19 — Lifecycle Hardening / Planning State Contract

### 4.1 Objetivo

Fechar ambiguidades restantes do ciclo de vida de planejamento sem adicionar execution plane.

P19 deve alinhar:

- docs;
- backend services;
- context/readiness;
- frontend;
- testes.

Contrato desejado:

```text
Task.status = macroestado
GateState = gate vigente operacional
TaskContext/readiness = leitura derivada
UI = reflete contexto, nao historico bruto
```

### 4.2 Problemas a resolver

1. `docs/CURRENT_STATE.md` esta ausente e testes dependem dele.
2. `briefing_ready` hoje carrega significado amplo demais.
3. UI ainda pode usar `task.status === "briefing_ready"` para habilitar blocos e historico bruto de `gateDecisions` para strategy.
4. Manual `qualification + continue` ainda pode funcionar como bypass para `ready_for_briefing`.
5. `risk` gate ainda e manual/anotativo e nao tem contrato formal.

### 4.3 Escopo

#### Backend

1. Recriar/atualizar `docs/CURRENT_STATE.md` como documento operacional vivo.
2. Bloquear manual `qualification + continue` se confirmado que ainda e permitido.
3. Manter `POST /tasks/{task_id}/qualify` como fluxo oficial para qualification.
4. Garantir que precondicoes de planejamento usem GateState, nao historico bruto.
5. Revisar comportamento de `risk` manual e documentar como anotativo ate P20.
6. Nao adicionar novos `Task.status` persistidos.

#### Frontend

1. Alinhar botoes/flags visuais ao `taskContext.readiness` e `active_gates`, nao ao historico bruto.
2. Evitar habilitar strategy se decomposition estiver superseded.
3. Remover/restringir opcao manual de `qualification + continue`, se existir na UI.
4. Garantir que UI apresente readiness como informativo.

#### Docs

Atualizar/criar:

- `docs/CURRENT_STATE.md`;
- `docs/TASK_LIFECYCLE_AND_GATE_CONTRACT.md`, se necessario;
- `docs/TASK_CONTEXT_CONTRACT.md`, se necessario;
- `docs/HANDOFF_CONTROL_PLANE_FOUNDATION_P1_P18.md`, somente se houver mudanca de marco relevante.

### 4.4 Fora de escopo

- adicionar `decomposition_ready`, `strategy_ready` ou `planning_ready` como status persistido;
- criar RiskValidationService completo;
- criar execution readiness real;
- criar agentes;
- criar execucao;
- criar Git operacional.

### 4.5 Criterios de aceite

P19 pode ser considerado concluido quando:

1. `docs/CURRENT_STATE.md` existe e os testes de contrato documental passam;
2. `Task.status` esta documentado como macroestado;
3. GateState esta documentado como estado vigente por gate;
4. Context/readiness esta documentado como leitura derivada;
5. UI nao usa historico bruto de GateDecision para liberar planejamento posterior;
6. manual `qualification + continue` esta bloqueado ou claramente justificado por contrato/teste;
7. `risk` gate esta documentado como anotativo ate P20;
8. backend, frontend test e frontend build passam.

### 4.6 Testes minimos

Adicionar/ajustar testes para:

1. `docs/CURRENT_STATE.md` existe e reflete o estado atual;
2. manual `qualification + continue` rejeitado;
3. fluxo oficial `/qualify` continua funcionando;
4. UI nao habilita strategy com decomposition superseded;
5. context/readiness/UI concordam sobre gate vigente;
6. readiness continua informativo;
7. testes existentes continuam passando.

### 4.7 Resultado esperado do reporte

O Codex deve reportar:

- se `CURRENT_STATE.md` foi recriado;
- se manual `qualification + continue` foi bloqueado;
- como UI passou a usar context/readiness;
- se `Task.status` permaneceu minimalista;
- testes executados.

---

## 5. Pacote P20 — Risk Gate Formal

### 5.1 Objetivo

Formalizar o papel do `risk` gate no Control Plane.

Hoje o `risk` gate existe como gate manual/anotativo. P20 deve decidir e implementar um contrato minimo para risco sem transformar isso em execution approval.

### 5.2 Problemas a resolver

1. `risk` existe em GateDecision, mas nao ha RiskValidationService.
2. `risk + continue` pode aparecer como gate ativo, mas nao tem efeito operacional claro.
3. Ainda nao ha separacao formal entre:
   - risco de planejamento;
   - risco de execucao;
   - aprovacao humana;
   - permissao destrutiva.

### 5.3 Escopo

Implementar um `RiskValidationService` minimo ou um contrato manual restrito. Preferencia recomendada: implementar um RiskValidationService deterministico minimo, sem provider IA.

O Risk Gate deve avaliar riscos declarados em artefatos atuais, por exemplo:

- `Briefing.risks`;
- `Briefing.assumptions`;
- `TaskExecutionPlan.risk_notes`;
- `TaskExecutionPlan.human_approval_required`.

Decisoes possiveis:

- `continue` quando nao houver risco bloqueante e nao houver aprovacao humana pendente;
- `ask_user` quando faltar informacao de risco;
- `needs_human` quando houver aprovacao humana requerida ou risco sensivel;
- `blocked` quando houver indicativo explicito de inviabilidade/bloqueio.

Adicionar endpoint, se ainda nao existir:

```http
POST /tasks/{task_id}/risk/validate
```

O endpoint deve:

- criar GateDecision via factory;
- source_type = `internal_validator`;
- source_name = `risk_validation_service`;
- salvar context_snapshot/hash;
- atualizar GateState de `risk`;
- registrar TaskEvent;
- respeitar idempotencia se Idempotency-Key for fornecida.

### 5.4 Regras

1. `risk` gate nao autoriza execucao.
2. `risk + continue` nao cria `ready_for_execution`.
3. `risk + needs_human` pode mover Task para `needs_human` se esse for o contrato atual, mas deve ser cuidadosamente testado.
4. `risk + blocked` pode mover Task para `blocked`, se mantida a semantica atual de gates bloqueantes.
5. Alteracoes em Briefing/ExecutionPlan devem invalidar `risk` se o risco depender desses artefatos.
6. Nao chamar provider IA.
7. Nao implementar policy de execucao ainda.

### 5.5 Fora de escopo

- risk scoring complexo;
- modelo probabilistico;
- provider IA;
- approval humano real;
- execution permission;
- Git safety;
- agentes.

### 5.6 Criterios de aceite

P20 pode ser considerado concluido quando:

1. papel do risk gate esta documentado;
2. risk gate tem fluxo oficial claro;
3. manual risk continua permitido apenas se justificado, ou fica restrito;
4. risk validation cria GateDecision/GateState/Event consistentes;
5. risk nao vira permissao de execucao;
6. invalidacoes relevantes de risk foram definidas/testadas;
7. idempotencia funciona;
8. testes passam.

### 5.7 Testes minimos

1. `risk/validate` sem dados suficientes retorna `ask_user`.
2. risco normal/baixo retorna `continue`.
3. risco humano/approval retorna `needs_human`.
4. risco bloqueante retorna `blocked`.
5. Risk gate cria GateState.
6. Risk gate cria TaskEvent.
7. Risk gate salva snapshot/hash.
8. Risk gate respeita idempotency key.
9. Alterar artefato relevante invalida risk quando aplicavel.
10. Risk gate nao habilita execucao.

---

## 6. Pacote P21 — Execution Readiness Contract

### 6.1 Objetivo

Definir readiness de execucao como contrato de planejamento, sem executar nada.

P21 deve responder:

```text
Quando a Task esta pronta para ser considerada candidata a execucao futura?
```

Mas deve deixar claro:

```text
Candidata a execucao futura != autorizada a executar codigo.
```

### 6.2 Problemas a resolver

1. Existe `execution_strategy + continue`, mas isso ainda nao deve significar autoridade operacional.
2. Nao ha contrato consolidado de readiness para futura execucao.
3. `Task.status` nao possui `ready_for_execution`, e isso deve continuar fora do escopo ate policy/approval.
4. UI/context podem mostrar readiness, mas precisam diferenciar readiness de authorization.

### 6.3 Escopo

Criar um contrato formal, possivelmente como read model derivado em `/context`, por exemplo:

```json
"execution_readiness": {
  "is_candidate": false,
  "missing_requirements": [],
  "blocking_reasons": [],
  "requires_human_approval": false,
  "has_required_gates": false,
  "has_policy_clearance": false
}
```

A estrutura exata pode variar, mas deve ser derivada e read-only.

Requisitos candidatos:

- briefing validado vigente;
- decomposition validada vigente;
- execution_strategy validada vigente;
- risk gate vigente aceitavel, se P20 implementar;
- execution_plan existente e vigente;
- nenhum gate bloqueante vigente;
- nenhuma necessidade humana pendente.

### 6.4 Regras

1. `execution_readiness` nao altera Task.status.
2. `execution_readiness` nao cria GateDecision.
3. `execution_readiness` nao executa codigo.
4. `execution_readiness` nao substitui futura Permission/Safety Policy.
5. Se Policy ainda nao existir, `has_policy_clearance` deve ser false ou null, conforme contrato.
6. UI deve exibir como checklist informativo.

### 6.5 Fora de escopo

- endpoint de executar;
- ready_for_execution persistido;
- approval real;
- policy completa;
- agentes;
- Git.

### 6.6 Criterios de aceite

1. contrato de execution readiness documentado;
2. contexto expõe readiness de execucao derivada, se implementado;
3. UI mostra checklist sem botao de executar;
4. testes cobrem cenarios incompleto/completo/bloqueado/needs_human;
5. nenhuma rota de execucao criada;
6. testes passam.

### 6.7 Testes minimos

1. Task sem briefing nao e candidata.
2. Task com briefing mas sem decomposition nao e candidata.
3. Task com decomposition mas sem strategy nao e candidata.
4. Task com strategy mas risk pendente/bloqueante nao e candidata, se P20 aplicavel.
5. Task com todos os gates de planejamento vigentes vira candidata informativa.
6. Candidata informativa nao altera Task.status.
7. Candidata informativa nao cria GateDecision.
8. UI nao mostra acao de executar.

---

## 7. Pacote P22 — Permission / Safety Policy

### 7.1 Objetivo

Criar uma politica minima de permissao e seguranca para a futura camada de execucao, ainda sem executar nada.

P22 deve definir o que seria necessario para permitir acoes futuras, especialmente destrutivas.

### 7.2 Problemas a resolver

1. Ainda nao ha auth/autorizacao real.
2. Ainda nao ha policy para arquivos, comandos ou Git.
3. Antes de execution plane, o sistema precisa saber classificar o risco de acoes futuras.
4. Futuros agentes nao podem receber autoridade apenas por context/readiness.

### 7.3 Escopo

Criar um modelo/contrato de policy sem executor.

Possibilidades:

- documento `docs/PERMISSION_SAFETY_POLICY.md`;
- schemas de policy;
- service deterministico de avaliacao read-only;
- endpoint de preview, se fizer sentido, por exemplo:

```http
POST /tasks/{task_id}/permission/preview
```

O preview nao deve executar nada. Ele pode classificar uma acao futura hipotetica.

Categorias sugeridas:

- `read_only`;
- `write_project_files`;
- `run_tests`;
- `run_arbitrary_command`;
- `git_status`;
- `git_write`;
- `network_access`;
- `secret_access`;
- `destructive`.

Decisoes sugeridas:

- `allowed_for_planning`;
- `requires_human_approval`;
- `blocked`;
- `out_of_scope`.

### 7.4 Regras

1. Policy nao executa.
2. Policy nao altera arquivos.
3. Policy nao opera Git.
4. Policy nao chama agentes.
5. Policy nao substitui auth real futura.
6. Policy deve ser conservadora.
7. Qualquer acao destrutiva deve exigir aprovacao humana futura.

### 7.5 Fora de escopo

- autenticacao completa;
- usuarios reais;
- RBAC completo;
- executor;
- sandbox;
- Git real;
- secrets manager.

### 7.6 Criterios de aceite

1. policy documentada;
2. service/preview, se implementado, e read-only;
3. categorias de acoes futuras definidas;
4. destructive/network/secret/git_write nunca sao silently allowed;
5. context/readiness nao concede permissao automaticamente;
6. testes cobrem classificacoes principais;
7. frontend nao mostra execucao real.

### 7.7 Testes minimos

1. read-only preview permitido para planejamento.
2. write_project_files requer aprovacao.
3. run_arbitrary_command requer aprovacao ou bloqueia.
4. git_write requer aprovacao ou bloqueia.
5. secret_access bloqueia ou exige aprovacao forte.
6. policy preview nao cria eventos de execucao.
7. policy preview nao altera Task.status.

---

## 8. Pacote P23 — Provider & Agent Registry Skeleton

### 8.1 Objetivo

Criar esqueleto de registry para providers e agentes futuros sem implementar agentes reais.

P23 deve permitir que o Control Plane conheca tipos/papeis/configuracoes declarativas, mas sem executar nada.

### 8.2 Problemas a resolver

1. Hoje existe OmniRoute apenas para qualification.
2. Nao ha registry formal de provider/modelos.
3. Nao ha registry formal de agent roles.
4. `TaskExecutionPlan.required_agent_roles` e texto livre.
5. Antes de agentes reais, o sistema precisa de catalogo e contrato.

### 8.3 Escopo

Implementar skeleton de registry read-only/configuravel.

Opcoes possiveis:

- config estatico em codigo;
- tabelas simples no banco;
- arquivo declarativo em docs/config;
- endpoint read-only.

Preferencia para esta fase: comecar simples e conservador.

Possiveis entidades:

```text
ProviderDefinition
AgentRoleDefinition
```

Provider fields sugeridos:

- id;
- name;
- kind;
- base_url_configured boolean;
- supports_chat;
- supports_json;
- supports_images, se aplicavel;
- enabled;
- notes.

Agent role fields sugeridos:

- id;
- name;
- category: control | execution | review | support;
- description;
- allowed_actions;
- forbidden_actions;
- requires_policy;
- enabled;
- status: planned | available | disabled.

### 8.4 Regras

1. Registry nao executa agente.
2. Registry nao chama provider automaticamente.
3. Registry nao concede permissao.
4. Execution roles podem existir como `planned`, mas nao `available` para execucao real.
5. UI/docs devem deixar claro que agentes sao skeleton.
6. `TaskExecutionPlan.required_agent_roles` pode ser validado contra registry se isso for pequeno e seguro.

### 8.5 Fora de escopo

- agente real;
- scheduler;
- worker;
- tool calls;
- prompt execution;
- provider routing complexo;
- pool de contas;
- OmniRoute load balancing.

### 8.6 Criterios de aceite

1. registry documentado;
2. endpoint read-only, se implementado;
3. roles futuros definidos sem execucao;
4. provider OmniRoute descrito como provider de qualification atual;
5. execution agents marcados como planejados/desabilitados;
6. nenhum endpoint executa role;
7. testes passam.

### 8.7 Testes minimos

1. registry retorna roles esperados.
2. execution roles nao sao executaveis.
3. provider registry nao vaza API key.
4. required_agent_roles invalidos sao detectados ou apenas documentados, conforme escopo escolhido.
5. UI, se alterada, mostra registry como catalogo, nao runtime.

---

## 9. Pacote P24 — Observability / Operations Hardening

### 9.1 Objetivo

Endurecer observabilidade minima do Control Plane para preparar operacao futura.

P24 deve melhorar rastreabilidade operacional sem criar execution plane.

### 9.2 Problemas a resolver

1. Logs ainda podem ser pouco estruturados.
2. Health atual pode nao refletir provider/config/migrations.
3. Eventos existem, mas nao necessariamente ha resumo operacional.
4. Falhas de provider/qualification precisam ser diferenciadas de decisoes humanas.
5. Idempotencia/concurrency precisam ser observaveis em logs/eventos.

### 9.3 Escopo

Melhorias possiveis:

- request/task correlation id em logs;
- logs estruturados simples para gates;
- health detalhado opcional;
- endpoint de diagnostics read-only;
- eventos adicionais para falhas relevantes;
- documentar comandos operacionais.

Endpoint possivel:

```http
GET /diagnostics
```

ou expandir `GET /health`, desde que sem vazar segredo.

Diagnosticos sugeridos:

- DB connectivity;
- alembic head/current, se simples e seguro;
- OmniRoute configured true/false, sem mostrar chave;
- frontend/backend version, se disponivel;
- counts basicos opcionais, se barato;
- environment.

### 9.4 Regras

1. Nunca logar API key.
2. Nunca expor secrets.
3. Nunca chamar provider caro em health por default.
4. Diagnostics deve ser read-only.
5. Observability nao substitui TaskEvent/GateDecision.
6. Nao criar tracing complexo agora.

### 9.5 Fora de escopo

- OpenTelemetry completo;
- Prometheus completo;
- Sentry;
- dashboard;
- distributed tracing;
- alerting;
- log shipping.

### 9.6 Criterios de aceite

1. health/diagnostics documentado;
2. secrets nao vazam;
3. logs/eventos ajudam a depurar gate/idempotency/provider;
4. testes cobrem diagnostics sem secrets;
5. comandos operacionais documentados;
6. testes backend/frontend passam.

### 9.7 Testes minimos

1. health/diagnostics retorna ok/degraded conforme DB/config simulada.
2. diagnostics nao contem `OMNIROUTE_API_KEY` nem valor de segredo.
3. provider configured aparece como boolean/string segura.
4. falha de provider gera evento/log sem segredo.
5. idempotency conflict e observavel sem expor payload sensivel.

---

## 10. Sequencia recomendada de execucao

Executar exatamente nesta ordem:

```text
P19 -> P20 -> P21 -> P22 -> P23 -> P24
```

Racional:

1. P19 fecha lifecycle e docs vivos.
2. P20 formaliza risk antes de readiness de execucao.
3. P21 define readiness de execucao como checklist, nao authority.
4. P22 define policy/safety antes de qualquer registry que pareca executavel.
5. P23 cria registry skeleton com policy boundaries ja documentados.
6. P24 endurece operacao/observabilidade para o proximo milestone.

---

## 11. Formato obrigatorio de reporte por pacote

Ao final de cada P, reportar neste formato:

```text
P executado:
- PXX — Nome

Resumo:
- O que mudou

Arquivos alterados:
- lista de arquivos

Migration criada:
- nome da migration, se houver

Comportamento antes:
- estado anterior

Comportamento depois:
- novo comportamento

Testes:
- comandos executados
- resultados

Pendencias por design:
- o que ficou fora do escopo

Riscos ou observacoes:
- pontos para observar antes do proximo P

Pode avancar para o proximo P?
- sim/nao, com justificativa
```

---

## 12. Validacao final da fase

Ao concluir P24, executar:

```bash
python -m pytest
pnpm --dir frontend test
pnpm --dir frontend build
```

Tambem verificar:

```bash
git status
```

E reportar:

- migrations criadas;
- docs criadas/alteradas;
- endpoints novos;
- contratos novos;
- o que continua explicitamente fora do escopo.

---

## 13. Definicao de concluido da fase P19-P24

A fase P19-P24 so deve ser considerada concluida se:

1. `CURRENT_STATE.md` foi restaurado/atualizado;
2. lifecycle macro/fino esta claro;
3. GateState e fonte vigente operacional;
4. risk gate possui contrato formal;
5. execution readiness existe como checklist informativo, nao autoridade;
6. policy/safety define limites para a futura execucao;
7. registry de providers/agentes existe apenas como skeleton/catalogo;
8. observabilidade minima foi endurecida;
9. UI nao sugere execucao real;
10. todos os testes/backend/frontend/build passam.

---

## 14. Proximo milestone apos P24

Somente apos P24, abrir discussao sobre:

```text
Milestone C — Execution Plane / Agent Runtime Preparation
```

Mesmo nesse milestone futuro, a recomendacao e comecar por skeletons e approvals antes de qualquer escrita real em arquivos ou Git.

Regra final:

```text
Antes de agentes, fechar lifecycle.
Antes de execucao, fechar authority.
Antes de Git, fechar approval e auditoria operacional.
```
