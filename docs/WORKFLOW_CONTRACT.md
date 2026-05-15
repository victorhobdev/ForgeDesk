# Workflow Contract

Este documento define o fluxo oficial alvo para v0.1. O codigo atual implementa Ask e Build; PLAN, REVIEW, FIX e FINAL_REPORT ainda sao contrato/roadmap, salvo pontos especificos ja cobertos por execucoes e Git.

## Fluxo Oficial

```text
ASK
PLAN
BUILD
REVIEW
FIX, se necessario
FINAL_REPORT
```

## ASK

Modo read-only.

Uso:

- duvidas;
- analise inicial;
- explicacao de repo;
- diagnostico;
- resposta rapida sem execucao pesada.

Regras:

- nao altera arquivos;
- nao executa shell;
- nao faz commit/push/PR;
- nao chama `swe-planner.build`;
- deve salvar mensagem do usuario e resposta no chat.

Estado atual:

- endpoint `POST /chats/{chat_id}/ask` existe;
- frontend usa Ask como modo padrao;
- backend suporta `file_paths` opcionais;
- UI atual envia arquivos relativos a partir de um campo simples de contexto;
- quando OmniRoute nao esta configurado, o codigo atual persiste resposta de provider ausente com `provider: null`.

## PLAN

Modo read-only.

Uso:

- gerar plano tecnico antes de execucao;
- listar impacto esperado;
- listar arquivos provaveis;
- listar riscos;
- listar validacoes necessarias.

Regras:

- nao altera arquivos;
- nao chama Build automaticamente;
- deve produzir um plano aprovavel ou descartavel.

Estado atual:

- nao ha endpoint ou estado persistido especifico de PLAN encontrado no repo.

## BUILD

Modo write.

Uso:

- implementar mudanca;
- executar fluxo pesado apenas quando necessario;
- acionar SWE/SWE-AF como executor.

Regras:

- pode alterar codigo via executor;
- deve ser explicitamente escolhido;
- deve seguir plano aprovado ou comando explicito;
- deve criar registro de execucao;
- deve capturar status, payload remoto, erro e resumo final quando disponiveis.

Estado atual:

- Build existe como `safe_run`;
- `ExecutionService` chama `SweAfClient.create_safe_run`;
- `SweAfClient` chama `/api/v1/execute/async/swe-planner.build`;
- banco persiste `executions`.

## REVIEW

Modo read-only ou diff-only.

Uso:

- avaliar se a mudanca cumpre o plano;
- verificar riscos, regressao, testes e escopo;
- decidir se a run passa, falha ou precisa de FIX.

Regras:

- nao altera arquivos;
- deve comparar plano, diff e resultado;
- deve produzir decisao clara.

Estado atual:

- nao ha endpoint ou estado persistido especifico de REVIEW encontrado no repo.
- Git diff/status existem e podem apoiar uma futura review.

## FIX

Modo write.

Uso:

- corrigir falha de build, teste ou review;
- aplicar o menor ajuste necessario.

Regras:

- deve ser acionado por falha objetiva;
- deve respeitar `max_iterations`;
- nao deve reabrir escopo;
- deve registrar motivo e resultado.

Estado atual:

- nao ha endpoint ou estado persistido especifico de FIX encontrado no repo.
- Build/SWE-AF existe e pode ser base tecnica para um futuro FIX.

## FINAL_REPORT

Saida obrigatoria ao fim da run.

Conteudo esperado:

- status final;
- arquivos alterados;
- comandos executados;
- validacoes;
- pendencias;
- motivo de bloqueio, se houver;
- relacao com plano/review.

Estado atual:

- `Execution` tem `final_summary` e `error_message`;
- nao ha documento/artefato padronizado de FINAL_REPORT encontrado no codigo atual.
