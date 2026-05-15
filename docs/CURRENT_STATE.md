# Current State

Este documento descreve o estado observado no repositorio. Quando algo nao aparece no codigo ou na configuracao, esta marcado como planejado ou a confirmar.

## Implementado

### Estrutura

- Backend FastAPI em `backend/`.
- Frontend Next.js em `frontend/`.
- Banco PostgreSQL com SQLAlchemy, asyncpg e Alembic.
- Docker Compose com servicos `db`, `backend` e `frontend`.
- Frontend usa pnpm.
- Backend Dockerfile instala `git` e `gh`.

### Persistencia

Modelos/tabelas encontrados:

- `projects`;
- `chats`;
- `messages`;
- `executions`.

A migration inicial cria as tabelas e constraints principais, incluindo:

- `projects.host_path` unico;
- relacionamento chat/projeto;
- mensagens por chat;
- execucoes por chat/projeto;
- constraint `mode = 'safe_run'`;
- indice para uma execucao ativa por chat.

### Endpoints Relevantes

- `GET /health`;
- `GET /projects`;
- `POST /projects`;
- `GET /projects/{project_id}`;
- `GET /projects/{project_id}/chats`;
- `POST /projects/{project_id}/chats`;
- `GET /chats/{chat_id}`;
- `GET /chats/{chat_id}/messages`;
- `POST /chats/{chat_id}/messages`;
- `POST /chats/{chat_id}/ask`;
- `POST /executions`;
- `GET /executions/{execution_id}`;
- `GET /chats/{chat_id}/executions`;
- `POST /executions/{execution_id}/refresh`;
- `GET /projects/{project_id}/git/status`;
- `GET /projects/{project_id}/git/diff`;
- `POST /projects/{project_id}/git/commit`;
- `POST /projects/{project_id}/git/pull-rebase`;
- `POST /projects/{project_id}/git/push`;
- `POST /projects/{project_id}/git/pr`.

### Ask / Read-only

Implementado no backend e no frontend.

Evidencias:

- `backend/app/services/ask_service.py`;
- `backend/app/schemas/ask.py`;
- rota `POST /chats/{chat_id}/ask`;
- `frontend/src/lib/api.ts` expõe `ask` e `createAsk`;
- `frontend/src/components/chat-panel.tsx` define `ChatRunMode` com default `ask`.

Comportamento observado:

- valida chat e projeto;
- impede path traversal quando `file_paths` e fornecido;
- limita extensoes lidas;
- limita contexto por `ask_context_max_bytes`;
- nao chama SWE-AF;
- persiste mensagem `user` e resposta `assistant`;
- se OmniRoute nao estiver configurado, persiste resposta `Ask provider is not configured.` com `provider: null`.

### Build / SWE-AF

Implementado como `safe_run`.

Evidencias:

- `ExecutionMode.SAFE_RUN`;
- `ExecutionService.create_execution`;
- `SweAfClient.create_safe_run`;
- chamada para `/api/v1/execute/async/swe-planner.build`;
- frontend mostra modo Build e botao `Start Build`;
- painel de execucoes lista e atualiza execucoes.

### Git E PR Manual

Implementado por backend.

Evidencias:

- `GitService`;
- rotas `/projects/{project_id}/git/...`;
- `backend/Dockerfile` instala `git` e `gh`;
- UI tem painel de Git status, diff, commit, pull rebase, push e PR;
- write actions exigem confirmacao.

### Docker Compose

Implementado.

Evidencias:

- `db` usa `postgres:16-alpine`;
- `backend` roda `alembic upgrade head` antes de `uvicorn`;
- `frontend` usa `node:22-alpine`;
- frontend ativa pnpm via Corepack;
- mount de projetos em `/host-projects`;
- backend aponta SWE-AF para `host.docker.internal`;
- backend expõe OmniRoute via `OMNIROUTE_BASE_URL`.

### Documentacao Existente

- `README.md`;
- `docs/SETUP.md`;
- `docs/USAGE.md`;
- `docs/GIT_OPERATIONS.md`;
- `docs/FORGEDESK_PRODUCT_SPEC.md`.

## Parcialmente implementado

### Ask Com Contexto De Arquivos

O backend aceita `file_paths` opcionais e le arquivos seguros quando fornecidos.

Parcial:

- UI atual expoe campo simples de arquivos relativos para Ask;
- o campo usa `README.md` como valor padrao;
- UI envia `file_paths` quando o campo tem valor;
- nao ha seletor avancado de arquivos;
- sem `file_paths`, o backend nao injeta README automaticamente.

### Estado De Execucao

Existe estado de Build em `executions.status`:

- `created`;
- `submitted`;
- `queued`;
- `running`;
- `completed`;
- `failed`;
- `cancelled`;
- `unknown`.

Parcial:

- nao ha estados persistidos especificos para ASKED, PLANNED, REVIEW_RUNNING, FIX_RUNNING, PASSED, BLOCKED, MAX_ITERATIONS_REACHED ou NEEDS_HUMAN.

### Relatorio Final

Existe campo `final_summary` em `executions`.

Parcial:

- nao foi encontrado artefato padronizado de FINAL_REPORT;
- nao ha contrato persistido para comandos executados, diff, review e pendencias em uma entidade de run.

### Review/Fix

Git status/diff, execucoes e mensagens ja podem apoiar review/fix.

Parcial:

- nao ha endpoint ou modo especifico de REVIEW;
- nao ha endpoint ou modo especifico de FIX;
- nao ha loop formal review -> fix -> review.

## Planejado

- PLAN como modo read-only separado.
- REVIEW como modo read-only/diff-only.
- FIX como modo write controlado por falha.
- FINAL_REPORT padronizado.
- `max_iterations` persistido ou formalizado.
- modelo separado de chat, task e run.
- rastreabilidade de plano, comandos, diff, review e resultado.
- estados de run controlados pelo ForgeDesk.
- Stop/Cancel operacional na UI.
- acionamento remoto como trigger futuro, mantendo execucao local.

## Fora do escopo atual

- transformar ForgeDesk em clone de Cline, OpenHands, Aider ou Archon;
- integrar varias ferramentas externas agora;
- LangGraph, Langfuse e Activepieces como dependencias;
- Telegram, WhatsApp e email no MVP;
- SaaS;
- multiusuario;
- execucao remota aberta na internet;
- PR automatico;
- comandos destrutivos sem aprovacao.

## Duvidas / a confirmar

- Se o backend tambem deve ler `README.md` por padrao quando clientes de API omitem `file_paths`.
- Se a resposta `Ask provider is not configured.` deve continuar sendo persistida ou se deve voltar a erro HTTP.
- Qual sera a entidade persistida para separar chat, task e run.
- Onde FINAL_REPORT deve ser armazenado: banco, artifact em disco, ou ambos.
- Como PLAN/REVIEW/FIX serao expostos na API.
- Se FIX deve reutilizar `safe_run` ou ter endpoint/config propria.
- Como cancelar execucoes remotas SWE-AF, caso o executor ofereca endpoint de cancelamento.
- Como mapear status remoto do SWE-AF para estados finais do ForgeDesk alem dos status atuais.
