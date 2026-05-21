# ForgeDesk Scope

Este documento define o escopo do ForgeDesk apos o realinhamento de produto.

A fonte de verdade deixa de ser o estado atual do codigo e passa a ser a direcao conceitual do produto. O codigo existente pode ser quebrado, removido ou reaproveitado quando estiver em conflito com esta direcao.

## Definicao

ForgeDesk e uma plataforma local de coordenacao tecnica com IA.

O usuario entrega uma tarefa em linguagem natural. O ForgeDesk transforma essa intencao em briefing, aplica gates de decisao, coordena agentes, executa em blocos internos quando necessario, revisa contra o briefing aprovado e entrega uma conclusao consolidada.

Fluxo-alvo:

```text
Tarefa -> Briefing -> Gates -> Agentes -> Execucao coordenada -> Review -> Entrega
```

## O Que O ForgeDesk Pretende Ser

ForgeDesk pretende ser uma mesa de controle para trabalho tecnico assistido por IA.

Ele deve:

- receber tarefas em linguagem natural;
- qualificar solicitacoes vagas antes de executar;
- transformar intencao em briefing validado;
- decompor tarefas grandes em blocos internos;
- coordenar agentes de controle e agentes de execucao;
- decidir quando avancar, perguntar, bloquear, revisar ou corrigir;
- controlar executores externos, quando usados;
- revisar resultado contra o briefing e o plano;
- entregar um resultado unico e explicavel ao usuario;
- registrar decisoes uteis para futuras tarefas.

## Unidade Central

A unidade central do produto e a `Task`.

Nao e:

- chat;
- mensagem;
- execucao;
- Ask;
- Build;
- SWE;
- provider;
- comando Git.

Esses elementos podem existir como interface, historico, operacao tecnica ou ferramenta interna, mas nao definem o produto.

## O Que O ForgeDesk Nao E

ForgeDesk nao e:

- clone do SWE, OpenHands, Cline, Aider ou Codex;
- uma IDE;
- um chat com botoes de Ask/Build;
- uma casca visual ao redor de um executor;
- um framework generico de agentes;
- SaaS multiusuario neste momento;
- executor remoto aberto na internet;
- automacao livre para comandos destrutivos;
- substituto de review, criterio tecnico ou decisao humana.

## Escopo Principal Do Produto

O escopo central inclui:

### 1. Intake E Qualificacao

ForgeDesk deve entender a intencao inicial e decidir se ha informacao suficiente para avancar.

Se faltar clareza, deve perguntar antes de executar.

### 2. Briefing

ForgeDesk deve consolidar:

- objetivo;
- escopo incluido;
- fora de escopo;
- usuario afetado;
- fluxo esperado;
- regras e excecoes;
- integracoes;
- criterios de aceite;
- riscos;
- decisoes pendentes.

O briefing e o contrato da tarefa.

### 3. Gates

ForgeDesk deve controlar a passagem entre etapas.

Gates principais:

```text
Qualificacao
Decomposicao
Viabilidade e risco
Estrategia de execucao
Selecao de agentes
Controle de escopo
Validacao incremental
Integracao final
Review contra briefing
Entrega
Memoria
```

### 4. Agentes Proprios

Os agentes devem nascer do fluxo do ForgeDesk, nao da estrutura de um executor externo.

Categorias oficiais:

```text
Control Agents
Execution Agents
External Executors
```

Control Agents governam entendimento, escopo, plano, coordenacao, review, entrega e memoria.

Execution Agents executam partes tecnicas especializadas.

External Executors sao ferramentas subordinadas ao ForgeDesk.

### 5. Execucao Coordenada

ForgeDesk pode quebrar uma tarefa grande em blocos internos.

O usuario nao precisa ver essa decomposicao como varias tarefas separadas. A decomposicao existe para qualidade, controle e reducao de risco.

### 6. Review E Entrega

Executor concluir uma operacao nao significa que a tarefa foi aprovada.

Regra:

```text
Execution completed != Task delivered
```

A tarefa so e entregue depois de review contra briefing, criterios de aceite e pendencias.

## SWE E Executores Externos

SWE/SWE-AF deixa de ser fundacao do ForgeDesk.

Ele pode ser usado como referencia temporaria ou fonte de padroes uteis, como:

- execucao assincrona;
- runtime em repositorio;
- status e logs;
- separacao entre request e resultado;
- tratamento de erro;
- retry controlado.

O que nao deve ser copiado:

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

## OmniRoute E Providers

Providers de modelo podem existir, mas nao sao o produto.

Eles devem ser tratados como ferramentas para apoiar agentes, etapas read-only, planejamento, review ou execucao, conforme politica do ForgeDesk.

Nenhum provider decide sozinho o ciclo de vida da tarefa.

## Git E Release

Git e parte do controle operacional, nao o centro do produto.

Git pode apoiar:

- status;
- diff;
- review;
- entrega;
- commit;
- push;
- PR.

Acoes write exigem politica, contexto e confirmacao quando aplicavel.

## Escopo Do Realinhamento Atual

O realinhamento atual permite ruptura.

E aceitavel:

- remover dependencias SWE;
- quebrar fluxo Ask/Build;
- reescrever docs;
- invalidar testes antigos;
- substituir contratos antigos;
- trocar a unidade central para Task;
- tratar codigo atual como material reaproveitavel, nao fonte de verdade.

## Fora Do Escopo Por Enquanto

Fora do escopo imediato:

- SaaS;
- multiusuario;
- mobile app;
- Telegram/WhatsApp/email como fluxo principal;
- marketplace de agentes;
- varios executores concorrentes como requisito;
- dashboards avancados;
- automacao total de release sem aprovacao;
- suporte generico a qualquer stack;
- otimizacao visual antes do modelo de produto.

## Regra Final

ForgeDesk deve ser valorizado pelo controle que exerce sobre o trabalho tecnico, nao pela ferramenta externa que ele chama.

Se um executor externo puder ser substituido sem destruir o ciclo da tarefa, a direcao esta correta.
