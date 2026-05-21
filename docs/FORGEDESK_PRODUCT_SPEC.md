# ForgeDesk Product Spec

Este documento e a nova fonte de verdade conceitual do ForgeDesk.

Ele substitui a leitura anterior baseada no estado atual do codigo. O codigo existente pode estar desalinhado, quebrado ou temporariamente inconsistente durante o realinhamento. Nesta fase, a prioridade e corrigir a direcao do produto, nao preservar compatibilidade com o fluxo antigo.

## Status Do Documento

- Tipo: especificacao de produto.
- Prioridade: documento-mestre da nova direcao.
- Escopo: define o que o ForgeDesk pretende ser, como deve atuar e quais principios devem guiar a reconstrucao.
- Regra: se houver conflito entre este documento e codigo legado, este documento prevalece como direcao de produto.

## Resumo Executivo

ForgeDesk e uma plataforma local de coordenacao autonoma de trabalho tecnico com IA.

O usuario descreve uma tarefa em linguagem natural. O ForgeDesk transforma essa intencao em uma tarefa estruturada, qualifica o escopo, cria um briefing, aplica gates de decisao, coordena agentes, conduz execucao, revisa o resultado e entrega uma conclusao consolidada.

A unidade central do produto nao e chat, mensagem, Ask, Build ou Execution.

A unidade central e a **Task**.

Fluxo alvo:

```text
Intencao do usuario
-> Task
-> Briefing
-> Gates
-> Planejamento
-> Decomposicao interna
-> Coordenacao de agentes
-> Execucao controlada
-> Review contra briefing/plano
-> Fix, se necessario
-> Entrega final
-> Memoria de decisao
```

## Problema Que O ForgeDesk Resolve

Ferramentas de IA para codigo tendem a executar rapido demais sobre pedidos vagos.

Isso causa:

- escopo assumido sem validacao;
- implementacao fora da expectativa;
- retrabalho;
- alteracoes desnecessarias;
- ausencia de criterio claro de sucesso;
- dificuldade para saber o que foi feito;
- confusao entre execucao concluida e entrega aprovada.

O ForgeDesk existe para controlar essa passagem entre uma intencao humana e uma entrega tecnica confiavel.

## Definicao Do Produto

ForgeDesk e uma mesa de controle para coordenar agentes de IA em tarefas de desenvolvimento.

Ele deve:

- receber uma tarefa em linguagem natural;
- avaliar se a tarefa esta clara o suficiente;
- fazer perguntas quando houver ambiguidade relevante;
- consolidar um briefing aprovado;
- decompor tarefas grandes em blocos internos;
- escolher agentes e executores adequados;
- acompanhar execucao tecnica;
- validar progresso contra escopo;
- revisar resultado contra briefing e plano;
- corrigir falhas quando permitido;
- preparar entrega final;
- registrar decisoes reutilizaveis.

O ForgeDesk nao deve simplesmente repassar a mensagem do usuario para um executor.

## O Que O ForgeDesk Nao E

ForgeDesk nao e:

- um clone de SWE, Cline, OpenHands, Aider, Codex ou Claude Code;
- uma IDE;
- um chat com botao de Build;
- um frontend para SWE-AF;
- um sistema em que o executor decide sozinho o sucesso da tarefa;
- uma ferramenta que executa toda solicitacao imediatamente;
- um framework generico de agentes;
- uma automacao sem supervisao;
- um SaaS no MVP;
- uma plataforma multiusuario no MVP.

## Mudanca Central De Modelo

Modelo antigo observado no projeto:

```text
Chat
-> Ask ou Build
-> Execution
```

Modelo novo de produto:

```text
Task
-> Briefing
-> Gates
-> Execucao coordenada
-> Review
-> Entrega
```

Chat pode continuar existindo como interface de conversa e historico, mas nao e mais o centro do produto.

Execution pode continuar existindo como operacao tecnica, mas nao representa entrega aprovada.

Ask e Build podem continuar existindo como mecanismos internos ou modos avancados, mas nao devem ser a experiencia principal do usuario.

## Principios De Produto

### 1. Tarefa Antes De Execucao

Toda intencao do usuario deve virar uma Task antes de acionar execucao tecnica relevante.

A Task representa o trabalho a ser conduzido pelo ForgeDesk.

### 2. Briefing Como Contrato

O briefing e o contrato operacional da tarefa.

Ele deve registrar:

- objetivo;
- escopo incluido;
- escopo fora;
- usuarios afetados;
- fluxo esperado;
- regras e excecoes;
- integracoes relevantes;
- criterios de aceite;
- decisoes pendentes;
- nivel de risco;
- limites de MVP, quando aplicavel.

### 3. Clareza Antes De Autonomia

O ForgeDesk nao deve iniciar execucao autonoma sobre uma intencao vaga.

Quando o escopo estiver incompleto, o sistema deve perguntar.

### 4. Decomposicao Interna Sem Expor Complexidade

Quando uma tarefa for grande, o ForgeDesk deve quebrar internamente em blocos menores.

O usuario nao precisa acompanhar cada subparte como se fossem pedidos separados. A complexidade e responsabilidade do ForgeDesk.

### 5. Executor Nao Aprova Entrega

Um executor concluir uma operacao tecnica nao significa que a tarefa foi aprovada.

`completed` de um executor significa apenas que aquela execucao terminou. A aprovacao pertence ao ForgeDesk apos review contra briefing e plano.

### 6. Agentes Sao Papeis Do ForgeDesk

Os agentes devem nascer do fluxo e dos gates do ForgeDesk.

Eles nao devem ser copias diretas do SWE ou de qualquer executor externo.

### 7. Executores Externos Sao Ferramentas

SWE, Cline, OpenHands, Codex, Claude Code ou qualquer outro executor podem ser referencias ou ferramentas plugaveis.

Nenhum executor externo controla o ciclo de vida da Task.

### 8. Ruptura Controlada E Permitida

Nesta fase de realinhamento, quebrar o fluxo antigo e aceitavel.

A prioridade e remover o acoplamento conceitual e tecnico ao modelo antigo.

## Modelo Central: Task

A Task e a entidade conceitual central do ForgeDesk.

Ela representa um trabalho solicitado pelo usuario e coordenado pela plataforma ate uma conclusao.

Uma Task deve carregar, conceitualmente:

- intencao original;
- briefing;
- plano;
- gates e decisoes;
- decomposicao interna;
- agentes envolvidos;
- execucoes tecnicas associadas;
- revisoes;
- fixes;
- entrega final;
- memoria gerada.

## Ciclo De Vida Conceitual Da Task

Estados conceituais iniciais:

| Estado | Significado |
| --- | --- |
| `RECEIVED` | A intencao foi recebida. |
| `QUALIFYING` | O ForgeDesk esta avaliando clareza e coletando informacoes. |
| `BRIEFING_READY` | O escopo foi consolidado em briefing suficiente. |
| `PLANNING` | O plano tecnico esta sendo definido. |
| `PLANNED` | Existe plano pronto para execucao. |
| `DECOMPOSING` | A tarefa esta sendo dividida internamente. |
| `EXECUTING` | Agentes/executores estao trabalhando. |
| `REVIEWING` | Resultado esta sendo validado contra briefing/plano. |
| `FIXING` | Ha correcao objetiva em andamento. |
| `READY_FOR_DELIVERY` | O resultado passou pelos criterios internos. |
| `DELIVERED` | A entrega final foi apresentada ao usuario. |
| `BLOCKED` | A tarefa nao pode avancar sem dependencia externa ou decisao. |
| `NEEDS_HUMAN` | O ForgeDesk precisa de decisao/aprovacao humana. |
| `CANCELLED` | A tarefa foi cancelada. |

Esses estados descrevem o ciclo da Task, nao o status de uma execucao tecnica especifica.

## Execution.status Versus Task.status

O projeto deve separar claramente:

```text
Task.status
Estado do trabalho como produto.

Execution.status
Estado de uma operacao tecnica especifica.
```

Exemplo:

```text
Execution.status = completed
Task.status = REVIEWING
```

Isso significa que o executor terminou, mas o ForgeDesk ainda precisa revisar.

Outro exemplo:

```text
Execution.status = failed
Task.status = FIXING ou BLOCKED
```

A falha tecnica nao define automaticamente o fim da tarefa.

## Gates Do ForgeDesk

Gates sao pontos de decisao.

Eles determinam se a Task pode avancar, precisa perguntar, deve ser bloqueada, exige revisao ou pode ser entregue.

### Gate 1 — Qualificacao

Objetivo: entender se a solicitacao e clara o suficiente.

Decisoes possiveis:

- avancar para briefing;
- fazer perguntas;
- marcar como ambigua;
- bloquear por falta de informacao essencial.

### Gate 2 — Briefing

Objetivo: transformar respostas e intencao em contrato de escopo.

Decisoes possiveis:

- briefing suficiente;
- briefing incompleto;
- precisa de aprovacao;
- tarefa inviavel no formato atual.

### Gate 3 — Decomposicao

Objetivo: identificar se a tarefa precisa ser quebrada internamente.

Decisoes possiveis:

- tarefa simples;
- tarefa composta;
- dividir por area;
- dividir por dependencia;
- dividir por risco.

### Gate 4 — Viabilidade E Risco

Objetivo: avaliar riscos antes da execucao.

Deve considerar:

- credenciais;
- APIs externas;
- banco de dados;
- dados sensiveis;
- impacto em fluxo critico;
- risco de regressao;
- necessidade de aprovacao humana.

### Gate 5 — Estrategia De Execucao

Objetivo: decidir como a Task sera conduzida.

Decisoes possiveis:

- executar direto;
- executar em etapas;
- priorizar MVP;
- chamar agentes especialistas;
- exigir validacao entre blocos;
- bloquear ate decisao humana.

### Gate 6 — Selecao De Agentes

Objetivo: escolher quais papeis precisam atuar.

A selecao deve ser feita pelo ForgeDesk com base na natureza da tarefa, nao por escolha manual do usuario.

### Gate 7 — Controle De Escopo

Objetivo: impedir que agentes desviem do briefing.

Se um agente ampliar escopo, refatorar alem do necessario ou alterar area nao autorizada, o ForgeDesk deve interromper, corrigir ou pedir aprovacao.

### Gate 8 — Validacao Incremental

Objetivo: validar blocos internos sem expor ao usuario uma sequencia fragmentada.

Cada bloco interno precisa ter:

- objetivo;
- resultado esperado;
- validacao minima;
- decisao de seguir, corrigir ou bloquear.

### Gate 9 — Integracao Final

Objetivo: garantir que as partes funcionam juntas.

A pergunta central:

```text
O todo entregue ainda atende a Task original?
```

### Gate 10 — Review Contra Briefing

Objetivo: comparar entrega com briefing e plano.

Saidas possiveis:

- aprovado;
- precisa de fix;
- bloqueado;
- precisa de decisao humana.

### Gate 11 — Entrega

Objetivo: apresentar conclusao consolidada ao usuario.

A entrega deve incluir:

- o que foi feito;
- o que foi alterado;
- o que foi validado;
- o que ficou fora;
- pendencias;
- riscos restantes;
- proxima acao recomendada.

### Gate 12 — Memoria

Objetivo: registrar decisoes uteis para futuras tarefas.

A memoria deve armazenar aprendizado operacional do projeto, nao qualquer detalhe irrelevante.

## Experiencia Do Usuario

O usuario deve sentir que entregou uma tarefa para uma mesa tecnica coordenada.

Ele nao deve precisar escolher manualmente entre Ask, Build, Review, Fix ou Release como fluxo normal.

Exemplo:

```text
Usuario:
Quero inserir rastreamento de pacotes dos Correios.
```

Resposta esperada se faltar escopo:

```text
Antes de iniciar, preciso fechar algumas decisoes:
1. O rastreamento sera apenas dos Correios?
2. Quem visualiza o rastreamento?
3. O codigo sera cadastrado manualmente ou vem de outro sistema?
4. A primeira versao precisa de historico completo ou apenas status atual?
5. Deve haver notificacao quando o status mudar?
```

Resposta esperada apos entendimento suficiente:

```text
Briefing consolidado:
- objetivo;
- escopo;
- fora de escopo;
- criterios de aceite;
- riscos;
- proximos passos.
```

Durante a execucao, o ForgeDesk pode quebrar a Task em varios blocos, mas deve entregar ao usuario uma conclusao unica e objetiva.

## Agentes Do ForgeDesk

Os agentes devem ser definidos como papeis funcionais dentro do fluxo.

### Control Agents

Agentes que governam o trabalho.

- Intake Agent;
- Scope Agent;
- Planner Agent;
- Decomposer Agent;
- Execution Coordinator;
- Reviewer Agent;
- Release Agent;
- Memory Agent.

### Execution Agents

Agentes que executam partes tecnicas especificas.

- Backend Builder;
- Frontend Builder;
- Database Builder;
- Integration Builder;
- QA/Test Builder;
- DevOps/Config Builder;
- Docs Builder.

### External Executors

Ferramentas externas que podem ser chamadas por agentes.

Exemplos:

- SWE;
- ferramentas de terminal;
- provedores LLM;
- ferramentas Git;
- outros runtimes futuros.

Regra central:

```text
Agente do ForgeDesk e papel de coordenacao ou execucao dentro do produto.
Executor externo e ferramenta.
```

## Papel Do SWE

SWE nao e fundacao permanente do ForgeDesk.

Durante o realinhamento, SWE deve ser tratado como uma caixa de referencia externa. O ForgeDesk pode absorver padroes uteis, mas nao deve copiar a estrutura inteira nem depender dela como core.

### O Que Pode Ser Aproveitado Do SWE

- execucao assincrona;
- acompanhamento de status;
- retorno de resultado;
- estrutura de logs;
- padroes de retry;
- execucao em repositorio;
- separacao entre request e resultado;
- integracao com ferramentas externas.

### O Que Nao Deve Ser Copiado

- SWE como centro do sistema;
- agente faz-tudo;
- execucao antes de escopo;
- `completed` como aprovado;
- loop opaco;
- ausencia de contrato por gate;
- acoplamento entre agente e ferramenta.

### Objetivo Final

O ForgeDesk deve poder remover a pasta/integracao SWE sem quebrar o produto principal.

Isso so sera verdadeiro quando:

- nenhum fluxo principal depender diretamente do SWE;
- agentes do ForgeDesk tiverem contratos proprios;
- ciclo de vida da Task pertencer ao ForgeDesk;
- execucao, status, logs e resultado forem controlados pelo ForgeDesk;
- SWE, se existir, for apenas executor externo plugavel;
- docs e testes nao assumirem SWE como core.

## Papel De Providers LLM

Providers LLM sao mecanismos de raciocinio, linguagem e execucao assistida.

Eles nao sao o produto.

Um provider pode ajudar em:

- entendimento;
- qualificacao;
- planejamento;
- review;
- geracao de codigo;
- sumarizacao;
- memoria.

Mas o ForgeDesk deve manter o controle do fluxo, dos gates e das decisoes.

## Papel Do Git

Git e parte do controle operacional, nao o centro do produto.

O ForgeDesk pode usar Git para:

- verificar alteracoes;
- comparar diff;
- apoiar review;
- preparar commit;
- preparar PR;
- registrar entrega.

Acoes destrutivas ou publicacao devem depender de politica explicita ou aprovacao humana.

## MVP De Realinhamento

O MVP de realinhamento nao tem como prioridade preservar o fluxo antigo.

Prioridade conceitual:

1. Task como unidade central.
2. Briefing como contrato.
3. Gates como controle de avanco.
4. Separacao entre Task.status e Execution.status.
5. Agentes proprios do ForgeDesk.
6. SWE removido do core.
7. Review contra briefing.
8. Entrega final consolidada.

## Fora Do Escopo Atual

Fora do escopo deste ciclo:

- SaaS;
- multiusuario;
- marketplace de agentes;
- automacao remota aberta;
- execucao sem gates;
- execucao destrutiva sem aprovacao;
- dependencia obrigatoria de SWE;
- compatibilidade total com o fluxo antigo;
- preservar UI antiga de Ask/Build como experiencia principal.

## Decisoes Oficiais

1. O ForgeDesk sera centrado em Task.
2. Chat nao e mais a unidade principal do produto.
3. Ask/Build nao sao mais o fluxo principal do usuario.
4. Execution nao representa entrega aprovada.
5. Gates controlam o avanco da Task.
6. O usuario entrega intencao; ForgeDesk decide o proximo passo.
7. Tarefas grandes devem ser decompostas internamente.
8. Agentes do ForgeDesk devem nascer dos gates.
9. Builder nao e um agente unico; execucao tecnica deve ser uma camada de especialistas.
10. SWE deve sair do core e virar referencia/executor externo opcional.
11. Quebrar o projeto atual e aceitavel durante o realinhamento.
12. Este documento prevalece sobre documentacao antiga enquanto o projeto estiver em transicao.

## Gaps A Resolver Nos Proximos Documentos

Os documentos seguintes devem ser realinhados a partir desta especificacao:

- `docs/WORKFLOW_CONTRACT.md`;
- `docs/RUN_STATE_MODEL.md`;
- `docs/AGENT_ROLES.md`;
- `docs/USAGE.md`;
- `docs/SETUP.md`;
- `README.md`.

Cada um deve abandonar a leitura do ForgeDesk como console SWE-backed e assumir a leitura de plataforma centrada em Task, Briefing, Gates, Agentes e Entrega.
