# Usage

Este documento descreve a experiencia alvo de uso do ForgeDesk apos o realinhamento do produto.

A documentacao anterior descrevia o uso operacional baseado em `Project -> Chat -> Ask/Build -> Execution -> Git`. Esse fluxo foi arquivado em `legacy/` e nao participa mais do runtime ativo. Durante a transicao, o produto pode ficar incompleto ou quebrado ate o core centrado em tarefa ser reconstruido.

## Principio De Uso

O usuario nao opera o ForgeDesk escolhendo diretamente entre Ask e Build como fluxo principal.

O usuario entrega uma intencao em linguagem natural. O ForgeDesk decide o proximo passo.

Fluxo alvo:

```text
Tarefa -> Briefing -> Gates -> Execucao coordenada -> Review -> Entrega
```

O objetivo do ForgeDesk e transformar uma solicitacao natural em uma tarefa tecnicamente conduzida, com escopo claro, execucao controlada, revisao objetiva e entrega consolidada.

## Experiencia Do Usuario

O uso esperado comeca com uma tarefa.

Exemplo:

```text
Quero adicionar rastreamento de pacotes dos Correios.
```

O ForgeDesk deve avaliar a tarefa e decidir uma das acoes:

```text
- perguntar mais para fechar escopo;
- consolidar briefing;
- gerar plano tecnico;
- decompor internamente a execucao;
- acionar agentes;
- pedir aprovacao humana;
- bloquear por risco ou inviabilidade;
- entregar resultado final.
```

O usuario nao precisa saber quantos agentes, blocos internos ou executores foram usados. Essa complexidade pertence ao ForgeDesk.

## Fluxo Principal

### 1. Selecionar Ou Registrar Projeto

O projeto representa o repositorio onde o trabalho sera conduzido.

O usuario deve selecionar ou registrar um projeto antes de abrir uma tarefa. O projeto fornece contexto, arquivos, historico, padroes e limites para os agentes.

### 2. Criar Uma Tarefa

A tarefa e a unidade central do ForgeDesk.

Uma tarefa nasce de uma mensagem natural do usuario, mas nao deve ser tratada como apenas uma mensagem de chat.

Exemplos de tarefa:

```text
Adicionar rastreamento de pacotes dos Correios.

Corrigir erro de validacao no cadastro de clientes.

Criar tela administrativa para gerenciar cupons.

Revisar por que o fluxo de login falha em producao.
```

### 3. Qualificacao Inicial

O ForgeDesk avalia se a tarefa esta clara o suficiente.

Se estiver vaga, o sistema faz perguntas.

Exemplo:

```text
Antes de planejar a execucao, preciso fechar algumas decisoes:

1. O rastreamento sera apenas dos Correios ou deve considerar outras transportadoras?
2. Quem visualizara o rastreamento: cliente, administrador ou ambos?
3. O codigo de rastreio sera cadastrado manualmente ou vira de outro sistema?
4. A primeira versao precisa mostrar apenas status atual ou historico completo?
5. Deve haver notificacao quando o status mudar?
```

Regra:

```text
O ForgeDesk nao inicia execucao autonoma sobre uma intencao vaga.
```

### 4. Briefing

Quando as informacoes forem suficientes, o ForgeDesk consolida o briefing.

O briefing deve deixar claro:

```text
- objetivo;
- escopo incluido;
- fora de escopo;
- usuarios afetados;
- regras e excecoes;
- integracoes;
- criterios de aceite;
- pendencias;
- riscos conhecidos.
```

O briefing e o contrato da tarefa. As etapas seguintes devem respeitar esse contrato.

### 5. Gates

O ForgeDesk usa gates para decidir se a tarefa pode avancar.

Gates principais:

```text
1. Qualificacao
2. Decomposicao
3. Viabilidade e risco
4. Estrategia de execucao
5. Selecao de agentes
6. Controle de desvio de escopo
7. Validacao incremental
8. Integracao final
9. Review contra briefing
10. Entrega e relatorio
11. Memoria de decisao
```

Os gates sao internos ao ForgeDesk. O usuario so deve ser interrompido quando houver ambiguidade, risco, decisao de produto, bloqueio ou aprovacao necessaria.

### 6. Decomposicao Interna

Tarefas grandes nao devem ser executadas como um unico bloco.

O ForgeDesk pode dividir a tarefa internamente em partes menores, por exemplo:

```text
- modelagem de dados;
- backend;
- frontend;
- integracao externa;
- tratamento de erro;
- testes;
- documentacao;
- review;
- entrega.
```

Essa divisao e operacional. O usuario continua acompanhando uma unica tarefa.

### 7. Execucao Coordenada

O ForgeDesk escolhe quais agentes devem atuar.

Exemplos de agentes possiveis:

```text
- Intake Agent;
- Scope Agent;
- Planner Agent;
- Decomposer Agent;
- Execution Coordinator;
- Backend Builder;
- Frontend Builder;
- Database Builder;
- Integration Builder;
- QA/Test Builder;
- Reviewer Agent;
- Fix Agent;
- Release Agent;
- Memory Agent.
```

O usuario nao precisa escolher esses agentes manualmente no fluxo comum. A selecao pertence ao ForgeDesk.

### 8. Review

A conclusao de uma execucao tecnica nao significa que a tarefa foi aprovada.

Regra:

```text
Execution completed != Task approved
```

O ForgeDesk deve revisar o resultado contra:

```text
- briefing;
- plano;
- criterios de aceite;
- diff;
- validacoes;
- riscos;
- pendencias.
```

Se houver falha objetiva, o ForgeDesk pode acionar correcao ou pedir decisao humana.

### 9. Entrega

A entrega deve ser consolidada.

O usuario deve receber um resumo objetivo:

```text
- o que foi feito;
- o que foi alterado;
- o que foi validado;
- o que ficou fora do escopo;
- pendencias;
- bloqueios, se houver;
- proxima acao recomendada.
```

O ForgeDesk pode ter executado varios blocos internamente, mas a experiencia final deve ser uma conclusao unica da tarefa.

## O Que O Usuario Deve Ver

O usuario deve ver:

```text
- tarefa atual;
- perguntas de escopo quando necessarias;
- briefing consolidado;
- plano resumido;
- estado da tarefa;
- bloqueios ou decisoes pendentes;
- resultado final.
```

O usuario nao precisa ver por padrao:

```text
- cada sub-bloco interno;
- detalhes de handoff entre agentes;
- logs extensos;
- selecao tecnica de executor;
- repeticoes internas de fix/review;
- tentativa individual de cada agente.
```

Esses detalhes podem existir em modo avancado, auditoria ou debug.

## Estados Visiveis Da Tarefa

Estados conceituais da tarefa:

```text
received
qualifying
briefing_ready
planned
executing
reviewing
fixing
ready_for_delivery
delivered
blocked
needs_human
cancelled
```

Esses estados representam o ciclo da tarefa, nao o status de uma execucao tecnica isolada.

## Ask E Build No Novo Fluxo

Ask e Build deixam de ser o caminho principal da experiencia do usuario.

Eles podem continuar existindo como mecanismos internos ou modo avancado.

### Ask

Ask pode ser usado internamente para:

```text
- intake;
- entendimento inicial;
- leitura de contexto;
- analise read-only;
- apoio ao planejamento.
```

Ask nao deve ser apresentado como decisao principal do usuario no fluxo comum.

### Build

Build deixa de significar "o usuario escolheu executar".

Build passa a ser uma etapa tecnica acionada pelo ForgeDesk quando:

```text
- o briefing esta suficiente;
- o plano permite execucao;
- os gates necessarios foram aprovados;
- os riscos foram aceitos;
- os agentes apropriados foram selecionados.
```

## Git E Release

Acoes Git permanecem subordinadas ao fluxo da tarefa.

Read-only pode apoiar review e entrega:

```text
- status;
- diff;
- arquivos alterados.
```

Write actions exigem politica e confirmacao quando aplicavel:

```text
- commit;
- pull/rebase;
- push;
- PR;
- publish/release.
```

Nenhuma acao de release deve ocorrer apenas porque um executor terminou.

## SWE E Executores Externos

SWE ou qualquer executor externo nao e o produto.

Executores externos podem ser usados como ferramentas subordinadas ao ForgeDesk, mas nao controlam:

```text
- ciclo de vida da tarefa;
- briefing;
- gates;
- aprovacao final;
- entrega;
- memoria de decisao.
```

Durante o realinhamento, dependencias antigas de SWE podem ser removidas ou quebradas. Isso e aceitavel se o objetivo for reconstruir o core do ForgeDesk em torno de tarefa, briefing, gates e agentes proprios.

## Exemplo Completo

Entrada:

```text
Quero adicionar rastreamento de pacotes dos Correios.
```

ForgeDesk:

```text
1. Detecta tarefa ampla.
2. Pergunta sobre escopo.
3. Consolida briefing.
4. Define se e MVP ou versao completa.
5. Decompoe internamente.
6. Escolhe agentes necessarios.
7. Executa por blocos.
8. Revisa contra briefing.
9. Corrige se necessario.
10. Entrega resumo final.
```

Entrega esperada:

```text
Funcionalidade de rastreamento implementada e revisada.

Incluido:
- cadastro de codigo de rastreio no pedido;
- consulta de status;
- exibicao do historico basico;
- tratamento de codigo invalido;
- tratamento de falha externa.

Fora do escopo:
- notificacoes automaticas;
- outras transportadoras.

Validacoes:
- pedido com codigo valido;
- pedido sem codigo;
- codigo invalido;
- indisponibilidade do servico externo.

Proxima acao:
validar fluxo em ambiente local/homologacao.
```

## Regras De Uso

- O usuario fornece objetivo, nao microgerencia agentes.
- O ForgeDesk pergunta quando o escopo estiver incompleto.
- O ForgeDesk pode decompor internamente sem expor complexidade.
- O ForgeDesk nao executa tarefas vagas.
- O ForgeDesk nao confunde execucao concluida com tarefa aprovada.
- O ForgeDesk entrega uma conclusao consolidada.
- O ForgeDesk registra decisoes uteis para tarefas futuras.

## Fora Do Escopo Deste Documento

Este documento nao define:

- comandos de setup;
- schema de banco;
- endpoints;
- prompts;
- UI final;
- implementacao dos agentes;
- runtime definitivo;
- estrategia de migracao do codigo antigo.

Esses pontos devem ser tratados em documentos proprios.
