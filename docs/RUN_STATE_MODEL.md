# Run State Model

Este documento define o modelo alvo de estado para execucoes controladas pelo ForgeDesk.

Estado atual do codigo: a tabela `executions` persiste status de Build em `created`, `submitted`, `queued`, `running`, `completed`, `failed`, `cancelled` e `unknown`. Os estados abaixo ampliam esse modelo para cobrir Ask, Plan, Review, Fix e relatorio final.

Regra central: o ForgeDesk deve controlar o estado. O executor nao deve decidir sozinho que a tarefa acabou sem validacao/review do ForgeDesk.

| Estado | Significado | Quem Define | Proximos Estados Permitidos | Quando Para |
| --- | --- | --- | --- | --- |
| `CREATED` | Run registrada, sem trabalho iniciado. | ForgeDesk backend | `ASKED`, `PLANNED`, `BUILD_RUNNING`, `CANCELLED` | Nao para. |
| `ASKED` | Pergunta read-only respondida ou registrada. | ForgeDesk backend | `PLANNED`, `BLOCKED`, `NEEDS_HUMAN` | Pode parar se a tarefa era apenas Ask. |
| `PLANNED` | Plano tecnico produzido e pronto para aprovacao/execucao. | Planner controlado pelo ForgeDesk | `BUILD_RUNNING`, `NEEDS_HUMAN`, `CANCELLED` | Para se precisar aprovacao humana. |
| `BUILD_RUNNING` | Executor write esta implementando. | ForgeDesk inicia; executor reporta progresso | `BUILD_DONE`, `BUILD_FAILED`, `CANCELLED` | Nao para. |
| `BUILD_FAILED` | Build falhou antes de resultado utilizavel. | ForgeDesk a partir do executor | `FIX_RUNNING`, `BLOCKED`, `MAX_ITERATIONS_REACHED`, `NEEDS_HUMAN` | Para se falha nao for corrigivel. |
| `BUILD_DONE` | Build concluiu e ha resultado para revisar. | ForgeDesk a partir do executor | `REVIEW_RUNNING`, `PASSED`, `NEEDS_HUMAN` | Pode parar somente se review for dispensada por politica explicita. |
| `REVIEW_RUNNING` | Revisao read-only/diff-only em andamento. | ForgeDesk backend | `PASSED`, `REVIEW_FAILED`, `NEEDS_HUMAN` | Nao para. |
| `REVIEW_FAILED` | Review encontrou falha objetiva. | Reviewer controlado pelo ForgeDesk | `FIX_RUNNING`, `BLOCKED`, `MAX_ITERATIONS_REACHED`, `NEEDS_HUMAN` | Para se nao houver fix seguro. |
| `FIX_RUNNING` | Correcao write em andamento. | ForgeDesk inicia; executor/fixer executa | `BUILD_DONE`, `BUILD_FAILED`, `REVIEW_RUNNING`, `BLOCKED`, `MAX_ITERATIONS_REACHED` | Nao para. |
| `PASSED` | Tarefa passou pelas validacoes definidas. | ForgeDesk backend | Nenhum | Estado terminal. |
| `BLOCKED` | Falha externa ou tecnica impede progresso. | ForgeDesk backend | Nenhum sem intervencao nova | Estado terminal. |
| `MAX_ITERATIONS_REACHED` | Loop atingiu limite configurado. | ForgeDesk backend | Nenhum sem intervencao nova | Estado terminal. |
| `CANCELLED` | Operador cancelou ou politica interrompeu. | Operador ou ForgeDesk backend | Nenhum | Estado terminal. |
| `NEEDS_HUMAN` | Decisao humana e necessaria. | ForgeDesk backend | `PLANNED`, `BUILD_RUNNING`, `FIX_RUNNING`, `CANCELLED` apos acao humana | Para ate resposta humana. |

## Mapeamento Com O Estado Atual

| Estado Alvo | Estado Atual Mais Proximo |
| --- | --- |
| `CREATED` | `created` em `executions.status` |
| `BUILD_RUNNING` | `submitted`, `queued`, `running` |
| `BUILD_DONE` | `completed` |
| `BUILD_FAILED` | `failed`, `unknown` |
| `CANCELLED` | `cancelled` |
| `ASKED` | mensagens `user`/`assistant` com metadata `mode=ask` |
| `PLANNED`, `REVIEW_RUNNING`, `FIX_RUNNING`, `PASSED`, `BLOCKED`, `MAX_ITERATIONS_REACHED`, `NEEDS_HUMAN` | a implementar/formalizar |

