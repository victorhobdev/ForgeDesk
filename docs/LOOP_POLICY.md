# Loop Policy

Este documento define a politica alvo para loops de build, teste, review e fix.

Estado atual do repo: nao foi encontrado um loop formal com `max_iterations` persistido. A politica abaixo deve orientar a implementacao incremental.

## Regra Geral

O ForgeDesk controla o loop. O executor pode reportar sucesso, falha, diff e logs, mas nao decide sozinho que a tarefa terminou.

## Limite Padrao

`max_iterations` padrao: 3.

Uma iteracao inclui:

1. tentativa de Build ou Fix;
2. coleta de status/logs;
3. validacao/review;
4. decisao de passar, bloquear ou tentar novo fix.

## Falha Corrigivel

Uma falha e corrigivel quando:

- ha erro reproduzivel;
- ha diff ou comando associado;
- o escopo da correcao e pequeno;
- nao exige decisao de produto;
- nao exige credencial ausente;
- nao exige acao destrutiva sem aprovacao.

Exemplos:

- teste falhou por erro claro de codigo;
- build falhou por import ausente;
- review apontou regressao objetiva;
- endpoint retorna erro tratavel.

Resultado permitido: acionar FIX.

## Blocker

Uma falha vira `BLOCKED` ou `NEEDS_HUMAN` quando:

- a mesma falha se repete;
- falta credencial, servico externo ou permissao;
- ha conflito de requisito;
- a correcao exigiria alterar arquitetura fora do escopo;
- ha risco destrutivo;
- o limite de iteracoes foi atingido.

## Criterios De Parada

Parar com `PASSED` quando:

- build/test/review necessarios passaram;
- diff esta dentro do escopo;
- relatorio final foi gerado.

Parar com `BLOCKED` quando:

- a falha impede progresso tecnico;
- nao ha acao segura automatica;
- dependencia externa esta indisponivel.

Parar com `MAX_ITERATIONS_REACHED` quando:

- `max_iterations` foi atingido;
- ainda ha falha apos as tentativas permitidas.

Parar com `NEEDS_HUMAN` quando:

- ha decisao de produto;
- ha aprovacao necessaria;
- ha risco de comando destrutivo;
- ha ambiguidade de escopo.

## Acoes Destrutivas

Acoes destrutivas exigem aprovacao ou politica explicita:

- apagar arquivos;
- resetar branch;
- force push;
- sobrescrever alteracoes locais;
- abrir PR automatico;
- executar scripts fora do projeto;
- publicar credenciais ou dados sensiveis.

Git commit, push e PR ja existem como rotas backend com confirmacao; isso nao torna essas acoes automaticas.

