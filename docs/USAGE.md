# Usage

Este documento descreve o uso operacional atual do ForgeDesk.

Para estado real, consulte `docs/CURRENT_STATE.md`. Para contrato futuro de fluxo, consulte `docs/WORKFLOW_CONTRACT.md`.

## Fluxo Atual

1. Start PostgreSQL, then run `alembic upgrade head`.
2. Start the backend with `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
3. Start the frontend with `pnpm --dir frontend dev`.
4. Register a local repository as a project with the Compose-safe path `/host-projects/ForgeDesk` when the backend runs in Docker Compose.
5. Create a chat for that project.
6. Use Ask / Read-only for quick questions, or switch to Build for an explicit `safe_run` execution.
7. Refresh execution state from the backend.
8. Inspect backend-mediated Git status and diff.
9. If needed, confirm backend write actions for commit, pull rebase, push, or PR creation.

In Docker Compose, register both `host_path` and `container_path` with the mounted container path. For ForgeDesk itself, that means `/host-projects/ForgeDesk` in both fields. Do not paste a direct Windows host path in that mode; Windows paths only work when the backend is running outside Docker because the backend container cannot resolve raw `C:\...` paths.

## Starting The App

Resumo operacional:

1. Subir a stack local.
2. Cadastrar um projeto.
3. Criar ou selecionar um chat.
4. Usar Ask / Read-only para perguntas rapidas.
5. Usar Build para execucao SWE-AF `safe_run`.
6. Acompanhar status em Executions.
7. Conferir Git status/diff.
8. Fazer commit, push ou PR somente com confirmacao explicita.

## Projetos

Um projeto representa um repositorio local validado pelo backend.

Campos principais:

- `name`;
- `host_path`;
- `container_path`;
- `repo_url`;
- `default_branch`;
- `default_model`;
- `description`.

No Docker Compose, use `/host-projects/...` para `host_path` e `container_path`.

## Chats

Chats agrupam mensagens e execucoes por projeto.

If you use Compose for the full stack, prefer `docker compose up -d --build` so the backend, frontend, and database all start with the current images.

Frontend dependencies are managed with pnpm. Keep `frontend/pnpm-lock.yaml` versioned, and do not commit generated `node_modules/` or `.next/` directories.

O frontend separa:

- selecao/criacao de projeto;
- selecao/criacao de chat;
- timeline de mensagens;
- composicao Ask/Build;
- painel de execucoes;
- painel Git.

## Ask / Read-only

Ask e o modo padrao.

Use para:

- perguntar sobre o projeto;
- pedir explicacao;
- diagnosticar sem alterar arquivos;
- obter orientacao rapida.

Garantias atuais:

- nao cria execucao SWE-AF;
- nao chama `swe-planner.build`;
- nao executa Git;
- nao faz commit, push ou PR;
- salva mensagem do usuario e resposta do assistente.

Estado atual importante:

- A project stores a local repository path that the backend validates before Git actions are allowed.
- A chat groups operator messages and execution history for that project.
- Ask / Read-only is the default chat mode. It is a prompt-first, read-only path that can optionally read safe text files inside the registered project, stores the user prompt plus assistant response, and does not create a SWE-AF execution.
- If the Ask provider is not configured, the chat still records the Ask turn and the assistant response is exactly `Ask provider is not configured.`.
- Build is the explicit execution mode. It keeps using the existing `safe_run` SWE-AF execution flow. It is slower and can modify files.
- Execution creation for this slice is limited to `safe_run` through backend routes.
- SWE-AF integration is backend-only. The browser never calls SWE-AF directly.
- backend aceita `file_paths` opcionais;
- UI atual envia os arquivos relativos informados no campo simples de contexto;
- o campo de contexto inicia com `README.md`;
- se OmniRoute nao estiver configurado, o backend persiste resposta indicando provider ausente com `provider: null`.

The operator flow is intentionally ordered as: project -> chat -> message -> Ask or Build -> status/result -> Git.

## Build / `safe_run`

Build e o modo explicito para execucao pesada.

Use quando:

- a tarefa pode alterar codigo;
- o usuario quer implementacao/correcao real;
- SWE-AF deve ser acionado.

Comportamento atual:

- cria mensagem do usuario;
- cria registro em `executions`;
- chama SWE-AF via `/api/v1/execute/async/swe-planner.build`;
- usa `project.container_path` como repo path do executor;
- persiste status, payload remoto, erro e resumo quando disponiveis.

## Executions

O painel Executions mostra apenas Build.

Status persistidos atualmente:

- `created`;
- `submitted`;
- `queued`;
- `running`;
- `completed`;
- `failed`;
- `cancelled`;
- `unknown`.

Ask aparece na timeline de mensagens, nao no painel Executions.

## Git

O painel Git chama rotas backend.

Read-only:

- status;
- diff.

Write com confirmacao:

- commit;
- pull rebase;
- push;
- PR via `gh pr create`.

Nenhuma acao Git write deve ser automatica por Ask ou Build.

## Modos Planejados

Os modos abaixo estao no contrato/roadmap, mas nao aparecem como endpoints ou estados persistidos no codigo atual:

- PLAN;
- REVIEW;
- FIX;
- FINAL_REPORT padronizado.

Consulte `docs/WORKFLOW_CONTRACT.md`, `docs/RUN_STATE_MODEL.md` e `docs/LOOP_POLICY.md`.
