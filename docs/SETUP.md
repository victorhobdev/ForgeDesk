# Setup

Este documento descreve o setup do ForgeDesk durante o realinhamento de produto.

O objetivo deste momento e documentar a nova fonte de verdade. Nenhuma premissa deste arquivo deve ser lida como garantia de que o codigo atual ja executa o fluxo novo.

## Estado Do Setup Durante A Transicao

O ForgeDesk esta em transicao de um prototipo centrado em `Chat -> Ask/Build -> Execution` para uma plataforma centrada em:

```text
Task -> Briefing -> Gates -> Agentes -> Execucao coordenada -> Review -> Entrega
```

Durante essa transicao:

- o setup tecnico pode ficar instavel;
- fluxos antigos podem quebrar;
- dependencias SWE podem ser removidas;
- testes antigos podem deixar de representar o produto;
- a documentacao passa a orientar a reconstrucao do core.

## Stack Base Mantida

A stack base do produto continua sendo:

- backend FastAPI;
- frontend Next.js;
- PostgreSQL;
- Docker Compose para ambiente local;
- pnpm no frontend;
- Project como contexto/repositorio.

Essas escolhas continuam validas como base local do ForgeDesk, salvo decisao futura explicita.

## O Que Deixa De Ser Requisito Central

Os itens abaixo nao devem mais ser tratados como fundacao do produto:

- SWE-AF;
- `safe_run`;
- fluxo Ask/Build como UX principal;
- `Execution` como unidade central;
- health de SWE como requisito de produto;
- Build como botao principal do usuario;
- setup voltado para manter o prototipo antigo funcionando.

SWE ou ferramenta similar pode existir como executor externo opcional, mas nao como dependencia estrutural do ForgeDesk.

## Setup Alvo

O setup alvo deve iniciar um ForgeDesk capaz de operar o ciclo de tarefa:

```text
1. selecionar projeto;
2. criar tarefa;
3. qualificar intencao;
4. consolidar briefing;
5. aplicar gates;
6. coordenar agentes;
7. revisar;
8. entregar.
```

O setup tecnico deve servir esse fluxo. Se um componente existe apenas para sustentar o fluxo antigo, ele pode ser removido ou isolado.

## Ambiente Local

O ambiente local deve continuar priorizando:

```text
frontend: http://localhost:3000
backend:  http://localhost:8000
database: localhost:5432
```

Essas portas sao convencao operacional, nao regra de produto.

## Docker Compose

Docker Compose permanece como caminho local preferido enquanto for util.

Composicao esperada:

- banco PostgreSQL;
- backend;
- frontend;
- volumes locais para desenvolvimento.

O Compose nao deve exigir SWE-AF como dependencia obrigatoria do produto. Se algum executor externo for usado futuramente, ele deve ser plugavel e subordinado ao ForgeDesk.

## Variaveis De Ambiente

Variaveis relacionadas a banco, backend e frontend continuam validas.

Exemplo conceitual:

```env
POSTGRES_DB=forgedesk
POSTGRES_USER=forgedesk
POSTGRES_PASSWORD=forgedesk
POSTGRES_PORT=5432

BACKEND_PORT=8000
FRONTEND_PORT=3000
```

Variaveis de provider ou executor externo devem ser opcionais e nao devem definir o core do produto.

No runtime ativo atual, variaveis de provider e executor externo foram removidas. Nomes finais devem ser definidos durante a reconstrucao tecnica.

## Backend

O backend deve ser o control plane do ForgeDesk.

Responsabilidades alvo:

- controlar projetos;
- controlar tarefas;
- persistir briefing;
- persistir gate decisions;
- coordenar agentes;
- registrar operacoes tecnicas;
- controlar estados da tarefa;
- controlar Git/release conforme politica;
- expor API para a UI.

O backend nao deve ser apenas uma ponte para SWE ou provider externo.

## Frontend

O frontend deve representar o fluxo da tarefa.

A UI alvo deve priorizar:

- tarefa atual;
- briefing;
- perguntas pendentes;
- gates;
- estado da tarefa;
- bloqueios;
- review;
- entrega final.

Ask/Build podem existir como mecanismos internos, modo avancado ou ferramentas auxiliares, mas nao como fluxo principal.

## Banco

O banco deve evoluir para persistir entidades do produto novo.

Entidades conceituais alvo:

- Project;
- Task;
- Briefing;
- GateDecision;
- Plan;
- TechnicalOperation;
- Review;
- Delivery;
- Memory.

Os nomes finais podem mudar, mas a separacao conceitual precisa ser preservada.

## Git

Git continua sendo ferramenta conceitual importante, mas as rotas/painel Git operacionais foram arquivados nesta fase.

Git pode apoiar:

- diff;
- review;
- entrega;
- commit;
- PR.

Acoes write devem continuar subordinadas a politica, confirmacao e contexto da tarefa.

## Providers E Executores Externos

Providers e executores externos sao opcionais.

Eles podem apoiar agentes e execucoes, mas nao controlam:

- ciclo da tarefa;
- briefing;
- gates;
- aprovacao final;
- entrega.

## Testes Durante A Transicao

Testes que validam o contrato antigo podem ser removidos, reescritos ou marcados como legado.

A prioridade dos testes futuros deve ser validar:

- Task como unidade central;
- briefing obrigatorio quando necessario;
- gate decisions;
- diferenca entre Task.status e Execution/TechnicalOperation.status;
- review contra briefing;
- entrega consolidada;
- isolamento de executores externos.

## Setup Legado

Qualquer setup que ainda use:

```text
project -> chat -> Ask/Build -> execution -> Git
```

deve ser tratado como legado operacional, nao como experiencia alvo.

Ele pode ser mantido temporariamente apenas se ajudar na transicao.

## Regra Final

O setup deve servir o produto novo.

Se uma configuracao existe apenas para preservar o prototipo SWE-based, ela nao deve bloquear o realinhamento.
