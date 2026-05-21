# Out Of Scope

Este documento define o que fica fora do escopo imediato do ForgeDesk durante o realinhamento do produto.

A prioridade atual e reconstruir o core em torno de:

```text
Task -> Briefing -> Gates -> Agentes -> Execucao coordenada -> Review -> Entrega
```

## Fora Do Escopo Imediato

Nao priorizar agora:

- SaaS;
- multiusuario;
- mobile app;
- Telegram;
- WhatsApp;
- email como canal principal;
- webhook como executor remoto;
- dashboards avancados;
- marketplace de agentes;
- suporte generico a qualquer stack;
- varias ferramentas externas integradas ao mesmo tempo;
- UI sofisticada antes do modelo de produto;
- automacao total de PR;
- release automatico;
- execucao remota aberta na internet;
- comandos destrutivos sem aprovacao;
- otimizacao visual;
- observabilidade avancada;
- billing;
- permissoes multiusuario;
- workspace compartilhado.

## Fora Do Escopo Conceitual

ForgeDesk nao deve tentar ser:

- clone de SWE;
- clone de OpenHands;
- clone de Cline;
- clone de Aider;
- clone de Codex;
- IDE completa;
- chat com botoes;
- framework generico de agentes;
- substituto de GitHub;
- substituto de CI/CD;
- substituto de decisao humana;
- executor autonomo sem governanca.

## Nao Preservar Como Obrigatorio

Durante o realinhamento, nao e obrigatorio preservar:

- fluxo Ask/Build como UX principal;
- SWE-AF como dependencia central;
- `safe_run` como modo oficial;
- tests que validam o contrato antigo;
- UI atual se ela reforcar o modelo antigo;
- health de SWE como requisito central;
- documentacao antiga centrada em Chat/Execution.

Esses elementos podem ser reaproveitados, mas nao devem limitar a nova direcao.

## O Que Pode Ficar Para Depois

Pode ficar para depois:

- triggers externos;
- modo avancado de auditoria;
- logs detalhados para usuario final;
- multiplos executores plugaveis;
- selecao manual de agente pelo usuario;
- memoria longa sofisticada;
- integracao com ferramentas de observabilidade;
- integracao com pipelines reais de producao;
- deploy automatizado;
- politicas complexas de compliance.

## PR E Git

PR automatico fica fora do escopo imediato.

Git pode continuar existindo como ferramenta controlada, mas:

- commit nao significa entrega aprovada;
- push nao deve ser automatico;
- PR depende de politica e confirmacao;
- release so acontece depois de review/entrega.

## Canais Externos

Telegram, WhatsApp, email e webhooks podem ser triggers futuros.

Eles nao devem ser implementados antes do core de Task/Briefing/Gates estar correto.

Entrada remota nao pode virar execucao remota descontrolada.

## Executores Externos

Executores externos podem existir futuramente, mas nao devem ser o foco imediato.

Antes de integrar varios executores, ForgeDesk precisa ter:

- Task;
- briefing;
- gates;
- agentes proprios;
- review;
- entrega;
- politica de loop.

## Regra De Priorizacao

Quando houver conflito, priorizar:

```text
1. clareza do produto;
2. Task como unidade central;
3. briefing como contrato;
4. gates como controle;
5. agentes proprios;
6. review contra briefing;
7. entrega consolidada.
```

Nao priorizar:

```text
compatibilidade com prototipo antigo
```

## Regra Final

Tudo que nao fortalece o ciclo `Task -> Briefing -> Gates -> Entrega` deve ficar fora do escopo imediato.
