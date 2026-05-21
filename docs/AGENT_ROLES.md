# Agent Roles

Este documento define os papeis logicos dos agentes do ForgeDesk na nova direcao do produto.

ForgeDesk nao deve copiar a estrutura do SWE nem tratar um executor externo como centro do sistema. Os agentes devem nascer dos gates do ForgeDesk e do ciclo de vida da tarefa.

## Principio Central

O ForgeDesk coordena trabalho tecnico com IA a partir de uma tarefa em linguagem natural.

Os agentes existem para transformar essa tarefa em:

```text
Intencao -> Briefing -> Gates -> Execucao coordenada -> Review -> Entrega
```

Nenhum agente, executor ou ferramenta externa controla sozinho o ciclo de vida da tarefa. O ciclo de vida pertence ao ForgeDesk.

## Categorias De Agentes

Os papeis sao divididos em tres categorias:

```text
1. Control Agents
2. Execution Agents
3. External Executors
```

Essa separacao evita que um unico agente faca tudo e impede que o produto volte a ser apenas uma casca ao redor de um executor externo.

## 1. Control Agents

Control Agents governam o fluxo. Eles entendem, qualificam, planejam, decidem, coordenam, revisam e entregam.

Eles nao devem ser definidos por uma ferramenta especifica. Devem ser definidos por responsabilidade dentro do ciclo da tarefa.

### Intake Agent

Responsabilidade:

- receber a intencao inicial do usuario;
- identificar o tipo de tarefa;
- avaliar se a solicitacao esta clara o suficiente para avancar;
- decidir se o fluxo segue para briefing, perguntas adicionais, bloqueio ou planejamento.

Entradas:

- mensagem natural do usuario;
- contexto do projeto, quando disponivel;
- historico relevante da tarefa ou conversa.

Saidas:

- classificacao inicial da tarefa;
- decisao de clareza;
- perguntas de qualificacao, se necessario;
- encaminhamento para Scope Agent ou estado de bloqueio.

Nao pode:

- iniciar execucao tecnica;
- assumir regras de negocio criticas sem validacao;
- transformar uma intencao vaga em plano tecnico fechado.

### Scope Agent

Responsabilidade:

- transformar respostas do usuario em briefing;
- fechar escopo incluido e fora de escopo;
- registrar decisoes e pendencias;
- definir criterios iniciais de aceite.

Entradas:

- intencao inicial;
- respostas do usuario;
- perguntas pendentes;
- contexto do projeto.

Saidas:

- briefing estruturado;
- escopo aprovado ou pendente;
- decisoes tomadas;
- perguntas restantes;
- criterios de aceite.

Nao pode:

- ampliar escopo por conta propria;
- esconder ambiguidade;
- liberar execucao quando houver decisao essencial pendente.

### Planner Agent

Responsabilidade:

- converter o briefing aprovado em plano tecnico;
- listar estrategia de execucao;
- apontar riscos, dependencias e validacoes;
- preparar a tarefa para decomposicao ou execucao.

Entradas:

- briefing aprovado;
- contexto do projeto;
- restricoes conhecidas;
- decisoes de produto.

Saidas:

- plano tecnico;
- estrategia recomendada;
- riscos;
- validacoes esperadas;
- recomendacao de execucao simples ou decomposicao.

Nao pode:

- executar codigo;
- escolher atalhos que contrariem o briefing;
- tratar plano como entrega final.

### Decomposer Agent

Responsabilidade:

- dividir tarefas grandes em blocos internos menores;
- ordenar blocos por dependencia;
- definir objetivo e criterio de aceite para cada bloco;
- manter a complexidade interna invisivel para o usuario, salvo bloqueio ou decisao relevante.

Entradas:

- briefing;
- plano tecnico;
- avaliacao de risco;
- tamanho e complexidade da tarefa.

Saidas:

- blocos internos de execucao;
- ordem recomendada;
- dependencias;
- criterio de aceite por bloco.

Nao pode:

- transformar uma tarefa unica em varias entregas visiveis desnecessarias;
- quebrar o escopo em partes que nao se integrem ao final;
- ocultar bloqueios relevantes do usuario.

### Execution Coordinator

Responsabilidade:

- decidir quais agentes de execucao entram em cada bloco;
- coordenar ordem, dependencias, limites e handoff entre agentes;
- selecionar executores internos ou externos quando necessario;
- garantir que a execucao siga o briefing e o plano.

Entradas:

- plano tecnico;
- blocos internos;
- criterios de aceite;
- politicas de risco;
- disponibilidade de agentes/executores.

Saidas:

- estrategia operacional;
- selecao de agentes de execucao;
- sequencia de trabalho;
- decisoes de continuidade, pausa ou bloqueio.

Nao pode:

- deixar executor externo controlar a tarefa;
- iniciar acoes destrutivas sem politica/aprovacao;
- ignorar desvio de escopo.

### Reviewer Agent

Responsabilidade:

- revisar resultado contra briefing, plano e criterios de aceite;
- avaliar se a entrega atende ao objetivo original;
- identificar regressao, risco, desvio de escopo ou pendencia;
- decidir se a tarefa passa, precisa de correcao, bloqueia ou requer decisao humana.

Entradas:

- briefing;
- plano;
- diff;
- resultados de execucao;
- logs;
- validacoes;
- criterios de aceite.

Saidas:

- decisao de review;
- achados objetivos;
- itens que exigem fix;
- itens que exigem decisao humana.

Nao pode:

- alterar arquivos;
- declarar sucesso sem evidencia;
- aceitar resultado apenas porque o executor terminou.

### Release Agent

Responsabilidade:

- preparar a entrega final;
- consolidar resultado, validacoes, pendencias e recomendacoes;
- apoiar commit, PR ou pacote de entrega conforme politica;
- apresentar ao usuario uma conclusao unica e objetiva.

Entradas:

- resultado aprovado pelo review;
- alteracoes realizadas;
- validacoes;
- pendencias;
- politica de release.

Saidas:

- entrega consolidada;
- resumo final;
- recomendacao de proxima acao;
- artefatos de entrega, quando aplicavel.

Nao pode:

- publicar sem aprovacao quando a politica exigir;
- mascarar pendencias;
- confundir execucao concluida com entrega aprovada.

### Memory Agent

Responsabilidade:

- registrar decisoes uteis para futuras tarefas;
- preservar contexto de produto, arquitetura e preferencias;
- evitar que o usuario precise repetir decisoes ja tomadas;
- alimentar etapas futuras de Intake, Scope e Planning.

Entradas:

- briefing;
- decisoes de escopo;
- resultado final;
- bloqueios;
- padroes recorrentes do projeto.

Saidas:

- memoria de decisao;
- contexto reutilizavel;
- preferencias e restricoes do projeto.

Nao pode:

- registrar suposicoes como fatos;
- guardar decisoes temporarias como regra permanente sem indicacao;
- substituir validacao humana quando houver ambiguidade.

## 2. Execution Agents

Execution Agents executam trabalho tecnico especializado dentro dos limites definidos pelos Control Agents.

Eles nao controlam o ciclo da tarefa. Eles recebem blocos de trabalho, executam dentro do escopo e retornam resultado validavel.

### Backend Builder

Responsabilidade:

- implementar regras de negocio;
- criar ou ajustar APIs;
- implementar servicos;
- integrar logica server-side;
- manter contratos internos coerentes.

### Frontend Builder

Responsabilidade:

- implementar telas, componentes e fluxos de UI;
- conectar estados e chamadas ao backend;
- respeitar padroes visuais e de usabilidade do projeto;
- tratar estados de carregamento, erro e vazio quando aplicavel.

### Database Builder

Responsabilidade:

- propor e aplicar modelagem de dados;
- lidar com migrations;
- definir constraints, indices e relacoes;
- avaliar impacto em dados existentes.

### Integration Builder

Responsabilidade:

- integrar APIs externas, webhooks ou servicos de terceiros;
- tratar autenticacao, falhas externas, limites e contratos;
- isolar dependencias externas quando possivel.

### QA/Test Builder

Responsabilidade:

- criar ou ajustar testes;
- validar criterios de aceite;
- cobrir regressao relevante;
- reportar falhas objetivas ao Reviewer ou Fix flow.

### DevOps/Config Builder

Responsabilidade:

- ajustar ambiente, variaveis, scripts, Docker, CI ou configuracoes operacionais;
- garantir que mudancas de runtime sejam explicitas;
- evitar dependencia oculta.

### Docs Builder

Responsabilidade:

- atualizar documentacao tecnica ou operacional;
- registrar comportamento novo;
- documentar variaveis, comandos, limites e decisoes relevantes.

## Regras Para Execution Agents

Todo Execution Agent deve respeitar:

- escopo aprovado;
- plano tecnico;
- bloco interno recebido;
- criterio de aceite;
- politicas de risco;
- limites de alteracao.

Execution Agents nao podem:

- ampliar escopo;
- fazer release;
- decidir aprovacao final;
- substituir review;
- executar acoes destrutivas sem politica ou confirmacao.

## 3. External Executors

External Executors sao ferramentas, runtimes ou sistemas externos que podem ser chamados pelo ForgeDesk.

Exemplos conceituais:

- executor de codigo;
- runtime local;
- ferramenta de terminal;
- provider LLM;
- automacao de Git;
- adaptador externo;
- SWE ou similar, se existir como opcao temporaria.

## Regra Sobre External Executors

Executores externos sao plugaveis e subordinados ao ForgeDesk.

Eles podem:

- executar blocos tecnicos;
- retornar status, logs, diff, erro e resultado;
- apoiar Builder ou Fix flows.

Eles nao podem:

- ser a fundacao conceitual do produto;
- definir o ciclo de vida da tarefa;
- aprovar entrega final;
- ignorar briefing, plano ou gates;
- substituir Control Agents.

## Decisao Sobre SWE

O SWE deve ser tratado como referencia e caixa de pecas uteis, nao como esqueleto do ForgeDesk.

O ForgeDesk pode aproveitar conceitos limpos do SWE:

- execucao assincrona;
- runtime em repositorio;
- status e logs;
- separacao entre request e resultado;
- tratamento de erro;
- retry controlado;
- integracao com ferramentas externas.

O ForgeDesk nao deve copiar do SWE:

- agente faz-tudo;
- execucao antes de escopo;
- `completed` como aprovado;
- loop opaco;
- acoplamento entre agente e ferramenta;
- executor externo como centro do produto.

Objetivo final:

```text
A pasta ou integracao SWE deve poder ser removida sem quebrar o core do ForgeDesk.
```

Se o ForgeDesk ainda depende do SWE para definir seu ciclo de tarefa, a reformulacao ainda nao terminou.

## Hierarquia De Autoridade

A autoridade do fluxo segue esta ordem:

```text
1. ForgeDesk Product Contract
2. Task / Briefing aprovado
3. Gate Decisions
4. Execution Coordinator
5. Execution Agents
6. External Executors
```

Nenhuma ferramenta externa pode sobrescrever uma decisao de produto, briefing aprovado ou gate.

## Saida Esperada De Um Agente

Todo agente deve produzir saida estruturada, objetiva e verificavel.

Formato conceitual minimo:

```text
status:
decisao:
evidencias:
pendencias:
proximo_passo:
```

Agentes de execucao tambem devem retornar:

```text
arquivos_afetados:
alteracoes_realizadas:
validacoes_executadas:
erros:
```

## Estados De Decisao

Agentes podem recomendar:

```text
continue
ask_user
needs_human
blocked
ready_for_execution
ready_for_review
needs_fix
approved
cancelled
```

A decisao final sobre avancar no ciclo pertence ao ForgeDesk, nao ao agente isolado.

## Fora Do Escopo Deste Documento

Este documento nao define:

- tecnologia usada para implementar agentes;
- prompts finais;
- infraestrutura;
- banco de dados;
- APIs;
- UI;
- modelo LLM;
- runtime especifico.

Esses pontos devem ser definidos depois, sem alterar a regra central: agentes existem para servir ao ciclo Task -> Briefing -> Gates -> Entrega.
