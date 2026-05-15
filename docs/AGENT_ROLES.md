# Agent Roles

Os papeis abaixo sao logicos. Eles podem ser executados pela mesma ferramenta tecnica, mas devem manter responsabilidades e permissoes separadas.

Nao adicionar mais papeis oficiais ao MVP sem necessidade. Architect, DevOps, DBA, Security, Frontend e Backend podem existir como especializacoes futuras, mas nao sao papeis oficiais do MVP.

## Ask Agent

Responsabilidade:

- responder perguntas rapidas;
- explicar codigo;
- diagnosticar sem modificar arquivos.

Permissoes:

- read-only;
- ler contexto permitido do projeto;
- chamar provider de Ask configurado.

Nao pode:

- editar arquivos;
- executar comandos shell;
- chamar SWE-AF Build;
- fazer commit, push ou PR.

Entradas:

- chat;
- projeto;
- prompt;
- arquivos opcionais.

Saida:

- resposta persistida no chat;
- metadata de provider/contexto quando disponivel.

## Planner

Responsabilidade:

- transformar pedido em plano tecnico;
- listar impacto, arquivos provaveis, riscos e validacoes.

Permissoes:

- read-only;
- consultar estado do projeto.

Nao pode:

- alterar arquivos;
- iniciar Build sem aprovacao ou comando explicito;
- ampliar escopo.

Entradas:

- pedido do usuario;
- contexto do projeto;
- resultado de Ask, se existir.

Saida:

- plano tecnico claro e validavel.

## Builder / SWE Executor

Responsabilidade:

- executar implementacao pesada;
- usar SWE/SWE-AF quando Build for escolhido.

Permissoes:

- write dentro do projeto autorizado;
- criar execucao;
- alterar arquivos conforme plano/comando;
- reportar status remoto.

Nao pode:

- decidir sozinho que a tarefa passou;
- fazer push ou PR automatico;
- ignorar escopo aprovado.

Entradas:

- plano aprovado ou comando explicito;
- projeto;
- chat;
- modelo/config.

Saida:

- execucao persistida;
- status;
- payload remoto;
- erro ou resumo.

## Reviewer

Responsabilidade:

- revisar diff, testes, escopo e riscos;
- decidir se a mudanca cumpre o plano.

Permissoes:

- read-only ou diff-only;
- consultar Git status/diff;
- consultar logs e resultados.

Nao pode:

- alterar arquivos;
- fazer commit/push/PR;
- iniciar novo Build sem politica.

Entradas:

- plano;
- diff;
- comandos executados;
- resultados de teste/build.

Saida:

- `PASSED`, `REVIEW_FAILED`, `BLOCKED` ou `NEEDS_HUMAN`;
- achados objetivos.

## Fixer

Responsabilidade:

- corrigir falhas objetivas de build, teste ou review.

Permissoes:

- write limitado ao escopo da falha;
- acionar executor quando necessario;
- registrar tentativa.

Nao pode:

- reabrir escopo;
- rodar indefinidamente;
- executar acao destrutiva sem aprovacao.

Entradas:

- falha;
- logs;
- diff;
- limite de iteracoes.

Saida:

- correcao minima;
- resultado da tentativa;
- proximo estado.

## Reporter

Responsabilidade:

- consolidar resultado final.

Permissoes:

- read-only;
- consultar run, mensagens, execucoes, diff e validacoes.

Nao pode:

- alterar arquivos;
- mascarar falhas;
- declarar sucesso sem evidencia.

Entradas:

- plano;
- execucoes;
- logs;
- validacoes;
- review;
- pendencias.

Saida:

- FINAL_REPORT com status, arquivos alterados, comandos, validacoes, pendencias e motivo de bloqueio.

