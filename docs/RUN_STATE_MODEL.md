# Run State Model

Este documento define o modelo oficial de estados do ForgeDesk na nova direção do produto.

A unidade central do ForgeDesk não é mais `Chat`, `Message`, `Ask`, `Build` ou `Execution`.

A unidade central é a `Task`.

Uma `Task` representa uma intenção do usuário transformada em trabalho técnico controlado pelo ForgeDesk.

## Regra Central

O estado principal pertence à tarefa.

```text
Task.status != Execution.status
```

`Execution.status` descreve apenas uma operação técnica executada por agente, ferramenta ou executor externo.

`Task.status` descreve o ciclo completo de trabalho do ForgeDesk: entendimento, escopo, planejamento, decomposição, execução, revisão e entrega.

Um executor pode terminar com sucesso técnico e ainda assim a tarefa pode falhar na revisão.

```text
Execution.status = completed
Task.status = in_review | needs_fix | blocked | delivered
```

Conclusão técnica não é aprovação de produto.

## Camadas De Estado

O ForgeDesk deve operar com três camadas conceituais de estado.

```text
Task
  Estado do trabalho solicitado pelo usuário.

Gate
  Decisão de avanço, bloqueio, pergunta ou revisão.

Execution
  Operação técnica interna usada para cumprir parte da tarefa.
```

## Task Status

Estados oficiais da tarefa.

| Estado | Significado | Quem Decide | Próximos Estados Permitidos | Terminal |
| --- | --- | --- | --- | --- |
| `received` | Solicitação recebida em linguagem natural. | ForgeDesk | `qualifying`, `blocked`, `cancelled` | Não |
| `qualifying` | ForgeDesk está avaliando se a tarefa está clara o suficiente. | Intake/Scope | `needs_user_input`, `briefing_ready`, `blocked`, `cancelled` | Não |
| `needs_user_input` | Faltam informações relevantes para seguir com segurança. | ForgeDesk | `qualifying`, `cancelled` | Não |
| `briefing_ready` | Escopo mínimo foi consolidado em briefing. | Scope | `planning`, `needs_user_approval`, `blocked`, `cancelled` | Não |
| `needs_user_approval` | Há decisão relevante exigindo confirmação humana. | ForgeDesk | `planning`, `qualifying`, `cancelled` | Não |
| `planning` | ForgeDesk está convertendo briefing em plano técnico. | Planner | `planned`, `needs_user_input`, `blocked`, `cancelled` | Não |
| `planned` | Plano técnico está pronto para conduzir execução. | Planner/Coordinator | `decomposing`, `executing`, `needs_user_approval`, `cancelled` | Não |
| `decomposing` | Tarefa grande está sendo quebrada em blocos internos. | Decomposer | `execution_ready`, `needs_user_approval`, `blocked`, `cancelled` | Não |
| `execution_ready` | Ordem, dependências e executores foram definidos. | Execution Coordinator | `executing`, `blocked`, `cancelled` | Não |
| `executing` | Agentes/executores estão realizando trabalho técnico. | Execution Coordinator | `integrating`, `needs_fix`, `blocked`, `cancelled` | Não |
| `integrating` | Resultados parciais estão sendo integrados em uma entrega única. | Execution Coordinator | `reviewing`, `needs_fix`, `blocked`, `cancelled` | Não |
| `reviewing` | Resultado está sendo comparado contra briefing e plano. | Reviewer | `needs_fix`, `ready_for_delivery`, `blocked`, `needs_user_approval` | Não |
| `needs_fix` | Falha objetiva foi encontrada e pode ser corrigida dentro do escopo. | Reviewer/Fix Policy | `fixing`, `blocked`, `max_iterations_reached`, `cancelled` | Não |
| `fixing` | Correção controlada está em andamento. | Fix Agent/Coordinator | `integrating`, `reviewing`, `blocked`, `max_iterations_reached`, `cancelled` | Não |
| `ready_for_delivery` | Tarefa passou pela revisão e está pronta para entrega ao usuário. | ForgeDesk | `delivering`, `cancelled` | Não |
| `delivering` | ForgeDesk está preparando resumo, Git/PR quando aplicável e resposta final. | Release Agent | `delivered`, `blocked` | Não |
| `delivered` | Entrega concluída e comunicada ao usuário. | ForgeDesk | Nenhum | Sim |
| `blocked` | Tarefa não pode avançar com segurança ou faltam condições externas. | ForgeDesk | Nenhum sem nova ação | Sim |
| `max_iterations_reached` | Limite de tentativas de correção foi atingido. | ForgeDesk | Nenhum sem nova ação | Sim |
| `cancelled` | Tarefa cancelada por usuário, política ou decisão operacional. | Usuário/ForgeDesk | Nenhum | Sim |

## Gate Decision Status

Gates não são etapas visuais obrigatórias. São decisões internas que controlam avanço.

Todo gate deve produzir uma decisão objetiva.

| Decisão | Significado |
| --- | --- |
| `pass` | Pode avançar para a próxima etapa. |
| `ask_user` | Precisa de resposta do usuário antes de avançar. |
| `approve_required` | Precisa de confirmação explícita antes de seguir. |
| `decompose` | Precisa quebrar a tarefa em blocos internos. |
| `execute` | Pode iniciar execução técnica. |
| `review` | Resultado técnico deve ser revisado antes de aceitar. |
| `fix` | Há falha objetiva corrigível dentro do escopo. |
| `block` | Não há avanço seguro no estado atual. |
| `cancel` | Fluxo encerrado por cancelamento. |

## Gates Oficiais

| Gate | Objetivo | Saídas Possíveis |
| --- | --- | --- |
| `qualification` | Verificar se a intenção é clara o suficiente. | `pass`, `ask_user`, `block`, `cancel` |
| `briefing` | Consolidar escopo, objetivo, limites e critérios de aceite. | `pass`, `ask_user`, `approve_required`, `block` |
| `risk` | Avaliar risco técnico, dependências externas e ações sensíveis. | `pass`, `approve_required`, `block` |
| `decomposition` | Decidir se a tarefa deve ser quebrada internamente. | `pass`, `decompose`, `block` |
| `execution_strategy` | Definir ordem, dependências e especialistas envolvidos. | `pass`, `approve_required`, `block` |
| `scope_control` | Detectar desvio de escopo durante a execução. | `pass`, `ask_user`, `fix`, `block` |
| `incremental_validation` | Validar blocos internos antes da integração final. | `pass`, `fix`, `block` |
| `integration` | Verificar se os blocos funcionam como uma entrega única. | `pass`, `fix`, `block` |
| `review` | Comparar resultado final contra briefing e plano. | `pass`, `fix`, `ask_user`, `block` |
| `delivery` | Preparar resposta final, evidências e ações Git/PR quando aplicável. | `pass`, `approve_required`, `block` |
| `memory` | Registrar decisões úteis para tarefas futuras. | `pass`, `block` |

## Execution Status

`Execution` representa uma operação técnica interna. Pode ser realizada por agente próprio, runtime local ou executor externo.

Estados sugeridos para execução técnica:

| Estado | Significado | Terminal |
| --- | --- | --- |
| `created` | Operação registrada. | Não |
| `queued` | Operação aguardando execução. | Não |
| `running` | Operação em andamento. | Não |
| `completed` | Operação terminou sem erro técnico conhecido. | Sim |
| `failed` | Operação falhou tecnicamente. | Sim |
| `cancelled` | Operação cancelada. | Sim |
| `unknown` | Estado externo não pôde ser determinado. | Sim |

Regra obrigatória:

```text
Execution.status = completed
```

não pode ser interpretado automaticamente como:

```text
Task.status = delivered
```

A tarefa só pode avançar para `delivered` depois de revisão, integração e entrega final.

## Relação Entre Task E Execution

Uma tarefa pode ter zero, uma ou várias execuções.

Exemplos:

```text
Task simples:
received -> qualifying -> briefing_ready -> planning -> planned -> executing -> reviewing -> delivered

Task grande:
received -> qualifying -> briefing_ready -> planning -> planned -> decomposing -> executing -> integrating -> reviewing -> delivered

Task com falha corrigível:
executing -> integrating -> reviewing -> needs_fix -> fixing -> reviewing -> delivered

Task bloqueada:
qualifying -> blocked
risk -> blocked
reviewing -> blocked
```

## Diferença Entre Pergunta, Planejamento E Execução

Perguntas ao usuário não são execução técnica.

Planejamento não é execução técnica.

Review não é execução técnica.

Essas etapas pertencem à tarefa e aos gates.

Execuções técnicas são apenas ações internas usadas quando a tarefa chega ao ponto de implementação, validação, correção ou release operacional.

## Regra Sobre Execuções Externas

O ForgeDesk pode usar executores externos, mas nenhum executor externo controla o ciclo de vida da tarefa.

Executores externos podem informar:

- status técnico;
- logs;
- erros;
- arquivos alterados;
- comandos executados;
- resultado parcial.

O ForgeDesk decide:

- se o resultado atende ao briefing;
- se precisa de review;
- se precisa de fix;
- se está bloqueado;
- se pode ser entregue.

## Estados Legados

O modelo antigo misturava estados de execução com estados do fluxo do produto.

| Conceito Antigo | Interpretação Nova |
| --- | --- |
| `ASKED` | Decisão ou evento dentro de `qualification`/`briefing`; não é status principal de tarefa. |
| `PLANNED` | Equivale a `planned`, mas agora pertence à `Task`. |
| `BUILD_RUNNING` | Equivale a `executing` na `Task` e `running` em uma `Execution`. |
| `BUILD_DONE` | Não é aprovação; vira `integrating` ou `reviewing`. |
| `REVIEW_RUNNING` | Equivale a `reviewing`. |
| `FIX_RUNNING` | Equivale a `fixing`. |
| `PASSED` | Equivale a `ready_for_delivery`, não necessariamente `delivered`. |
| `FINAL_REPORT` | Pertence a `delivering` e ao resultado final da tarefa. |

## Regra Final

O ForgeDesk não mede sucesso pela conclusão de um executor.

O ForgeDesk mede sucesso quando uma tarefa:

1. foi entendida;
2. teve briefing suficiente;
3. foi planejada;
4. foi executada ou deliberadamente não executada;
5. foi revisada contra o briefing;
6. teve resultado entregue de forma clara ao usuário.
