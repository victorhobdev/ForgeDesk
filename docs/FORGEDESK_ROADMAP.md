# ForgeDesk Roadmap

Este roadmap define a evolucao desejada do ForgeDesk apos o realinhamento de produto.

Ele substitui a ideia anterior de estabilizar o ForgeDesk em torno de SWE-AF. A prioridade agora e reconstruir o core em torno de:

```text
Task -> Briefing -> Gates -> Agentes -> Execucao coordenada -> Review -> Entrega
```

O projeto pode quebrar durante esta transicao. Ruptura e aceitavel quando remove acoplamento antigo e aproxima o produto da nova fonte de verdade.

## Fase 0 - Realinhamento Conceitual

Objetivo: tornar a documentacao a nova fonte de verdade.

Itens:

- atualizar Product Spec;
- atualizar Workflow Contract;
- atualizar Run State Model;
- atualizar Agent Roles;
- atualizar Usage;
- atualizar Scope;
- atualizar Loop Policy;
- atualizar Roadmap;
- revisar Out Of Scope;
- revisar Current State;
- reposicionar README;
- marcar fluxo antigo Ask/Build/SWE como legado ou removivel.

Resultado esperado:

```text
A direcao do produto fica clara antes da reconstrucao tecnica.
```

## Fase 1 - Remocao Do SWE Como Fundacao

Objetivo: expulsar SWE do centro do projeto.

Itens:

- remover referencias que tratam SWE como fundacao;
- remover fluxo principal baseado em `safe_run`;
- remover ou isolar codigo que chama SWE diretamente;
- aceitar quebra temporaria do fluxo Build antigo;
- tratar SWE como referencia externa, nao como requisito;
- mapear o que pode ser reaproveitado como padrao limpo;
- eliminar testes que validam o contrato antigo como verdade principal.

Resultado esperado:

```text
ForgeDesk deixa de ser uma casca ao redor de SWE.
```

Criterio de sucesso:

```text
A pasta ou integracao SWE pode ser deletada sem invalidar a definicao do produto.
```

## Fase 2 - Task Como Unidade Central

Objetivo: substituir Chat/Message/Execution como centro do produto.

Itens:

- definir Task como unidade principal;
- definir relacao entre Task, projeto, mensagens e operacoes tecnicas;
- definir Task.status;
- definir diferenca entre Task.status e Execution.status;
- definir ciclo de vida oficial da tarefa;
- tratar chat como interface/contexto, nao como core.

Estados conceituais:

```text
received
qualifying
briefing_ready
planned
decomposed
executing
reviewing
fixing
ready_for_delivery
delivered
blocked
needs_human
cancelled
```

Resultado esperado:

```text
Toda acao relevante passa a estar associada a uma tarefa.
```

## Fase 3 - Briefing E Gate 1

Objetivo: impedir execucao de intencao vaga.

Itens:

- implementar qualificacao inicial;
- definir perguntas dinamicas por tipo de tarefa;
- consolidar briefing;
- registrar escopo incluido e fora de escopo;
- registrar criterios de aceite;
- registrar decisoes pendentes;
- decidir quando perguntar, planejar, bloquear ou seguir.

Resultado esperado:

```text
Nenhuma tarefa ambigua entra em execucao autonoma sem qualificacao.
```

## Fase 4 - Gates E Planejamento

Objetivo: transformar briefing em fluxo controlado.

Itens:

- formalizar gates;
- definir GateDecision;
- implementar plano tecnico de alto nivel;
- avaliar risco e viabilidade;
- definir quando decompor;
- definir quando precisa de humano;
- definir quando pode executar.

Gates principais:

```text
Qualificacao
Decomposicao
Viabilidade e risco
Estrategia de execucao
Selecao de agentes
Controle de escopo
Validacao incremental
Integracao final
Review contra briefing
Entrega
Memoria
```

Resultado esperado:

```text
ForgeDesk passa a decidir o proximo passo da tarefa.
```

## Fase 5 - Agentes Proprios

Objetivo: criar agentes baseados no fluxo do ForgeDesk, nao no SWE.

Categorias:

```text
Control Agents
Execution Agents
External Executors
```

Control Agents:

- Intake Agent;
- Scope Agent;
- Planner Agent;
- Decomposer Agent;
- Execution Coordinator;
- Reviewer Agent;
- Release Agent;
- Memory Agent.

Execution Agents:

- Backend Builder;
- Frontend Builder;
- Database Builder;
- Integration Builder;
- QA/Test Builder;
- DevOps/Config Builder;
- Docs Builder;
- Fix Agent.

External Executors:

- ferramentas chamadas pelos agentes;
- runtimes locais;
- providers LLM;
- Git;
- executor externo opcional.

Resultado esperado:

```text
Agentes passam a ter papel, entrada, permissao, decisao e saida propria.
```

## Fase 6 - Execucao Coordenada

Objetivo: executar tarefas por blocos internos sem expor complexidade ao usuario.

Itens:

- decompor tarefas grandes;
- ordenar blocos por dependencia;
- selecionar agentes por bloco;
- executar incrementalmente;
- validar bloco a bloco;
- controlar desvio de escopo;
- integrar resultado.

Resultado esperado:

```text
O usuario ve uma tarefa; o ForgeDesk gerencia a complexidade interna.
```

## Fase 7 - Review, Fix E Loop Controlado

Objetivo: garantir que execucao tecnica nao vire entrega automaticamente.

Itens:

- revisar contra briefing;
- revisar contra plano;
- validar criterios de aceite;
- diferenciar execucao concluida de tarefa aprovada;
- acionar fix apenas para falha objetiva;
- respeitar limite de iteracoes;
- bloquear quando necessario;
- pedir humano quando necessario.

Resultado esperado:

```text
Build concluido nao equivale a entrega aprovada.
```

## Fase 8 - Entrega, Release E Memoria

Objetivo: fechar a tarefa com resultado consolidado.

Itens:

- gerar entrega final;
- listar o que foi feito;
- listar o que mudou;
- listar validacoes;
- listar pendencias;
- registrar decisoes;
- apoiar commit/PR/release conforme politica;
- atualizar memoria de projeto.

Resultado esperado:

```text
O usuario recebe uma conclusao unica, revisada e explicavel.
```

## Fase 9 - UX Operacional

Objetivo: tornar a experiencia clara depois que o modelo de produto estiver correto.

Itens:

- exibir tarefa atual;
- exibir briefing;
- exibir estado da tarefa;
- exibir decisoes pendentes;
- exibir resumo dos gates;
- esconder complexidade interna por padrao;
- oferecer modo avancado/auditoria quando necessario;
- reduzir exposicao de Ask/Build como botoes principais.

Resultado esperado:

```text
A interface reflete o fluxo Task -> Briefing -> Gates -> Entrega.
```

## Fase 10 - Triggers Externos

Objetivo: permitir entrada externa sem perder controle local.

Itens:

- Telegram, webhook, email ou celular como gatilho;
- tarefa continua sendo conduzida pelo ForgeDesk;
- execucao permanece controlada;
- comandos destrutivos seguem exigindo politica/aprovacao;
- origem do trigger e registrada.

Resultado esperado:

```text
Entrada remota nao vira execucao remota descontrolada.
```

## Nao Priorizar Agora

Nao priorizar ate o core estar correto:

- dashboards avancados;
- suporte multiusuario;
- SaaS;
- marketplace de agentes;
- varias ferramentas externas integradas;
- UI sofisticada;
- triggers mobile;
- PR automatico;
- otimizacao visual;
- compatibilidade total com o fluxo SWE antigo.

## Regra De Decisao

Quando houver conflito entre manter compatibilidade antiga e alinhar o produto novo, priorizar o produto novo.

```text
Produto correto > compatibilidade com prototipo antigo
```
