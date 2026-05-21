# Workflow Contract

Este documento define o fluxo oficial do ForgeDesk após o realinhamento de produto.

Ele substitui o contrato antigo centrado em `ASK -> PLAN -> BUILD -> REVIEW -> FIX -> FINAL_REPORT`.

A nova direção é:

```text
Tarefa -> Briefing -> Gates -> Coordenação de agentes -> Execução interna -> Review -> Entrega
```

## Princípio Central

O ForgeDesk não executa uma mensagem diretamente.

O usuário entrega uma intenção em linguagem natural. O ForgeDesk transforma essa intenção em uma tarefa validada, conduz os gates necessários, coordena agentes próprios e entrega um resultado revisado contra o briefing aprovado.

## Unidade Central

A unidade central do produto é a `Task`.

Não são unidades centrais:

- chat;
- mensagem;
- Ask;
- Build;
- execução técnica;
- resposta do executor.

Esses elementos podem existir como mecanismos auxiliares, mas não definem o fluxo principal do produto.

## Fluxo Oficial Da Tarefa

```text
1. Request Received
2. Qualification
3. Briefing
4. Decomposition
5. Risk and Viability
6. Planning
7. Execution Coordination
8. Internal Execution
9. Review
10. Fix Loop, se necessário
11. Release / Delivery
12. Memory
```

## 1. Request Received

Entrada inicial do usuário.

Exemplo:

```text
Quero inserir rastreamento de pacotes dos Correios.
```

Nesta etapa, o ForgeDesk ainda não deve assumir que existe tarefa executável.

Saídas possíveis:

- iniciar qualificação;
- reconhecer tarefa simples o bastante para briefing direto;
- bloquear por impossibilidade óbvia;
- pedir esclarecimento mínimo.

## 2. Qualification

Gate inicial de entendimento.

Objetivo:

- detectar ambiguidade;
- identificar se falta contexto;
- evitar execução prematura;
- decidir se o ForgeDesk precisa interrogar o usuário antes de planejar.

Critérios avaliados:

- objetivo;
- usuário afetado;
- escopo;
- fluxo esperado;
- regras de negócio;
- exceções;
- integrações;
- critérios de aceite;
- limites de MVP.

Saídas possíveis:

- `ASK_MORE`;
- `READY_FOR_BRIEFING`;
- `NEEDS_HUMAN_DECISION`;
- `BLOCKED`.

Regra:

O ForgeDesk não inicia execução autônoma sobre intenção vaga.

## 3. Briefing

O briefing é o contrato da tarefa.

Ele consolida:

- objetivo;
- escopo incluído;
- fora de escopo;
- decisões tomadas;
- decisões pendentes;
- critérios de aceite;
- riscos conhecidos;
- expectativa de entrega.

O briefing deve ser suficientemente claro para reduzir adivinhação dos agentes.

Uma tarefa pode avançar com decisões pendentes apenas se essas pendências não bloquearem a execução planejada.

## 4. Decomposition

Gate interno para tarefas grandes.

Objetivo:

- quebrar tarefas complexas em blocos menores;
- ordenar dependências;
- reduzir risco;
- permitir validação incremental;
- preservar uma experiência única para o usuário.

Regra:

O ForgeDesk pode dividir uma tarefa em vários blocos internos, mas o usuário não deve sentir que fez vários pedidos separados.

O usuário só deve ser interrompido se houver:

- decisão de produto;
- risco relevante;
- bloqueio;
- mudança de escopo;
- necessidade de aprovação.

## 5. Risk and Viability

Gate de segurança e viabilidade.

Objetivo:

- avaliar se a tarefa pode ser executada com segurança;
- identificar dependências externas;
- detectar operações destrutivas;
- decidir se precisa de aprovação humana.

Critérios avaliados:

- credenciais necessárias;
- APIs externas;
- impacto em banco/dados;
- risco de quebrar fluxo crítico;
- alteração arquitetural;
- comandos destrutivos;
- permissões ausentes;
- escopo incompatível com o briefing.

Saídas possíveis:

- `APPROVED_TO_PLAN`;
- `NEEDS_APPROVAL`;
- `NEEDS_MORE_INFO`;
- `BLOCKED`.

## 6. Planning

Etapa de plano técnico.

Objetivo:

- transformar briefing em estratégia técnica;
- definir blocos de trabalho;
- definir validações;
- mapear agentes necessários;
- estabelecer ordem de execução.

O plano não deve ser um texto genérico. Ele deve orientar coordenação e review.

Conteúdo esperado:

- objetivo técnico;
- blocos internos;
- agentes prováveis;
- dependências;
- validações obrigatórias;
- riscos;
- critérios de parada;
- critérios de sucesso.

## 7. Execution Coordination

Etapa onde o ForgeDesk decide como a execução será conduzida.

Responsabilidades:

- selecionar agentes de controle e execução;
- decidir ordem dos blocos;
- definir quais executores externos, se houver, serão usados;
- impedir que uma ferramenta externa controle o ciclo da tarefa;
- manter o estado da tarefa sob controle do ForgeDesk.

Regra:

Agentes e executores são subordinados à tarefa, ao briefing e aos gates.

## 8. Internal Execution

Execução dos blocos internos.

A execução pode envolver agentes especialistas, por exemplo:

- Backend Builder;
- Frontend Builder;
- Database Builder;
- Integration Builder;
- QA/Test Builder;
- DevOps/Config Builder;
- Docs Builder.

Cada bloco interno deve ter:

- objetivo;
- escopo;
- resultado esperado;
- evidência de conclusão;
- validação mínima.

O usuário não precisa acompanhar cada bloco, salvo exceções de risco, decisão ou bloqueio.

## 9. Review

Review obrigatório contra briefing e plano.

O review não deve aceitar uma tarefa apenas porque um executor retornou `completed`.

Pergunta central:

```text
O resultado entregue corresponde ao briefing aprovado e aos critérios de aceite?
```

Critérios avaliados:

- aderência ao escopo;
- ausência de desvio;
- funcionamento do fluxo completo;
- impacto em partes relacionadas;
- validações executadas;
- pendências;
- riscos restantes.

Saídas possíveis:

- `PASSED`;
- `REVIEW_FAILED`;
- `NEEDS_FIX`;
- `NEEDS_HUMAN_DECISION`;
- `BLOCKED`.

## 10. Fix Loop

Correção controlada quando o review ou validação encontrar falha objetiva.

Regras:

- não reabrir escopo;
- corrigir apenas falhas relacionadas ao briefing;
- respeitar limite de iterações;
- registrar motivo da correção;
- voltar para review após a correção.

O loop deve parar em:

- `PASSED`;
- `BLOCKED`;
- `MAX_ITERATIONS_REACHED`;
- `NEEDS_HUMAN_DECISION`.

## 11. Release / Delivery

Etapa final de entrega.

Objetivo:

- consolidar resultado;
- preparar commit, PR ou instruções conforme política;
- entregar resumo único ao usuário;
- declarar pendências ou bloqueios.

A entrega deve conter:

- status final;
- o que foi feito;
- o que ficou fora;
- validações realizadas;
- pendências;
- riscos restantes;
- próxima ação recomendada.

## 12. Memory

Registro de decisões úteis para tarefas futuras.

Exemplos:

- preferências do projeto;
- decisões de escopo;
- padrões técnicos;
- regras de negócio;
- limitações aceitas;
- escolhas de MVP.

A memória não deve substituir briefing novo quando a tarefa exigir decisões específicas.

## Ask, Build, Plan, Review E Fix

Ask, Build, Plan, Review e Fix deixam de ser o fluxo principal exposto ao usuário.

Eles passam a ser capacidades internas do ForgeDesk:

- Ask pode apoiar Intake, Scope, Planner ou diagnóstico;
- Build pode apoiar execução técnica;
- Review pode apoiar validação contra briefing;
- Fix pode corrigir falhas objetivas;
- Plan pode estruturar estratégia técnica.

O usuário não precisa escolher `Ask` ou `Build` como decisão principal. Ele entrega uma tarefa; o ForgeDesk decide o próximo passo.

## Executores Externos

Executores externos podem ser usados, mas não controlam o ciclo de vida da tarefa.

Regra oficial:

```text
Nenhum executor externo decide sozinho que uma tarefa foi aprovada.
```

Um executor pode concluir uma execução técnica. A aprovação da tarefa pertence ao ForgeDesk.

## SWE

SWE/SWE-AF não é fundação do ForgeDesk.

Durante o realinhamento, qualquer dependência de SWE deve ser tratada como legado ou andaime temporário.

O objetivo é que o ForgeDesk tenha agentes, gates, ciclo de tarefa, execução, review e entrega próprios. Quando essa base existir, o SWE poderá ser removido sem quebrar o produto principal.

## Estados Conceituais Da Tarefa

Estados mínimos esperados:

```text
RECEIVED
QUALIFYING
BRIEFING_READY
PLANNED
EXECUTING
REVIEWING
FIXING
DELIVERED
BLOCKED
CANCELLED
NEEDS_HUMAN
```

`Execution.status` não substitui `Task.status`.

Uma execução técnica pode estar `completed`, mas a tarefa ainda pode estar em `REVIEWING`, `FIXING`, `BLOCKED` ou `NEEDS_HUMAN`.

## Experiência Do Usuário

O usuário deve ver:

- perguntas quando o escopo estiver incompleto;
- decisões relevantes;
- aprovações necessárias;
- bloqueios;
- entrega final consolidada.

O usuário não precisa ver:

- todos os blocos internos;
- todos os agentes acionados;
- cada tentativa de execução;
- detalhes técnicos sem relevância para decisão.

## Decisão Oficial

O ForgeDesk é uma plataforma de coordenação autônoma de trabalho técnico com IA.

Ele recebe uma tarefa em linguagem natural, qualifica a intenção, fecha briefing, aplica gates, coordena agentes próprios, executa por blocos internos, revisa contra o briefing e entrega uma conclusão consolidada.

O código atual pode quebrar durante o realinhamento. A prioridade é alinhar o produto ao novo contrato.
