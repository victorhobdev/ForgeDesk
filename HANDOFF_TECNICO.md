# Handoff Tecnico Completo - ForgeDesk

Data da analise: 2026-05-17  
Repositorio analisado: `c:\Users\Vitinho\Desktop\Projetos\ForgeDesk`  
Branch atual: `feature/09d74536-forgedesk-ux`  
Base real considerada: codigo-fonte atual no working tree, nao apenas ultimo commit.

## Premissas E Evidencias

Este handoff foi produzido a partir de leitura direta do codigo ativo, configuracoes, migrations, testes e documentacao versionada. O working tree esta sujo, com muitas alteracoes nao commitadas e arquivos novos; portanto o estado descrito e o estado local atual, nao necessariamente o estado remoto.

Evidencias de verificacao executadas:

- Backend: `python -m pytest` em `backend/` passou com `84 passed` em Python 3.13.5.
- Frontend: `pnpm test` em `frontend/` passou com `3 passed`.
- Os testes ativos validam o recorte atual de Task Core e tambem validam explicitamente que rotas/paineis antigos de Chat, Ask, Git, Execution e `safe_run` nao estao no runtime ativo.

Observacao importante: o README raiz esta parcialmente desatualizado. Ele diz que o runtime "does not currently implement Task, Briefing, GateDecision..." mas o codigo atual implementa Task, Briefing, GateDecision, TaskBlock e TaskExecutionPlan. `docs/CURRENT_STATE.md` esta mais proximo do codigo atual que o `README.md`.

## 1. Visao Geral Do Sistema

### Objetivo Do Projeto

ForgeDesk esta sendo realinhado de um console antigo de `Chat -> Ask/Build -> Execution -> SWE/Git` para uma plataforma local-first de orquestracao de tarefas tecnicas com IA.

Direcao conceitual declarada nos docs:

```text
Task -> Briefing -> Gates -> Agents -> Coordinated execution -> Review -> Delivery
```

Fluxo realmente implementado hoje:

```text
Project -> Task -> Qualification Gate -> Briefing -> Briefing Gate
        -> TaskBlock -> Decomposition Gate
        -> TaskExecutionPlan -> Execution Strategy Gate
        -> GateDecision history
```

O produto ainda nao executa agentes, nao altera codigo de projetos cadastrados, nao faz Git operacional, nao faz review e nao entrega resultado final. O que existe e uma fundacao de controle/planejamento em torno de tarefas.

### Problema Que Resolve Hoje

Hoje o sistema resolve apenas a parte inicial do problema: registrar projetos locais, registrar uma Task, qualificar a intencao inicial com OmniRoute, consolidar briefing manual, validar briefing de forma deterministica, decompor em blocos de planejamento e registrar uma estrategia futura de coordenacao.

Ele ainda nao resolve o problema completo prometido pelos docs: transformar uma tarefa natural em execucao tecnica coordenada e entrega revisada.

### Arquitetura Geral

Arquitetura ativa:

- Frontend Next.js App Router em `frontend/`.
- Backend FastAPI em `backend/`.
- PostgreSQL como banco principal.
- SQLAlchemy async + Alembic para persistencia.
- OmniRoute como provider LLM apenas para qualificacao inicial da Task.
- Docker Compose para ambiente local com `db`, `backend` e `frontend`.
- Next.js rewrite atua como proxy leve de `/backend-api/*` para o backend.

Nao ha:

- fila;
- worker;
- scheduler;
- websocket;
- streaming para frontend;
- runtime de agentes;
- executor de codigo;
- servico de memoria;
- Redis/cache externo;
- tracing/metrics;
- autenticacao/autorizacao.

### Fluxo Principal De Execucao

1. Usuario abre a UI Next em `http://localhost:3000`.
2. Frontend chama `/backend-api/health`, `/backend-api/projects` etc.
3. Next.js reescreve `/backend-api/:path*` para o backend configurado.
4. Backend FastAPI recebe chamadas sem prefixo (`/health`, `/projects`, `/tasks/...`).
5. Backend usa `get_session()` para abrir `AsyncSession` SQLAlchemy.
6. Project e Task sao persistidos em PostgreSQL.
7. Qualificacao chama OmniRoute via `httpx` se `OMNIROUTE_BASE_URL` e `OMNIROUTE_API_KEY` estiverem configurados.
8. Resposta da qualificacao vira `GateDecision(gate='qualification')`.
9. Briefing e blocos sao criados manualmente pela UI/API.
10. Validacoes de briefing, decomposicao e estrategia criam `GateDecision` internas e atualizam `Task.status` quando aplicavel.

## 2. Stack Completa

### Linguagens

- Python: backend.
- TypeScript/TSX: frontend.
- JavaScript CommonJS: runner/testes frontend.
- SQL/Alembic migration scripts: banco.
- YAML: Docker Compose.

### Backend

Arquivos centrais:

- `backend/app/main.py`
- `backend/app/api/router.py`
- `backend/app/api/routes/*.py`
- `backend/app/services/*.py`
- `backend/app/models/*.py`
- `backend/app/schemas/*.py`
- `backend/app/db/*`

Frameworks/libs:

- FastAPI `>=0.111,<1.0`
- Uvicorn `>=0.30,<1.0`
- SQLAlchemy `>=2.0,<3.0`
- Alembic `>=1.13,<2.0`
- asyncpg `>=0.29,<1.0`
- psycopg binary `>=3.1,<4.0`
- Pydantic Settings `>=2.2,<3.0`
- httpx `>=0.27,<1.0`
- pytest + pytest-asyncio para testes.

ORM:

- SQLAlchemy async.
- Declarative base em `backend/app/db/base_class.py`.
- Metadata agregada em `backend/app/db/base.py`.

Banco:

- PostgreSQL.
- Migrations Alembic.
- Tipos PostgreSQL UUID (`sqlalchemy.dialects.postgresql.UUID`).
- Nao ha suporte real a SQLite no runtime ativo.

### Frontend

Arquivos centrais:

- `frontend/src/app/page.tsx`
- `frontend/src/components/project-panel.tsx`
- `frontend/src/components/task-core-panel.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/types.ts`
- `frontend/src/app/globals.css`
- `frontend/next.config.ts`

Frameworks/libs:

- Next.js `15.3.2`
- React `19.1.0`
- React DOM `19.1.0`
- TypeScript `5.8.3`
- jsdom/testing-library instalados, mas os testes ativos sao principalmente inspeções estaticas via `node:test`.

### Build E Runtime

- Backend Dockerfile usa `python:3.12-slim`.
- Backend local aceita Python `>=3.11`; testes foram executados com Python 3.13.5.
- Frontend Docker usa `node:22-alpine`.
- pnpm fixado em `10.29.2`.
- Compose roda `alembic upgrade head` antes do Uvicorn.
- Frontend Compose instala dependencias com `CI=true pnpm install --frozen-lockfile`.

### Containers

`docker-compose.yml` define:

- `db`: `postgres:16-alpine`, volume `postgres-data`, healthcheck via `pg_isready`.
- `backend`: build local de `./backend`, porta default `8000`, volume `./backend:/workspace/backend`.
- `frontend`: `node:22-alpine`, porta default host `3000`, volumes para `node_modules` e `.next`.

Montagem importante:

- Backend monta `C:/Users/Vitinho/Desktop/Projetos:/host-projects`.

Essa montagem sugere que projetos reais devem ser acessados dentro do container via `/host-projects/...`, mas o schema chama esse campo de `host_path`. Isso gera uma ambiguidade operacional importante documentada em secoes posteriores.

### Proxy/Reverse Proxy

Nao ha Nginx, Traefik ou proxy dedicado.

O unico proxy e o rewrite do Next em `frontend/next.config.ts`:

```text
/backend-api/:path* -> BACKEND_INTERNAL_API_BASE_URL ou NEXT_PUBLIC_API_BASE_URL ou http://localhost:8000
```

No browser, o frontend chama `/backend-api`. No servidor Next, essa rota e reescrita para o backend.

### Filas, Cache, Observabilidade

Filas:

- Nenhuma.

Cache:

- Apenas `@lru_cache` em `backend/app/core/config.py` para `get_settings()`.
- Nao ha Redis, memoria externa ou cache de dados.

Observabilidade:

- Logging Python padrao.
- Logs pontuais no provider OmniRoute.
- Logs Uvicorn/Alembic por runtime.
- Sem tracing, metrics, correlation ID, spans, dashboard ou health de provider.

### Servicos Externos E Providers De IA

Provider real ativo:

- OmniRoute, usado apenas em `backend/app/services/qualification_provider.py`.

Modelo default ativo:

- `DEFAULT_QUALIFICATION_MODEL`, default `cx/gpt-5.4-mini`.

Nao existem providers ativos para:

- briefing automatico;
- planner;
- decomposer;
- execution coordinator;
- review;
- memory;
- code generation.

## 3. Estrutura Do Repositorio

### Raiz

- `README.md`: visao geral, mas parcialmente desatualizado sobre o que o codigo ja implementa.
- `docker-compose.yml`: orquestracao local real.
- `.env.example`: variaveis Compose basicas.
- `.env`: arquivo local ignorado pelo Git, contem segredo real de OmniRoute. Nao deve ser versionado nem copiado para docs.
- `.gitignore`: ignora `.env`, `.env.*`, `.artifacts`, node_modules, caches Python, builds etc.
- `HANDOFF_TECNICO.md`: este documento.

### `backend/`

Backend FastAPI ativo.

Subdiretorios:

- `app/main.py`: cria FastAPI app, CORS, routers e exception handlers.
- `app/api/router.py`: agrega routers de health, projects e tasks.
- `app/api/routes/health.py`: endpoint de health DB.
- `app/api/routes/projects.py`: CRUD minimo de Project.
- `app/api/routes/tasks.py`: Task, qualification, briefing, blocks, execution plan e gate decisions.
- `app/core/config.py`: settings por variavel de ambiente.
- `app/core/errors.py`: excecoes de dominio.
- `app/db/session.py`: engine async e sessionmaker.
- `app/db/base.py`: importa modelos para Alembic.
- `app/db/migrations/`: env Alembic e versions.
- `app/models/`: modelos SQLAlchemy.
- `app/schemas/`: Pydantic schemas.
- `app/services/`: regras de negocio.
- `tests/`: testes unitarios/integracao ativos.

Entrypoint real:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

No Compose:

```bash
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${BACKEND_PORT:-8000}
```

### `frontend/`

Frontend Next.js ativo.

Subdiretorios:

- `src/app/layout.tsx`: layout raiz.
- `src/app/page.tsx`: tela unica do produto atual.
- `src/components/project-panel.tsx`: cadastro/lista de projetos.
- `src/components/task-core-panel.tsx`: Task Core, detalhes, briefing, blocos, estrategia e gate decisions.
- `src/lib/api.ts`: client HTTP.
- `src/lib/types.ts`: tipos TS espelhados do backend.
- `tests/`: suite Node test atual.

Entrypoint real:

```bash
pnpm --dir frontend dev
```

### `docs/`

Documentacao conceitual e operacional. Os documentos mais importantes:

- `docs/CURRENT_STATE.md`: melhor fotografia conceitual do estado ativo.
- `docs/FORGEDESK_PRODUCT_SPEC.md`: direcao de produto.
- `docs/WORKFLOW_CONTRACT.md`: contrato alvo.
- `docs/RUN_STATE_MODEL.md`: estados conceituais futuros.
- `docs/AGENT_ROLES.md`: papeis de agentes planejados.
- `docs/FORGEDESK_ROADMAP.md`: fases recomendadas.
- `docs/GIT_OPERATIONS.md`: papel futuro de Git.
- `docs/SETUP.md`, `docs/USAGE.md`, `docs/OUT_OF_SCOPE.md`, `docs/LOOP_POLICY.md`.

Atencao: varios docs descrevem o alvo futuro, nao o runtime ativo. `docs/CURRENT_STATE.md` e a melhor ponte entre codigo e intencao.

### `legacy/`

Arquivo historico, nao runtime ativo.

- `legacy/old-ask-build-swe/`: antigo fluxo `Project -> Chat -> Message -> Ask/Build -> Execution -> safe_run/SWE-AF -> Git`.
- `legacy/old-chat-ask-git-runtime/`: antigo fluxo `Project -> Chat -> Message -> Ask -> Git`.

Nada em `legacy/` e importado pelo backend/frontend ativo. Os testes ativos reforcam isso.

### `.artifacts/`

Artefatos locais, screenshots e perfil de browser/Edge gerado por verificacoes. Ignorado pelo Git. Contem arquivos `.db` e `.log` de browser, nao banco da aplicacao.

## 4. Fluxo Real Da Aplicacao

### Inicializacao Backend

`backend/app/main.py`:

- instancia `FastAPI(title="ForgeDesk API")`;
- configura CORS;
- inclui `api_router`;
- registra handlers para erros de dominio;
- registra handler para `RequestValidationError`;
- expoe `GET /` retornando `{"name": "ForgeDesk API"}`.

`backend/app/api/router.py` inclui:

- `health_router`
- `projects_router`
- `tasks_router`

Nao ha prefixo `/api` ou versionamento. As rotas sao expostas diretamente.

### Carregamento De Config

`backend/app/core/config.py` define `Settings(BaseSettings)` com:

- `app_env`
- `app_host`
- `app_port`
- `database_url`
- `allowed_projects_root`
- `backend_cors_origin`
- `omniroute_base_url`
- `omniroute_api_key`
- `default_qualification_model`

`SettingsConfigDict(env_file=".env", extra="ignore")` le `.env` relativo ao working directory do processo.

Risco operacional:

- se rodar Uvicorn dentro de `backend/`, ele tende a ler `backend/.env`;
- se rodar da raiz, pode ler `.env` da raiz;
- no Docker Compose, as variaveis sao injetadas explicitamente e a leitura do `.env` pelo Pydantic e menos relevante.

`get_settings()` e cacheado por `lru_cache`, entao mudancas de ambiente em runtime nao sao percebidas sem `get_settings.cache_clear()` ou restart.

`backend/app/db/session.py` chama `get_settings()` no import e cria `engine = create_async_engine(settings.database_url, future=True)`. Isso fixa o engine no import do modulo.

### CORS

`_cors_origins()` em `backend/app/main.py`:

- le `BACKEND_CORS_ORIGIN`;
- default `http://localhost:3000`;
- adiciona automaticamente `http://127.0.0.1:3000` quando o origin configurado e localhost, e vice-versa.

Nao ha wildcard, mas CORS nao e mecanismo de autenticacao.

### Autenticacao

Nao existe autenticacao.

Nao ha:

- login;
- usuario;
- sessao;
- API key propria para o ForgeDesk;
- permissao por projeto;
- CSRF;
- rate limit.

Qualquer cliente com acesso ao backend local pode registrar projetos, tarefas, briefings e gate decisions.

### Roteamento Backend

Health:

- `GET /health`

Projects:

- `GET /projects`
- `POST /projects`
- `GET /projects/{project_id}`

Tasks e gates:

- `POST /projects/{project_id}/tasks`
- `GET /projects/{project_id}/tasks`
- `GET /tasks/{task_id}`
- `POST /tasks/{task_id}/qualify`
- `POST /tasks/{task_id}/briefing`
- `PUT /tasks/{task_id}/briefing`
- `GET /tasks/{task_id}/briefing`
- `POST /tasks/{task_id}/briefing/validate`
- `POST /tasks/{task_id}/blocks`
- `GET /tasks/{task_id}/blocks`
- `POST /tasks/{task_id}/decomposition/validate`
- `POST /tasks/{task_id}/execution-plan`
- `PUT /tasks/{task_id}/execution-plan`
- `GET /tasks/{task_id}/execution-plan`
- `POST /tasks/{task_id}/execution-strategy/validate`
- `POST /tasks/{task_id}/gate-decisions`
- `GET /tasks/{task_id}/gate-decisions`

### Roteamento Frontend

`frontend/src/app/page.tsx` e uma tela unica com tres colunas:

- esquerda: projetos;
- centro: tasks do projeto selecionado;
- direita: detalhes da task, briefing, blocks, strategy, gate decisions.

Fluxo de carregamento:

1. `useEffect` inicial chama `loadHealth()` e `loadProjects()`.
2. Quando `selectedProjectId` muda, chama `loadTasks(projectId)`.
3. Quando `selectedTaskId` muda, chama:
   - `loadBriefing(taskId)`;
   - `loadTaskBlocks(taskId)`;
   - `loadExecutionPlan(taskId)`;
   - `loadGateDecisions(taskId)`.

O frontend nao usa roteamento por URL para task/projeto. Estado de selecao e local em React state.

### Pipeline Atual De Task

#### Criacao De Project

Frontend envia:

- `name`
- `host_path`
- `container_path`
- `description`

Backend em `ProjectService.create_project()`:

- valida paths antes na rota via `PathService`;
- persiste `Project`;
- trata `IntegrityError` como conflito de `host_path` duplicado.

Validacoes:

- `host_path` existe;
- `host_path/.git` existe;
- `container_path` nao e blank;
- se `ALLOWED_PROJECTS_ROOT` estiver definido, `host_path` precisa estar dentro dele.

Importante: `container_path` nao e validado como caminho real, apenas string nao vazia.

#### Criacao De Task

`TaskService.create_task()`:

- exige Project existente;
- cria `Task` com:
  - `title`;
  - `original_request`;
  - `status="received"`.

Nao chama IA nem cria briefing automaticamente.

#### Qualificacao

`POST /tasks/{task_id}/qualify`:

1. Busca Task.
2. Chama `TaskQualificationService._qualify_with_provider()`.
3. Provider default e `OmniRouteQualificationClient`.
4. OmniRoute recebe apenas `task.title` e `task.original_request`.
5. A resposta vira `QualificationDecision`.
6. O service cria `GateDecision(gate="qualification")`.
7. `_apply_gate_decision_to_task()` atualiza `Task.status`.

Status resultantes:

- `qualification + continue` -> `ready_for_briefing`.
- `qualification + ask_user` -> `qualifying`.
- `qualification + blocked` -> `blocked` e `closed_at`.
- `qualification + needs_human` -> `needs_human`.

Falhas do provider nao retornam erro HTTP. Elas viram uma gate decision:

```text
decision = needs_human
reason = Automatic qualification failed: ...
```

#### Briefing

Briefing e manual:

- `POST /tasks/{task_id}/briefing`
- `PUT /tasks/{task_id}/briefing`
- `GET /tasks/{task_id}/briefing`

Campos:

- objective
- included_scope
- excluded_scope
- affected_users
- expected_flow
- rules_and_exceptions
- integrations
- acceptance_criteria
- open_questions
- assumptions
- risks
- status

`briefings.task_id` tem unique constraint. Uma Task pode ter no maximo um Briefing.

Nao ha regra exigindo que a task esteja `ready_for_briefing` antes de criar briefing. Isso e uma liberdade/bypass atual.

#### Validacao De Briefing

`POST /tasks/{task_id}/briefing/validate`:

- nao chama IA;
- usa `BriefingValidationService`;
- se briefing nao existe, gera `ask_user`;
- se campos obrigatorios faltam, gera `ask_user`;
- se ha risco/premissa com termos de decisao humana, gera `needs_human`;
- se ha sinais de inviabilidade/bloqueio, gera `blocked`;
- se completo, gera `continue`.

Campos minimos para continue:

- `objective`;
- `included_scope`;
- `acceptance_criteria`;
- `open_questions` precisa estar vazia ou ser uma expressao exata reconhecida como sem pendencias.

Status resultantes:

- `briefing + continue` -> `briefing_ready`.
- `briefing + ask_user` -> `qualifying`.
- `briefing + blocked` -> `blocked`.
- `briefing + needs_human` -> `needs_human`.

#### TaskBlocks / Decomposicao

`POST /tasks/{task_id}/blocks`:

- exige `Task.status == "briefing_ready"`;
- cria `TaskBlock` como artefato de planejamento;
- nao executa nada.

Campos:

- title
- description
- area
- order_index
- depends_on
- acceptance_criteria
- status: `planned`, `blocked`, `skipped`

`POST /tasks/{task_id}/decomposition/validate`:

- exige `briefing_ready`;
- lista blocks;
- cria gate decision interna `gate="decomposition"`;
- manual `gate=decomposition` e bloqueado em `POST /gate-decisions`.

Semantica:

- sem blocks -> `ask_user`;
- block incompleto -> `ask_user`;
- block bloqueado ou texto de bloqueio -> `blocked`;
- risco/decisao humana/conflito -> `needs_human`;
- todos completos -> `continue`.

`decomposition + continue` nao altera `Task.status`; a task permanece `briefing_ready`.

#### TaskExecutionPlan / Estrategia De Coordenacao

`POST /tasks/{task_id}/execution-plan` e `PUT /tasks/{task_id}/execution-plan`:

- exigem `Task.status == "briefing_ready"`;
- exigem pelo menos uma gate decision `decomposition + continue`;
- exigem ao menos um TaskBlock `planned` completo;
- criam/atualizam um artefato de planejamento;
- nao executam agentes.

Campos:

- strategy_summary
- required_agent_roles
- block_order
- risk_notes
- human_approval_required
- status: `draft`, `ready`, `needs_revision`, `blocked`

`POST /tasks/{task_id}/execution-strategy/validate`:

- exige as mesmas pre-condicoes de estrategia;
- se nao ha plano, gera `ask_user`;
- se plano incompleto, gera `ask_user`;
- se `human_approval_required=true` e o texto nao indicar observacao apenas, gera `needs_human`;
- se status `blocked`, gera `blocked`;
- se status `ready` e campos completos, gera `continue`;
- cria gate decision interna `gate="execution_strategy"`.

`execution_strategy + continue` nao altera `Task.status`, nao cria execution, nao chama Git e nao inicia agentes.

#### GateDecision Manual

`POST /tasks/{task_id}/gate-decisions` aceita manualmente apenas gates:

- `qualification`
- `briefing`
- `risk`

Apesar de o schema aceitar `decomposition` e `execution_strategy`, o service rejeita esses dois quando vindos do endpoint manual.

Validacoes:

- `ask_user` exige `questions`;
- `blocked` exige `reason`;
- `needs_human` exige `reason` ou `questions`;
- `continue` exige `reason` ou `evidence`.

Risco: manual `briefing + continue` pode colocar a Task em `briefing_ready` mesmo sem Briefing persistido ou com Briefing incompleto, porque essa validacao completa so existe no endpoint `/briefing/validate`.

### Persistencia

Persistencia e feita por commits diretos em cada service.

Nao ha unidade de trabalho de alto nivel envolvendo multiplas chamadas HTTP. Cada endpoint conclui seu proprio commit.

`TaskService.create_gate_decision()` adiciona `GateDecision` e tambem modifica `Task` na mesma session antes de `commit()`.

Nao ha idempotency key, lock, optimistic concurrency ou controle de duplicidade de gates.

### Tratamento De Erro

Erros de dominio:

- `ValidationError` -> 422
- `NotFoundError` -> 404
- `ConflictError` -> 409
- `ExternalServiceError` -> 502

`ExternalServiceError` existe, mas o caminho real de OmniRoute usa `QualificationProviderError`, que e convertido para gate `needs_human`, nao para 502.

Erros Pydantic/FastAPI:

- `RequestValidationError` vira payload padrao `{code, detail}` com primeira mensagem normalizada.

Erros inesperados:

- caem no comportamento default do FastAPI/Uvicorn.
- nao ha handler global, logging customizado ou redacao de detalhes.

## 5. Arquitetura Dos Agentes

### O Que Existe

Nao existem agentes reais no runtime ativo.

Existe apenas:

- um provider LLM para qualificacao (`OmniRouteQualificationClient`);
- services deterministicas que simulam gates iniciais;
- campos de planejamento que mencionam papeis futuros (`required_agent_roles`);
- docs que definem papeis de agentes.

### Tipos De Agentes Planejados

`docs/AGENT_ROLES.md` define tres categorias conceituais:

- Control Agents:
  - Intake Agent
  - Scope Agent
  - Planner Agent
  - Decomposer Agent
  - Execution Coordinator
  - Reviewer Agent
  - Release Agent
  - Memory Agent
- Execution Agents:
  - Backend Builder
  - Frontend Builder
  - Database Builder
  - Integration Builder
  - QA/Test Builder
  - DevOps/Config Builder
  - Docs Builder
  - Fix Agent
- External Executors:
  - ferramentas de terminal;
  - runtimes locais;
  - providers LLM;
  - Git;
  - SWE ou similar como opcional.

### Responsabilidades Ativas Hoje

Responsabilidades reais implementadas:

- Intake/qualification parcial: `TaskQualificationService` + OmniRoute.
- Scope/briefing parcial: formulario manual e `BriefingValidationService`.
- Decomposition parcial: `TaskBlock` + `DecompositionValidationService`.
- Execution strategy parcial: `TaskExecutionPlan` + `ExecutionStrategyValidationService`.

Nao implementado:

- selecao real de agentes;
- execucao por agentes;
- handoff entre agentes;
- tool permissions por agente;
- logs por agente;
- retry/fix loop;
- review agent;
- release agent;
- memory agent.

### Comunicacao Entre Agentes

Nao existe comunicacao entre agentes porque agentes nao existem no runtime.

O unico encadeamento e via banco:

```text
Task.status + Briefing + TaskBlock + TaskExecutionPlan + GateDecision history
```

### Compartilhamento De Contexto

O provider OmniRoute recebe somente:

- `Task.title`
- `Task.original_request`

Ele nao recebe:

- Project metadata;
- host/container path;
- conteudo de arquivos;
- Briefing anterior;
- historico de GateDecision;
- docs do projeto.

As validacoes deterministicas leem apenas os artefatos relacionados ao gate que estao no banco.

### Orquestracao

Orquestracao atual e manual e endpoint-driven:

- usuario/ frontend chama a proxima acao;
- backend valida pre-condicoes;
- backend cria gate decision.

Nao ha orquestrador central que avance automaticamente a Task.

### Limitacoes Atuais

- Agentes sao apenas desenho conceitual.
- `TaskExecutionPlan.required_agent_roles` e texto livre, nao referencia agentes cadastrados.
- Nao ha registry de agentes.
- Nao ha contrato de input/output por agente.
- Nao ha execucao assíncrona.
- Nao ha eventos, filas ou workers.
- Nao ha controle de permissao por agente.

## 6. Gestao De Contexto/Memoria

### Onde O Contexto E Armazenado

Contexto persistido hoje:

- `projects`: metadata de repositorio/contexto.
- `tasks`: titulo, pedido original, status.
- `briefings`: contrato manual da tarefa.
- `gate_decisions`: decisoes, perguntas, evidencias.
- `task_blocks`: decomposicao de planejamento.
- `task_execution_plans`: estrategia futura de coordenacao.

Nao ha tabela de memoria.

Nao ha:

- embeddings;
- vector store;
- sumarizacao automatica;
- memory scope por projeto;
- preferencias do usuario;
- memoria longa;
- historico conversacional ativo.

### Como O Contexto E Propagado

Propagacao atual:

- frontend seleciona Project e Task em state local;
- backend busca entidades por UUID;
- services leem entidades relacionadas no banco;
- qualification provider recebe apenas titulo e pedido original;
- gate decisions sao acumuladas e exibidas na UI.

Nao existe objeto de contexto consolidado da Task.

### Como O Contexto E Resumido

Nao ha sumarizacao automatica.

Campos de texto livre funcionam como pseudo-sumarios manuais:

- `Briefing.objective`
- `Briefing.acceptance_criteria`
- `TaskExecutionPlan.strategy_summary`
- `GateDecision.evidence`

### Riscos De Context Drift

Riscos reais:

- Gate decisions podem se acumular e se contradizer sem resolucao/estado de "decisao vigente".
- Manual gate decision pode mudar `Task.status` sem atualizar Briefing.
- Briefing pode ser editado depois de gate `briefing + continue`, mas gates antigos continuam no historico sem invalidação.
- Execution plan pode ficar baseado em TaskBlocks antigos; nao ha versao ou snapshot.
- Provider de qualificacao nao ve projeto nem briefing, entao pode qualificar com contexto insuficiente.
- `ready_for_briefing` e `briefing_ready` sao nomes proximos e facil de confundir.

### Limites Atuais

- Textos livres sem schema estruturado para escopo, riscos, agentes ou criterios.
- Sem versionamento de artefatos.
- Sem auditoria de quem alterou.
- Sem snapshot de contexto usado para uma decisao.
- Sem mecanismo para marcar perguntas respondidas.

## 7. Integracao OmniRoute/Providers

### Provider Configurado

Provider ativo:

- `OmniRouteQualificationClient` em `backend/app/services/qualification_provider.py`.

Variaveis:

- `OMNIROUTE_BASE_URL`
- `OMNIROUTE_API_KEY`
- `DEFAULT_QUALIFICATION_MODEL`

Default:

- `cx/gpt-5.4-mini`

O `.env` local da raiz contem `OMNIROUTE_API_KEY` com valor real. O valor foi propositalmente omitido neste documento.

### Endpoint Chamado

O client normaliza base URL:

- se termina com `/chat/completions`, usa como esta;
- senao concatena `/chat/completions`.

Payload enviado:

- `model`
- `stream: False`
- `temperature: 0`
- `response_format: {"type": "json_object"}`
- `messages` com system prompt e user prompt.

### Estrategia De Fallback

Nao ha fallback para outro provider/modelo.

Fallback real:

- qualquer falha do provider vira `QualificationDecision(decision="needs_human")`.
- isso registra uma GateDecision na Task.

Nao ha:

- fallback de modelo;
- fallback de endpoint;
- fallback local;
- retry;
- circuit breaker;
- cache de resposta.

### Balanceamento

Nao existe balanceamento.

### Quota

Nao ha tratamento especifico de quota/rate limit.

HTTP 429 vira `QualificationProviderError`, depois gate `needs_human`.

### Retry

Nao ha retry.

Uma falha temporaria de rede ou OmniRoute cria imediatamente `needs_human`.

### Timeout

`httpx.AsyncClient(timeout=30)`.

Timeout fixo, nao configuravel por env.

### Streaming

O client envia `stream=False`.

Nao ha parser SSE, streaming de tokens ou streaming para frontend.

Problema conhecido: se OmniRoute responder em streaming apesar de `stream=False`, ou se retornar chunks SSE, `_parse_response()` nao vai entender e a qualificacao vira `needs_human`.

### Parser

`_parse_response()` aceita:

1. objeto JSON direto com chave `decision`; ou
2. formato OpenAI-like `choices[0].message.content`, com content sendo string JSON valida.

Nao aceita:

- JSON em markdown fence;
- texto antes/depois do JSON;
- tool calls;
- `choices[0].delta`;
- multiple choices;
- schema alternativo;
- campos extras problemáticos se Pydantic rejeitar.

### Prompt

`QUALIFICATION_SYSTEM_PROMPT` instrui o provider a agir como Intake/Scope Agent interno e retornar JSON com:

- decision;
- reason;
- questions;
- evidence;
- confidence.

O prompt explicita que Gate 1 nao valida briefing completo e nao executa nada.

### Problemas Conhecidos Na Integracao

- `.env` raiz define `DEFAULT_ASK_MODEL`, mas codigo ativo usa `DEFAULT_QUALIFICATION_MODEL`; `DEFAULT_ASK_MODEL` e ignorado.
- `docs/CURRENT_STATE.md` menciona smoke real com `host.docker.internal:20128`; isso funciona dentro de Docker, mas para backend local no host pode precisar `localhost:20128`.
- Falhas externas sao transformadas em `needs_human`, o que pode misturar falha operacional com decisao humana real.
- Logs do provider registram scheme/netloc/path/model, mas nao ha request id ou task id no log.

## 8. Configuracao E Ambiente

### Variaveis De Ambiente Backend

Ativas em `Settings`:

- `APP_ENV` / `app_env`, default `local`.
- `APP_HOST` / `app_host`, default `127.0.0.1`.
- `APP_PORT` / `app_port`, default `9000` no codigo; Compose usa `BACKEND_PORT` para Uvicorn, nao `APP_PORT`.
- `DATABASE_URL`, obrigatoria para backend.
- `ALLOWED_PROJECTS_ROOT`, opcional.
- `BACKEND_CORS_ORIGIN`, default `http://localhost:3000`.
- `OMNIROUTE_BASE_URL`, opcional.
- `OMNIROUTE_API_KEY`, opcional.
- `DEFAULT_QUALIFICATION_MODEL`, default `cx/gpt-5.4-mini`.

Variaveis Compose adicionais:

- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_PORT`
- `BACKEND_PORT`
- `FRONTEND_PORT`

### Variaveis Frontend

- `NEXT_PUBLIC_API_BASE_URL`, default `/backend-api`.
- `BACKEND_INTERNAL_API_BASE_URL`, usado pelo rewrite do Next.

### Arquivos `.env`

Raiz:

- `.env.example`: apenas Postgres/ports.
- `.env`: contem segredo real de OmniRoute e `DEFAULT_ASK_MODEL` ignorado pelo runtime ativo.

Backend:

- `backend/.env.example`: contem `DATABASE_URL=postgresql://forgedesk:forgedesk@localhost:5432/forgedesk`.

Risco: esse exemplo provavelmente e fragil para `create_async_engine`; o formato usado no Compose e nos testes e `postgresql+asyncpg://...`.

Frontend:

- `frontend/.env.local.example`: define `/backend-api` e `http://localhost:8000`.

### Portas

Default:

- Frontend: `3000`.
- Backend: `8000`.
- Postgres: `5432`.
- OmniRoute local citado nos docs: `20128`.

### Servicos Obrigatorios

Para rodar o fluxo ativo com persistencia:

- PostgreSQL.
- Backend FastAPI.
- Frontend Next.js.

Para qualificar Task com IA:

- OmniRoute acessivel.
- `OMNIROUTE_API_KEY`.
- `OMNIROUTE_BASE_URL`.

Sem OmniRoute, a Task ainda pode ser criada e briefing/gates manuais funcionam. `qualify` registra `needs_human`.

### Persistencia Local

Persistencia principal:

- volume Docker `postgres-data`.

Outros volumes:

- `frontend-node-modules`.
- `frontend-next`.

Arquivos `.db` encontrados em `.artifacts/edge-context-check` pertencem a perfil de browser/Edge, nao a aplicacao.

## 9. Banco De Dados E Persistencia

### Banco

PostgreSQL e o unico banco suportado de verdade.

### Migrations

Alembic em `backend/app/db/migrations/versions/`:

1. `0001_initial_schema.py`
   - cria `projects`.
2. `0002_task_briefing_gate_core.py`
   - cria `tasks`;
   - cria `briefings`;
   - cria `gate_decisions`.
3. `0003_ready_for_briefing_status.py`
   - adiciona status `ready_for_briefing`.
4. `0004_task_blocks_decomposition_gate.py`
   - cria `task_blocks`;
   - adiciona gate `decomposition`.
5. `0005_task_execution_plan_strategy_gate.py`
   - cria `task_execution_plans`;
   - adiciona gate `execution_strategy`.

### Tabelas

#### `projects`

Modelo: `backend/app/models/project.py`

Campos:

- `id` UUID PK.
- `name`.
- `host_path`, unique.
- `container_path`.
- `repo_url`.
- `default_branch`.
- `description`.
- `created_at`.
- `updated_at`.

Riscos:

- `host_path` e validado como caminho local no runtime backend.
- Em Docker, path Windows real nao existe dentro do container; o operador provavelmente precisa usar `/host-projects/...`, apesar do nome `host_path`.
- `container_path` nao e validado como existente.

#### `tasks`

Modelo: `backend/app/models/task.py`

Campos:

- `id` UUID PK.
- `project_id` FK `projects.id` com cascade.
- `title`.
- `original_request`.
- `status`.
- timestamps.
- `closed_at`.

Status permitidos:

- `received`
- `qualifying`
- `ready_for_briefing`
- `briefing_ready`
- `blocked`
- `needs_human`
- `cancelled`

Nao existem estados de execucao como `planned`, `executing`, `reviewing`, `delivered`.

#### `briefings`

Modelo: `backend/app/models/briefing.py`

Um briefing por task via `UniqueConstraint("task_id")`.

Status:

- `draft`
- `ready`
- `approved`
- `needs_revision`

Campos sao texto livre. Nao ha estrutura normalizada para criterios de aceite, riscos, decisoes, perguntas etc.

#### `gate_decisions`

Modelo: `backend/app/models/gate_decision.py`

Gates permitidos:

- `qualification`
- `briefing`
- `risk`
- `decomposition`
- `execution_strategy`

Decisoes:

- `continue`
- `ask_user`
- `needs_human`
- `blocked`

Historico append-only. Nao ha gate "resolvido", "vigente", "superseded" ou snapshot.

#### `task_blocks`

Modelo: `backend/app/models/task_block.py`

Status:

- `planned`
- `blocked`
- `skipped`

Nao representa job executavel. Nao tem `started_at`, `finished_at`, output, logs ou agent id.

Nao ha constraint de unicidade para `order_index`. Duplicidade e detectada apenas pela validacao de decomposicao, depois que dados ja foram persistidos.

#### `task_execution_plans`

Modelo: `backend/app/models/task_execution_plan.py`

Um plano por task via `UniqueConstraint("task_id")`.

Status:

- `draft`
- `ready`
- `needs_revision`
- `blocked`

Nao representa execucao tecnica. Nao tem:

- executor_id;
- agent_id;
- execution_id;
- queued/running/completed/failed;
- started_at/finished_at;
- logs/output.

### Estrategia De Persistencia

- Commit por endpoint/service.
- Sem repository pattern formal.
- Services usam `AsyncSession` diretamente.
- Sem relacionamentos ORM declarados; consultas sao explicitas.
- Sem soft delete.
- Sem auditing de usuario/origem.
- Sem migrations reversiveis complexas alem dos downgrades simples.

### Riscos E Inconsistencias

- Modelos e migrations usam checks SQL em string; alteracoes de status exigem migrations cuidadosas.
- Docs conceituais listam estados muito mais amplos que o schema real.
- `gate_decisions.gate` possui `risk`, mas nao existe risk service/gate automatico.
- `GateDecisionValue` usa `continue`, enquanto `docs/RUN_STATE_MODEL.md` usa conceitualmente `pass`, `approve_required`, `execute`, etc.
- Sem locks/idempotencia, chamadas concorrentes podem registrar multiplas gate decisions e sobrescrever status da Task em ordem nao deterministica.

## 10. Observabilidade E Logs

### Logging Existente

`backend/app/services/qualification_provider.py` cria logger e registra:

- destino OmniRoute sem query/path completo sensivel;
- model;
- tipo de erro;
- status code quando HTTPStatusError.

Uvicorn e Alembic tambem logam via suas configuracoes padrao.

### Health

`GET /health`:

- executa `SELECT 1`;
- retorna `status="ok"` se DB ok;
- retorna `status="degraded"` se DB falha.

Nao verifica:

- OmniRoute;
- frontend;
- migrations pendentes;
- versao do schema;
- disco/volume;
- permissao em `/host-projects`;
- Git availability;
- model availability.

### Tracing/Monitoring

Nao existe:

- OpenTelemetry;
- Prometheus;
- Sentry;
- structured logs;
- request IDs;
- task IDs em logs;
- metrics de latencia;
- audit trail operacional.

### Debug

Debug atual e via:

- logs Uvicorn;
- logs Alembic;
- resposta JSON de erro;
- testes.

### Pontos Cegos

- Nao ha visibilidade central de chamadas OmniRoute por Task.
- Nao ha duracao de request por endpoint.
- Nao ha rastreio de transicao de status.
- Nao ha log dos payloads de gate, salvo persistencia em DB.
- Nao ha diferenca observavel entre provider fora do ar e decisao humana real, exceto string `Automatic qualification failed`.

## 11. Seguranca

### Auth E Permissoes

Nao ha autenticacao/autorizacao.

Impacto:

- qualquer processo com acesso ao backend local pode cadastrar paths e tasks;
- qualquer processo pode registrar gate decisions manuais;
- qualquer processo pode ler projetos e pedidos originais.

Como ainda nao ha executor/Git ativo, o impacto operacional e limitado hoje, mas sera critico antes de adicionar agentes que leem/escrevem arquivos.

### Secrets

Risco real encontrado:

- `.env` local contem `OMNIROUTE_API_KEY` com valor real.
- O arquivo e ignorado por `.gitignore`, mas existe no workspace.
- Este handoff nao reproduz o valor.

Recomendacao:

- rotacionar a chave se ela foi compartilhada fora da maquina;
- manter `.env` fora de artefatos e logs;
- considerar `.env.local` separado por servico.

### Path Exposure

`PathService` valida existencia e `.git`, mas por default `ALLOWED_PROJECTS_ROOT` e `None`.

Risco:

- se backend estiver acessivel fora da maquina local, um cliente pode tentar registrar qualquer repo visivel ao processo backend.

Mitigacao recomendada:

- exigir `ALLOWED_PROJECTS_ROOT`;
- em Docker, usar `/host-projects` como raiz permitida;
- recusar paths fora do mount.

### Prompt Injection

Atualmente OmniRoute recebe somente titulo e pedido original.

Riscos:

- prompt injection no pedido original pode tentar manipular o Intake Agent;
- o system prompt tenta restringir para JSON e nao executar comandos;
- parser exige JSON, mas nao ha validacao semantica profunda alem das regras de campos.

Como o provider nao recebe conteudo de arquivos nem ferramentas, o risco operacional hoje e baixo. Aumentara muito quando agentes lerem arquivos ou executarem comandos.

### Vazamento De Contexto

Hoje a chamada OmniRoute envia:

- titulo da task;
- pedido original.

Nao envia arquivos do projeto. Ainda assim, pedidos podem conter informacoes sensiveis digitadas pelo usuario.

### CORS

CORS permite localhost/127.0.0.1 conforme configuracao. Isso protege navegadores em alguma medida, mas nao protege acesso direto a API.

### Acoes Destrutivas

Runtime ativo nao executa acoes destrutivas em arquivos/Git/DB alem de criar registros no banco.

Futuro risco:

- agentes/executores precisarao de politica de permissao, confirmacao e sandbox.

## 12. Dividas Tecnicas

### Dividas De Produto/Codigo

- README raiz desatualizado em relacao ao codigo ativo.
- `docs/SETUP.md` diz que variaveis de provider foram removidas, mas `OMNIROUTE_*` esta ativo.
- Docs conceituais usam estados/gates diferentes dos schemas reais.
- O runtime implementa Gate 3 e Gate 4 como planejamento, mas os nomes "execution-plan" e "execution-strategy" podem induzir a crer que executam algo.
- `risk` existe como gate manual, mas nao ha RiskValidationService.

### Dividas De Arquitetura

- Services sao instanciados como singletons no modulo de rotas (`task_service = TaskService()`), dificultando DI mais limpa.
- Nao ha camada de orquestracao; a UI decide a ordem chamando endpoints.
- Nao ha modelo de eventos/transicoes de estado.
- Nao ha versionamento de artefatos.
- Nao ha registry de agentes.
- Nao ha contratos estruturados para outputs de agentes.
- GateDecision e usado tanto como auditoria quanto como mecanismo de transicao de status.

### Dividas De Persistencia

- Sem idempotencia.
- Sem concurrency control.
- Sem unique/index para `TaskBlock(task_id, order_index)`.
- Sem invalidacao de gates quando artefatos base mudam.
- Sem constraints para impedir manual `briefing + continue` sem Briefing.

### Dividas De Frontend

- UI e tela unica com muito state local.
- Sem URL state/roteamento para projeto/task.
- Sem component library ou padrao de design consolidado.
- Testes frontend sao estaticos e pouco comportamentais.
- Labels e textos misturam ingles e portugues.
- Ainda usa emoji de pasta em `ProjectPanel`, destoando de uma UI operacional mais sobria.

### Dividas De Config/Operacao

- `backend/.env.example` usa URL possivelmente inadequada para SQLAlchemy async.
- `.env` raiz tem `DEFAULT_ASK_MODEL`, variavel morta no runtime atual.
- Sem `.env.example` raiz para OmniRoute, apesar de Compose aceitar `OMNIROUTE_*`.
- Backend Docker instala `gh`, mas runtime ativo nao usa GitHub CLI.
- Sem script unificado para setup/migrate/test.

### Dividas De Teste

- Testes backend sao bons para o slice atual, mas usam muito `InMemoryAsyncSession`, que pode divergir do comportamento SQLAlchemy/Postgres.
- Testes de integracao com DB existem, mas a suite passou rapidamente, indicando que parte significativa usa in-memory e introspeccao.
- Frontend nao testa fluxos reais com render/user interactions no slice ativo.
- Nao ha teste e2e Docker/Next/FastAPI juntos.
- Nao ha teste real de OmniRoute na suite automatizada.

## 13. Problemas Conhecidos

### Streaming

- O client OmniRoute envia `stream=False`.
- Nao ha suporte SSE.
- Se provider responder streaming, parser falha e Task vira `needs_human`.

### Parser

- Parser espera JSON direto ou `choices[0].message.content` com JSON puro.
- Markdown fences, texto misturado, tool calls e delta streaming quebram parsing.

### Race Conditions

- Chamadas concorrentes para `/qualify`, `/briefing/validate`, `/decomposition/validate` ou `/execution-strategy/validate` podem criar gate decisions duplicadas.
- Status da Task pode depender da ordem de commits.
- Nao ha lock por Task.

### Idempotencia

- Nenhum endpoint de gate e idempotente.
- Repetir `qualify` pode chamar provider varias vezes e registrar varias decisoes.

### Manual Gate Bypass

- `POST /gate-decisions` permite `briefing + continue` sem validar que Briefing existe ou esta completo.
- `qualification + continue` tambem pode ser manualmente registrado.
- Apenas `decomposition` e `execution_strategy` foram protegidos contra bypass manual.

### Config Local Inconsistente

- `.env` raiz contem `DEFAULT_ASK_MODEL`, ignorado.
- Codigo usa `DEFAULT_QUALIFICATION_MODEL`.
- `backend/.env.example` usa `postgresql://...`, enquanto Compose/testes usam `postgresql+asyncpg://...`.

### Docker Path Semantics

- Compose monta projetos em `/host-projects`.
- API pede `host_path`.
- `PathService` valida o path dentro do container.
- Um path Windows real pode falhar dentro do container; um path `/host-projects/...` funciona, mas nao e "host_path" no sentido literal do host.

### EBUSY / Locks De Arquivo

- Runtime ativo nao faz leitura/escrita de arquivos de projeto alem de validar paths.
- Nao ha tratamento de `EBUSY`, file locks ou retry de filesystem.
- `.artifacts/edge-context-check` contem DB/logs de browser que podem ter lock se um browser estiver usando o perfil, mas isso nao participa da aplicacao.

### Timeout

- OmniRoute timeout fixo de 30s.
- Sem configuracao, retry ou degradação diferenciada.

### Deadlocks

- Nao foram encontrados deadlocks reais no codigo ativo.
- Sem filas/workers/locks, o risco atual e mais de race/idempotencia que deadlock.

### Inconsistencias De Estado

- `Task.status` fica `briefing_ready` apos `decomposition + continue` e `execution_strategy + continue`; nao ha estado "planned".
- Briefing pode ser editado apos gates sem invalidar gates.
- TaskBlocks podem mudar depois de plano criado sem invalidar plano.
- GateDecision historico nao marca qual decisao esta vigente.

### Docs Divergentes

- `README.md` diz que Task/Briefing/GateDecision nao existem; eles existem.
- `docs/RUN_STATE_MODEL.md` descreve estados conceituais nao implementados.
- `docs/WORKFLOW_CONTRACT.md` descreve agentes/review/delivery ainda ausentes.

## 14. Estado Atual Do Projeto

Classificacao pragmatica:

```text
Estado: prototipo/fundacao funcional parcial
Estabilidade do slice atual: razoavel, com testes verdes
Pronto para producao: nao
Completo como produto: nao
Experimental: sim
Quebrado: nao para o slice testado; sim se avaliado contra o produto alvo completo
```

O que ja existe:

- Backend FastAPI.
- Frontend Next.js.
- PostgreSQL/Alembic.
- Project registration.
- Task Core.
- Qualification Gate via OmniRoute.
- Briefing manual.
- Briefing validation deterministica.
- TaskBlocks de planejamento.
- Decomposition validation deterministica.
- TaskExecutionPlan de planejamento.
- Execution strategy validation deterministica.
- GateDecision history.
- Docker Compose.
- Testes ativos verdes.

O que e parcial:

- Intake/Scope Agent: existe como provider/prompt de qualificacao, mas nao como agente com memoria/ferramentas.
- Briefing: manual, nao automatico.
- Gates: alguns implementados, sem orquestrador e sem risk gate real.
- Decomposicao: persistida, mas nao executavel.
- Estrategia: persistida, mas nao aciona agentes.
- UI: suficiente para operar o slice atual, nao para produto final.

O que parece planejado mas nao implementado:

- agentes proprios;
- execution coordination;
- execution runtime;
- builders especialistas;
- external executor adapter;
- review/fix loop;
- delivery/release;
- memory;
- Git operacional subordinado a Task;
- observabilidade avancada;
- auth/permissoes.

O que esta quebrado/inconsistente:

- docs desatualizados entre si;
- `.env` contem segredo local;
- variavel `DEFAULT_ASK_MODEL` nao usada;
- path semantics em Docker;
- manual gate bypass para briefing;
- ausencia de invalidacao de gates;
- ausencia de idempotencia.

## 15. Roadmap Tecnico Recomendado

### Prioridade 0 - Higiene De Estado

1. Atualizar `README.md` para refletir que Task/Briefing/Gates iniciais existem.
2. Corrigir `backend/.env.example` para `postgresql+asyncpg://...`.
3. Trocar `DEFAULT_ASK_MODEL` local por `DEFAULT_QUALIFICATION_MODEL` ou remover variavel morta.
4. Documentar explicitamente path esperado em Docker: `host_path` visivel ao backend ou renomear campos.
5. Rotacionar/remover segredo real de `.env` se houve qualquer compartilhamento.

### Prioridade 1 - Fechar Contrato De Estados

1. Definir se o schema atual vai continuar minimalista ou incorporar estados conceituais.
2. Criar transicoes formais de Task.status.
3. Separar "gate decision historica" de "estado vigente".
4. Invalidar gates quando Briefing/Blocks/Plan forem editados.
5. Bloquear manual `briefing + continue` sem briefing valido.

### Prioridade 2 - Risk Gate Real

1. Implementar `RiskValidationService`.
2. Decidir campos persistidos para risco/viabilidade.
3. Remover ou restringir gate manual `risk` ate haver contrato real.
4. Cobrir riscos destrutivos, credenciais, DB, API externa e Git.

### Prioridade 3 - Context Object

1. Criar um agregador de contexto da Task.
2. Incluir Project metadata e historico relevante em qualificacao/planejamento quando seguro.
3. Criar snapshot de contexto usado por cada gate.
4. Preparar base para Memory sem misturar memoria com briefing.

### Prioridade 4 - Agentes Reais

1. Implementar registry de agentes.
2. Definir input/output estruturado por agente.
3. Comecar por Control Agents:
   - Intake/Scope;
   - Planner;
   - Decomposer;
   - Reviewer.
4. So depois adicionar Execution Agents.
5. Manter External Executors plugaveis e subordinados.

### Prioridade 5 - Execucao Coordenada

1. Criar tabela de TechnicalOperation/Execution separada de Task.
2. Criar fila/worker ou mecanismo async claro.
3. Registrar logs/output/status por operacao.
4. Associar operacoes a TaskBlock.
5. Garantir que `Execution.completed` nao entrega Task automaticamente.

### Prioridade 6 - Observabilidade E Governanca

1. Structured logging com `task_id`, `gate`, `request_id`.
2. Health de OmniRoute opcional.
3. Auditoria de transicoes.
4. Idempotency keys para gates.
5. Métricas minimas: latencia, falhas provider, decisoes por gate.

### Prioridade 7 - UI Operacional

1. Adicionar URL state para project/task.
2. Separar componentes grandes do `task-core-panel.tsx`.
3. Mostrar timeline de gates com decisao vigente.
4. Diferenciar claramente planejamento vs execucao.
5. Criar modo auditoria/debug para historico bruto.

## 16. Fluxo Operacional Para Outro Engenheiro

### Rodar Localmente Com Docker

Na raiz:

```bash
docker compose up -d --build
```

Servicos esperados:

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Postgres: `localhost:5432`

Verificar health:

```bash
curl http://localhost:8000/health
```

### Rodar Split Local

1. Subir DB:

```bash
docker compose up -d db
```

2. Instalar backend:

```bash
python -m pip install -e backend
```

3. Configurar `DATABASE_URL` no ambiente ou em `backend/.env`.

Usar preferencialmente:

```env
DATABASE_URL=postgresql+asyncpg://forgedesk:forgedesk@localhost:5432/forgedesk
```

4. Rodar migrations:

```bash
cd backend
alembic upgrade head
```

5. Rodar backend:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

6. Instalar e rodar frontend:

```bash
pnpm --dir frontend install
pnpm --dir frontend dev
```

### Ordem Correta De Uso Na UI

1. Registrar Project.
2. Criar Task.
3. Qualificar Task.
4. Criar/editar Briefing.
5. Validar Briefing.
6. Criar TaskBlocks quando Task estiver `briefing_ready`.
7. Validar Decomposition.
8. Criar Execution Plan.
9. Validar Strategy.
10. Consultar Gate Decisions.

Nada depois disso executa agentes hoje.

### Como Debugar

Backend:

- verificar `GET /health`;
- olhar logs Uvicorn;
- checar env `DATABASE_URL`;
- checar migrations com `alembic current` e `alembic history`;
- testar endpoint direto com curl/httpie;
- para OmniRoute, validar base URL e modelo.

Frontend:

- checar `NEXT_PUBLIC_API_BASE_URL`;
- checar rewrite em `next.config.ts`;
- inspecionar Network para `/backend-api/...`;
- confirmar backend acessivel pelo server Next.

Banco:

- conectar em Postgres;
- consultar tabelas `projects`, `tasks`, `briefings`, `gate_decisions`, `task_blocks`, `task_execution_plans`;
- verificar constraints se migrations falharem.

### Como Testar

Backend:

```bash
cd backend
python -m pytest
```

Frontend:

```bash
cd frontend
pnpm test
```

Build frontend:

```bash
cd frontend
pnpm build
```

Observacao: o handoff validou testes, nao build Next completo.

### Como Adicionar Novo Provider

Hoje o ponto natural e `backend/app/services/qualification_provider.py`.

Passos recomendados:

1. Criar interface/protocolo para provider de qualificacao.
2. Separar `OmniRouteQualificationClient` de parser/prompt.
3. Adicionar config de provider/modelo.
4. Implementar retry/backoff se fizer sentido.
5. Garantir que falhas operacionais sejam distinguiveis de `needs_human`.
6. Cobrir parser com testes unitarios.

### Como Adicionar Novo Agente

Antes de implementar agente executor, criar contrato:

1. Definir papel no `docs/AGENT_ROLES.md`.
2. Definir input estruturado.
3. Definir output estruturado.
4. Definir permissões/ferramentas.
5. Definir qual gate chama o agente.
6. Persistir snapshot de contexto e resultado.
7. Adicionar testes de transicao de estado.

Evitar chamar agente diretamente a partir do frontend. O backend deve continuar sendo control plane.

### Como Adicionar Git Operacional

Nao reativar rotas antigas diretamente.

Sequencia recomendada:

1. Associar operacao Git a Task, nao Project solto.
2. Exigir briefing/gate/review conforme operacao.
3. Comecar por read-only (`status`, `diff`).
4. Persistir comando, stdout, stderr, return code.
5. Write actions (`commit`, `push`, `pr`) devem exigir politica/confirmacao.

## 17. Arquivos Mais Importantes

### Criticos De Backend

- `backend/app/main.py`: app, CORS, exception handlers.
- `backend/app/api/router.py`: roteamento ativo.
- `backend/app/api/routes/tasks.py`: principal surface API atual.
- `backend/app/services/task_service.py`: regra central de Task/GateDecision.
- `backend/app/services/task_qualification_service.py`: fluxo de qualificacao.
- `backend/app/services/qualification_provider.py`: OmniRoute/prompt/parser.
- `backend/app/services/briefing_validation_service.py`: Gate 2.
- `backend/app/services/decomposition_validation_service.py`: Gate 3.
- `backend/app/services/execution_strategy_validation_service.py`: Gate 4.
- `backend/app/services/project_service.py`: Project persistence.
- `backend/app/services/path_service.py`: validacao de paths.
- `backend/app/core/config.py`: env/config.
- `backend/app/db/session.py`: engine/session.
- `backend/app/db/base.py`: registro de metadata para Alembic.

### Modelos/Schemas

- `backend/app/models/project.py`
- `backend/app/models/task.py`
- `backend/app/models/briefing.py`
- `backend/app/models/gate_decision.py`
- `backend/app/models/task_block.py`
- `backend/app/models/task_execution_plan.py`
- `backend/app/schemas/task.py`
- `backend/app/schemas/project.py`
- `backend/app/schemas/common.py`
- `backend/app/schemas/health.py`

### Migrations

- `backend/app/db/migrations/env.py`
- `backend/app/db/migrations/versions/0001_initial_schema.py`
- `backend/app/db/migrations/versions/0002_task_briefing_gate_core.py`
- `backend/app/db/migrations/versions/0003_ready_for_briefing_status.py`
- `backend/app/db/migrations/versions/0004_task_blocks_decomposition_gate.py`
- `backend/app/db/migrations/versions/0005_task_execution_plan_strategy_gate.py`

### Criticos De Frontend

- `frontend/src/app/page.tsx`: orquestracao de estado e handlers.
- `frontend/src/components/task-core-panel.tsx`: UI principal de Task/Briefing/Gates.
- `frontend/src/components/project-panel.tsx`: Project UI.
- `frontend/src/lib/api.ts`: contrato HTTP.
- `frontend/src/lib/types.ts`: contrato TypeScript.
- `frontend/next.config.ts`: rewrite/proxy.
- `frontend/src/app/globals.css`: layout.

### Configs Centrais

- `docker-compose.yml`
- `backend/Dockerfile`
- `backend/pyproject.toml`
- `frontend/package.json`
- `frontend/pnpm-lock.yaml`
- `.env.example`
- `backend/.env.example`
- `frontend/.env.local.example`
- `.gitignore`

### Docs Centrais

- `docs/CURRENT_STATE.md`
- `docs/FORGEDESK_PRODUCT_SPEC.md`
- `docs/WORKFLOW_CONTRACT.md`
- `docs/AGENT_ROLES.md`
- `docs/RUN_STATE_MODEL.md`
- `docs/FORGEDESK_ROADMAP.md`
- `docs/GIT_OPERATIONS.md`
- `docs/LOOP_POLICY.md`

### Arquivos Perigosos/Sensiveis

- `.env`: contem segredo real de OmniRoute e nao deve ser exposto.
- `docker-compose.yml`: monta `C:/Users/Vitinho/Desktop/Projetos` em `/host-projects`.
- `backend/app/services/qualification_provider.py`: envia dados de Task para provider externo/local.
- Futuras rotas de Git/agentes devem ser tratadas como alta sensibilidade.

### Arquivos Legados

- `legacy/old-ask-build-swe/**`
- `legacy/old-chat-ask-git-runtime/**`

Nao importar no runtime ativo sem decisao explicita. Usar apenas como referencia.

## 18. Resumo Executivo Final

ForgeDesk hoje e uma fundacao funcional de Task Core, nao ainda uma plataforma completa de agentes. O backend e o frontend ativos permitem registrar projetos, criar tasks, qualificar a intencao inicial via OmniRoute, preencher briefing manual, validar gates iniciais, planejar decomposicao e registrar uma estrategia futura de coordenacao. Tudo isso persiste em PostgreSQL e esta coberto por testes ativos verdes.

Os pilares reais da arquitetura atual sao:

- FastAPI como control plane.
- PostgreSQL/Alembic como fonte de estado.
- Task como unidade central.
- GateDecision como historico e mecanismo de transicao.
- OmniRoute apenas para Gate 1 de qualificacao.
- Next.js como workbench local.

Os maiores riscos sao:

- confundir o planejamento atual com execucao real;
- reativar legado Chat/Ask/Git/SWE como atalho e desfazer o realinhamento;
- permitir manual gate bypass para `briefing_ready`;
- crescer agentes sem antes resolver estado, contexto, idempotencia e auditoria;
- expor backend sem auth/path policy;
- deixar segredo real em `.env`;
- manter docs divergentes do codigo.

A direcao mais sustentavel e consolidar primeiro o control plane:

```text
Task + Briefing + Gates + Estado + Contexto + Auditoria
```

Depois disso, adicionar agentes reais e execucao coordenada como camadas subordinadas, nao como substituto do ciclo de vida da Task. O projeto esta no caminho correto conceitualmente, mas ainda esta na fase de fundacao/prototipo operacional. A proxima engenharia deve resistir a implementar executor antes de fechar contratos de estado, contexto e review.
