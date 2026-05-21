# ForgeDesk — Direção de Produto, Gates e Estratégia de Agentes

Documento de decisão conceitual para consolidar a direção do ForgeDesk após a revisão do estado atual do projeto e das novas decisões sobre gates, agentes e independência em relação ao SWE.

## 1. Tese do produto

O ForgeDesk pretende ser uma plataforma de coordenação autônoma de trabalho técnico com IA.

O usuário descreve uma tarefa em linguagem natural. O ForgeDesk transforma essa intenção em escopo validado, planejamento, execução coordenada por agentes, revisão e entrega controlada.

A função do ForgeDesk não é apenas chamar um executor. A função principal é controlar o ciclo completo da tarefa.

Frase-guia:

> ForgeDesk transforma uma intenção em uma tarefa validada, conduz a execução por agentes em etapas internas e entrega um resultado revisado contra o briefing aprovado.

## 2. Estado atual versus direção desejada

### Estado atual

Historicamente, antes das rupturas de realinhamento, o projeto funcionava como uma base operacional local:

- cadastro de projetos;
- chats;
- mensagens;
- Ask;
- Build;
- execução;
- Git status/diff;
- commit, pull, push e PR com confirmação.

Esse estado foi arquivado em `legacy/` como referência. Ele não deve ser lido como runtime ativo nem como experiência a preservar.

O centro legado do produto podia ser resumido assim:

```text
Chat -> Ask ou Build -> Execution
```

### Direção desejada

O centro correto do produto deve ser:

```text
Tarefa -> Briefing -> Gates -> Execução coordenada -> Review -> Entrega
```

A mudança principal não é visual. É de modelo de produto.

O ForgeDesk não deve ser guiado por botões como Ask ou Build no fluxo principal. O usuário entrega uma intenção; o ForgeDesk decide o próximo passo.

Ask, Build, Git, executores e agentes continuam existindo, mas deixam de ser o produto em si. Eles passam a ser mecanismos internos do ForgeDesk.

## 3. Unidade central: tarefa

A unidade central do ForgeDesk deve ser a tarefa.

Não é o chat.
Não é a mensagem.
Não é a execução.

A mensagem é a entrada natural do usuário.
O chat é o espaço de interação.
A execução é uma operação técnica.
A tarefa é o objeto de trabalho que o ForgeDesk precisa conduzir até uma conclusão.

Uma tarefa deve ter:

- objetivo;
- escopo;
- briefing;
- decisões;
- plano;
- estado;
- execuções associadas;
- reviews;
- correções;
- entrega final;
- memória útil.

## 4. Briefing como contrato

O briefing é o contrato entre usuário, ForgeDesk e agentes.

Antes de acionar execução, o ForgeDesk precisa entender se a solicitação está clara o suficiente.

Exemplo de intenção vaga:

```text
Quero inserir rastreamento de pacotes do Correio.
```

Essa frase indica objetivo, mas não fecha escopo.

O ForgeDesk deve descobrir, quando necessário:

- quem usará a funcionalidade;
- onde ela aparecerá;
- o que entra no MVP;
- o que fica fora;
- quais integrações são necessárias;
- quais dados precisam existir;
- quais exceções devem ser tratadas;
- como saber que a entrega está correta.

Regra:

> O ForgeDesk não inicia execução autônoma sobre uma intenção vaga. Ele primeiro transforma a intenção em tarefa executável.

## 5. Gates do ForgeDesk

Os gates são pontos de decisão do ForgeDesk. Eles controlam se a tarefa avança, pergunta mais, bloqueia, decompõe, revisa ou corrige.

Os gates não precisam aparecer todos para o usuário. Muitos são internos.

### Gate 1 — Qualificação

Avalia se a tarefa está clara o suficiente para seguir.

Saídas possíveis:

```text
seguir para planejamento
fazer perguntas de escopo
pedir confirmação
bloquear
cancelar
```

Função: impedir que uma ideia vaga vire execução técnica prematura.

### Gate 2 — Decomposição interna

Avalia se a tarefa é simples ou grande demais para execução única.

Se for grande, o ForgeDesk quebra internamente em blocos menores, ordenados por dependência e risco.

O usuário não precisa sentir essa divisão como várias tarefas separadas. Ele entrega um objetivo e recebe uma conclusão consolidada.

Regra:

> O usuário define o objetivo. O ForgeDesk gerencia a complexidade.

### Gate 3 — Viabilidade e risco

Avalia se a tarefa é segura e viável antes da execução.

Perguntas típicas:

- depende de credencial externa?
- depende de API ou serviço fora do projeto?
- envolve banco, dados sensíveis ou migração?
- pode quebrar fluxo crítico?
- exige decisão de produto?
- exige aprovação humana?

Saídas possíveis:

```text
seguir
pedir confirmação
pedir mais informação
bloquear
```

### Gate 4 — Estratégia de execução

Define a abordagem geral da tarefa.

Exemplos de decisões:

- executar direto ou planejar em mais detalhe;
- começar por backend, frontend, banco ou testes;
- fazer MVP ou versão completa;
- validar a cada bloco ou ao final;
- exigir testes;
- preservar compatibilidade;
- dividir por risco.

### Gate 5 — Seleção de agentes

O ForgeDesk decide quais agentes entram na tarefa.

O usuário não deve escolher manualmente o agente como fluxo padrão. A seleção deve derivar da necessidade da tarefa.

Regra:

> Agente é escolhido pela tarefa, não por preferência arbitrária do usuário.

### Gate 6 — Controle de desvio de escopo

Durante a execução, o ForgeDesk compara o que os agentes estão fazendo com o briefing aprovado.

Se um agente começar a resolver algo fora do escopo, o ForgeDesk deve interromper, corrigir ou pedir aprovação.

Exemplo:

```text
Pedido: adicionar rastreamento dos Correios.
Desvio: agente começa a refatorar todo o módulo de pedidos.
Ação: interromper ou pedir aprovação explícita.
```

### Gate 7 — Validação incremental

Quando uma tarefa é decomposta, cada bloco interno precisa ser validado.

Cada bloco deve ter:

- objetivo;
- critério de aceite;
- resultado;
- validação.

O usuário não precisa acompanhar cada parte, mas o ForgeDesk precisa controlar a qualidade internamente.

### Gate 8 — Integração final

Depois que os blocos internos forem executados, o ForgeDesk valida se o conjunto funciona como uma entrega única.

Perguntas centrais:

- as partes funcionam juntas?
- o fluxo completo funciona?
- alguma parte quebrou outra?
- o resultado ainda atende ao pedido original?
- o escopo foi respeitado?

### Gate 9 — Review contra briefing

O review do ForgeDesk não deve ser genérico. Ele deve comparar o resultado contra o briefing e o plano.

Pergunta central:

```text
O que foi entregue corresponde ao que foi pedido, esclarecido e aprovado?
```

Saídas possíveis:

```text
aprovado
precisa de fix
bloqueado
precisa de decisão humana
```

Regra crítica:

> Build concluído não significa tarefa aprovada.

`completed` do executor significa que uma execução terminou. A aprovação pertence ao ForgeDesk.

### Gate 10 — Entrega e relatório

O ForgeDesk entrega uma conclusão única ao usuário.

A entrega deve consolidar:

- o que foi feito;
- o que foi alterado;
- o que foi validado;
- o que ficou fora do escopo;
- pendências;
- riscos;
- próxima ação recomendada.

O usuário não deve receber ruído interno desnecessário, como cada microetapa ou cada subexecução, salvo quando houver bloqueio, risco ou decisão necessária.

### Gate 11 — Memória de decisão

Após a entrega, o ForgeDesk registra decisões relevantes para futuras tarefas.

Exemplos:

- escolhas de escopo;
- padrões do projeto;
- decisões de MVP;
- limites aceitos;
- preferências de arquitetura;
- integrações usadas;
- decisões que não devem ser repetidas.

A memória serve para reduzir perguntas repetidas e manter continuidade operacional.

## 6. Ciclo de vida conceitual da tarefa

Um ciclo de vida inicial para tarefas do ForgeDesk:

```text
1. Recebida
2. Em qualificação
3. Briefing pronto
4. Planejada
5. Em decomposição
6. Em execução
7. Em validação incremental
8. Em integração final
9. Em revisão
10. Em correção
11. Pronta para entrega
12. Concluída
13. Bloqueada
14. Cancelada
```

Esse ciclo não precisa aparecer integralmente para o usuário. Ele serve como espinha dorsal interna do produto.

## 7. Experiência esperada do usuário

O usuário deve sentir que entregou uma tarefa para uma mesa técnica coordenada.

Ele não precisa decidir:

- qual executor usar;
- quantos agentes entram;
- quantas subtarefas internas existem;
- qual bloco vem primeiro;
- se o sistema precisa revisar cada parte.

O ForgeDesk deve tomar essas decisões internamente.

O usuário só deve ser interrompido quando houver:

- ambiguidade relevante;
- decisão de produto;
- risco;
- ação destrutiva;
- credencial ausente;
- mudança de escopo;
- bloqueio real.

## 8. Estratégia de agentes

Os agentes do ForgeDesk devem nascer dos gates e do fluxo do produto, não da estrutura do SWE.

A estrutura correta separa três camadas:

```text
Control Agents
Execution Agents
External Executors
```

### 8.1 Control Agents

Agentes de controle governam entendimento, escopo, planejamento, decomposição, revisão e entrega.

Eles não precisam programar. Eles coordenam o trabalho.

#### Intake Agent

Entende a intenção inicial do usuário e decide se há informação suficiente para avançar.

Responsabilidades:

- interpretar a solicitação;
- identificar ambiguidade;
- classificar tipo de tarefa;
- decidir se deve perguntar mais.

#### Scope Agent

Transforma respostas do usuário em briefing fechado.

Responsabilidades:

- consolidar escopo;
- separar o que entra e o que fica fora;
- registrar decisões;
- definir critérios de aceite iniciais.

#### Planner Agent

Converte o briefing em plano técnico de alto nível.

Responsabilidades:

- indicar estratégia;
- listar riscos;
- apontar áreas impactadas;
- propor ordem de execução.

#### Decomposer Agent

Divide tarefas grandes em blocos internos menores.

Responsabilidades:

- quebrar trabalho amplo;
- ordenar dependências;
- reduzir risco;
- preservar entrega única para o usuário.

#### Execution Coordinator

Coordena a execução.

Responsabilidades:

- escolher agentes especialistas;
- definir ordem;
- acompanhar status;
- controlar dependências;
- acionar validações;
- impedir desvio de escopo.

#### Reviewer Agent

Compara resultado contra briefing e plano.

Responsabilidades:

- revisar escopo;
- revisar diff/resultado;
- identificar falhas;
- decidir se passa, corrige ou bloqueia.

#### Fix Agent

Corrige falhas objetivas quando permitido.

Responsabilidades:

- atuar em falhas específicas;
- respeitar limite de iteração;
- evitar reabrir escopo;
- devolver para review.

#### Release Agent

Prepara a entrega.

Responsabilidades:

- consolidar resultado;
- preparar commit/PR quando aplicável;
- gerar resumo final;
- separar pendências;
- entregar conclusão única ao usuário.

#### Memory Agent

Registra decisões úteis para próximas tarefas.

Responsabilidades:

- preservar contexto relevante;
- evitar repetição;
- registrar padrões do projeto;
- manter continuidade de decisões.

### 8.2 Execution Agents

A fase de Build não deve ser representada por um único agente gigante.

"Builder Agent" é uma categoria ampla demais. O correto é pensar em uma Execution Layer composta por agentes especialistas.

#### Backend Builder

Atua em regras de negócio, APIs, serviços, autenticação, integrações server-side e lógica de aplicação.

#### Frontend Builder

Atua em telas, componentes, estado de interface, experiência do usuário e fluxos visuais.

#### Database Builder

Atua em modelagem, migrations, queries, constraints, índices e impacto em dados.

#### Integration Builder

Atua em APIs externas, webhooks, credenciais, contratos externos, retries e falhas de integração.

#### QA/Test Builder

Atua em testes, validação de fluxo, regressões, cenários de erro e critérios de aceite.

#### DevOps/Config Builder

Atua em ambiente, Docker, scripts, variáveis, CI/CD, configuração operacional e execução local.

#### Docs Builder

Atua em documentação técnica, documentação de uso, changelog e instruções operacionais.

### 8.3 External Executors

Executores externos são ferramentas chamadas pelos agentes quando úteis.

Eles não controlam o ciclo de vida da tarefa.

Exemplos:

- SWE;
- ferramentas de coding agent;
- terminal;
- Git;
- modelos LLM;
- providers;
- runners de teste;
- linters;
- ferramentas de deploy.

Regra:

> O ForgeDesk pode usar executores externos, mas nenhum executor externo controla o ciclo de vida da tarefa. O ciclo de vida pertence ao ForgeDesk.

## 9. Decisão sobre SWE

O SWE deve deixar de ser o esqueleto do ForgeDesk.

Ele deve ser tratado como uma caixa de peças úteis.

Modelo mental:

```text
ForgeDesk = produto, fluxo, governança e agentes próprios
SWE = referência externa de execução
```

### 9.1 O que vale extrair do SWE

A parte limpa a reaproveitar:

#### Execução assíncrona

Como iniciar trabalho, acompanhar status e recuperar resultado sem bloquear o sistema inteiro.

#### Runtime em repositório

Como permitir que um executor trabalhe dentro de um projeto real.

#### Estrutura de logs/status

Como registrar progresso, falhas, eventos e conclusão.

#### Task runner

Como transformar instrução operacional em execução controlada.

#### Tratamento de erro e retry

Como lidar com falhas técnicas sem perder o estado.

#### Integração com ferramentas externas

Como chamar modelos, terminal, Git e runtimes sem misturar tudo no core.

#### Separação entre request e resultado

Uma solicitação de execução não precisa ser síncrona nem imediatamente concluída.

### 9.2 O que não deve ser copiado do SWE

#### SWE como centro do sistema

O ForgeDesk não pode depender mentalmente do SWE.

#### Agente faz-tudo

Receber tarefa, planejar, codar, revisar e decidir sucesso sozinho não combina com a visão do ForgeDesk.

#### Execução antes de escopo

O ForgeDesk precisa qualificar antes de mandar trabalhar.

#### Completed igual aprovado

Conclusão do executor não significa entrega aceita.

#### Loop opaco

Retry e fix precisam ser controlados pelo ForgeDesk.

#### Falta de contrato por etapa

Cada agente precisa ter entrada, decisão, permissão, restrição e saída.

#### Acoplamento entre agente e ferramenta

O papel do agente não pode ser definido pela ferramenta usada.

## 10. Independência do SWE

O objetivo final é que o ForgeDesk seja independente do SWE.

A pasta/integração SWE deve ser tratada como andaime temporário, não como fundação permanente.

A remoção será segura quando:

```text
1. Nenhum fluxo principal depender diretamente do SWE.
2. Os agentes do ForgeDesk tiverem contratos próprios.
3. O ciclo de vida da tarefa pertencer ao ForgeDesk.
4. Execução, status, logs, falhas e resultado forem controlados pelo ForgeDesk.
5. O SWE, se ainda usado, for apenas executor externo plugável.
6. Existir alternativa interna ou adaptador limpo para builds/fixes.
7. Tests e docs não assumirem estrutura SWE como core.
```

Regra mental:

```text
Antes:
ForgeDesk em volta do SWE.

Depois:
ForgeDesk independente, podendo chamar SWE como ferramenta opcional.
```

Se a pasta SWE puder ser deletada sem quebrar o produto principal, a arquitetura estará correta.

## 11. Princípios oficiais consolidados

1. A tarefa é a unidade central do ForgeDesk.
2. O briefing é o contrato da tarefa.
3. O ForgeDesk decide o próximo passo; o usuário não precisa escolher Ask ou Build como fluxo principal.
4. O ForgeDesk não executa intenção vaga.
5. Tarefas grandes são decompostas internamente.
6. A complexidade interna não deve ser exposta sem necessidade ao usuário.
7. Execução concluída não significa entrega aprovada.
8. O review deve comparar resultado contra briefing e plano.
9. Agentes são papéis do fluxo, não cópias de ferramentas externas.
10. Builders especializados compõem a Execution Layer.
11. Executores externos são plugáveis e subordinados ao ForgeDesk.
12. O ciclo de vida da tarefa pertence ao ForgeDesk.
13. O SWE é referência/andaime, não fundação.
14. O objetivo final é independência em relação ao SWE.

## 12. Próximas definições de produto

Antes de implementar, ainda é necessário fechar decisões conceituais:

1. Qual é o ciclo oficial de vida de uma tarefa?
2. O que aparece para o usuário e o que fica interno?
3. Em quais situações o ForgeDesk deve interromper para perguntar?
4. Quais gates são obrigatórios para todo tipo de tarefa?
5. Quando uma tarefa pequena pode pular decomposição?
6. Quando uma tarefa exige aprovação humana?
7. Qual é o formato mínimo de briefing aprovado?
8. Qual é o formato mínimo de review?
9. Qual é o formato mínimo de entrega final?
10. Quais decisões entram na memória do projeto?

## 13. Definição final

ForgeDesk é uma plataforma local de coordenação técnica com IA.

Ele recebe tarefas em linguagem natural, transforma intenção em briefing, conduz gates de decisão, aciona agentes próprios, usa executores externos quando necessário, revisa o resultado contra o plano e entrega uma conclusão única, rastreável e controlada.

O produto não deve ser uma casca em volta do SWE. O ForgeDesk deve ter fluxo, agentes e ciclo de vida próprios. O SWE pode ser usado como referência ou executor opcional, mas não define a identidade nem a arquitetura conceitual do produto.
