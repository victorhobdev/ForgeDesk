# Loop Policy

Este documento define a politica de loops do ForgeDesk no fluxo centrado em tarefa.

Loop nao significa apenas repetir build/fix. Loop e qualquer ciclo controlado em que o ForgeDesk decide continuar, perguntar, corrigir, bloquear ou entregar.

## Principio Central

O ForgeDesk controla todos os loops.

Agentes e executores podem sugerir, executar e reportar. Eles nao decidem sozinhos que a tarefa terminou.

Regra:

```text
Executor finished != Task approved
```

## Tipos De Loop

### 1. Loop De Qualificacao

Ocorre quando a tarefa inicial esta vaga.

Objetivo:

- obter informacoes suficientes;
- reduzir ambiguidade;
- fechar escopo;
- evitar execucao prematura.

Saidas possiveis:

```text
briefing_ready
ask_user
needs_human
blocked
cancelled
```

### 2. Loop De Planejamento

Ocorre quando o briefing existe, mas o plano ainda nao e seguro ou completo.

Objetivo:

- definir estrategia;
- identificar riscos;
- decidir se precisa decompor;
- apontar dependencias;
- definir criterios de aceite.

Saidas possiveis:

```text
planned
needs_human
blocked
ready_for_execution
```

### 3. Loop De Decomposicao

Ocorre quando a tarefa e grande, multi-area ou arriscada.

Objetivo:

- quebrar execucao em blocos menores;
- ordenar por dependencia;
- manter uma unica tarefa para o usuario;
- evitar que agentes executem tudo como um bloco opaco.

Saidas possiveis:

```text
execution_blocks_ready
needs_human
blocked
```

### 4. Loop De Execucao E Review

Ocorre quando blocos tecnicos sao executados e avaliados.

Objetivo:

- executar bloco;
- coletar resultado;
- revisar contra briefing/plano;
- corrigir falha objetiva;
- integrar resultado parcial.

Saidas possiveis:

```text
continue
needs_fix
ready_for_integration
blocked
max_iterations_reached
needs_human
```

### 5. Loop De Correcao

Ocorre quando review, teste, validacao ou execucao encontram falha corrigivel.

Objetivo:

- corrigir a menor parte necessaria;
- nao reabrir escopo;
- preservar criterio de aceite;
- evitar repeticao infinita.

Saidas possiveis:

```text
fixed
needs_review
blocked
max_iterations_reached
needs_human
```

### 6. Loop De Entrega

Ocorre quando a tarefa parece pronta, mas ainda precisa consolidar review, pendencias e release.

Objetivo:

- verificar se a tarefa atende ao briefing;
- consolidar validacoes;
- preparar entrega;
- registrar memoria;
- decidir se pode encerrar.

Saidas possiveis:

```text
delivered
needs_fix
needs_human
blocked
```

## Limite De Iteracoes

O limite padrao recomendado e `max_iterations = 3` para loops de execucao/fix.

Esse limite nao deve ser aplicado cegamente ao loop de qualificacao, porque perguntas de escopo podem variar. Ainda assim, o ForgeDesk deve evitar interrogatorio infinito.

Quando o limite for atingido:

```text
Task.status = max_iterations_reached
```

ou

```text
Task.status = needs_human
```

dependendo do motivo.

## Falha Corrigivel

Uma falha e corrigivel quando:

- ha erro objetivo;
- ha evidencia reproduzivel;
- o escopo da correcao e pequeno;
- nao exige mudanca de requisito;
- nao exige credencial ausente;
- nao exige acao destrutiva;
- nao depende de decisao de produto;
- pode ser corrigida dentro do briefing.

Exemplos:

- teste falhou por import ausente;
- validacao falhou por regra mal implementada;
- review encontrou desvio pequeno;
- endpoint retorna erro tratavel;
- UI nao cobre estado vazio previsto.

Resultado permitido:

```text
acionar Fix Agent ou Execution Agent apropriado
```

## Falha Nao Corrigivel Automaticamente

Uma falha nao deve gerar fix automatico quando:

- falta credencial;
- falta servico externo;
- ha conflito de requisito;
- ha risco destrutivo;
- a correcao muda arquitetura fora do escopo;
- o usuario precisa decidir;
- a mesma falha se repete;
- o limite de iteracoes foi atingido;
- a tarefa ficou maior que o briefing aprovado.

Saidas permitidas:

```text
needs_human
blocked
max_iterations_reached
```

## Controle De Escopo Durante Loop

Todo loop deve ser comparado contra o briefing.

Se um agente ou executor tentar resolver algo fora do escopo, o ForgeDesk deve:

```text
1. interromper;
2. registrar desvio;
3. reduzir ao escopo aprovado;
4. pedir aprovacao se a mudanca for relevante.
```

Exemplo:

```text
Pedido: adicionar rastreamento de Correios.
Desvio: refatorar todo o modulo de pedidos.
Acao: bloquear ou pedir aprovacao antes de seguir.
```

## Criterios De Parada

### Parar Como Entregue

A tarefa pode parar como entregue quando:

- briefing foi atendido;
- criterios de aceite foram verificados;
- review aprovou;
- pendencias foram registradas;
- entrega final foi consolidada.

### Parar Como Bloqueada

A tarefa deve parar como bloqueada quando:

- uma dependencia externa impede progresso;
- nao ha acao automatica segura;
- ha risco tecnico alto;
- ha conflito nao resolvido;
- o executor nao consegue avancar com evidencias suficientes.

### Parar Como Needs Human

A tarefa deve parar aguardando humano quando:

- ha decisao de produto;
- ha ambiguidade relevante;
- ha aprovacao necessaria;
- ha risco destrutivo;
- ha custo externo;
- ha mudanca de escopo;
- ha credencial ausente.

### Parar Como Max Iterations Reached

A tarefa deve parar quando:

- o limite configurado foi atingido;
- a falha persiste;
- continuar aumentaria risco ou custo;
- nao ha nova evidencia para justificar outra tentativa.

## Acoes Destrutivas

Acoes destrutivas exigem aprovacao explicita ou politica formal.

Exemplos:

- apagar arquivos;
- remover dados;
- resetar branch;
- force push;
- sobrescrever alteracoes locais;
- alterar schema com perda de dados;
- abrir PR automatico;
- publicar release;
- executar scripts fora do projeto;
- expor credenciais ou dados sensiveis.

## O Que Deve Ser Registrado

Cada loop relevante deve registrar:

```text
motivo:
entrada:
decisao:
acao_executada:
resultado:
evidencias:
proximo_estado:
```

Loops de execucao/fix tambem devem registrar:

```text
bloco:
agente:
executor:
arquivos_afetados:
validacoes:
erros:
```

## Relacao Com Agentes

Control Agents decidem o loop.

Execution Agents executam dentro dos limites.

External Executors apenas reportam resultado.

Nenhum executor externo pode iniciar retry, fix ou release fora da politica do ForgeDesk.

## Regra Final

Loop existe para aumentar confiabilidade, nao para esconder incerteza.

Se o ForgeDesk nao consegue explicar por que esta repetindo uma etapa, ele deve parar e pedir decisao humana.
