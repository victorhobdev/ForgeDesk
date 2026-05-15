# Setup

Este guia descreve o setup operacional atual do ForgeDesk.

Para estado real e gaps, consulte `docs/CURRENT_STATE.md`. Para escopo e roadmap, consulte `docs/FORGEDESK_SCOPE.md` e `docs/FORGEDESK_ROADMAP.md`.

## Stack Atual

ForgeDesk roda localmente com:

- PostgreSQL;
- backend FastAPI em `backend/`;
- frontend Next.js em `frontend/`;
- SWE-AF acessado pelo backend para Build;
- OmniRoute opcional para Ask / Read-only;
- Git e GitHub CLI executados somente pelo backend.

Portas operacionais padronizadas:

- frontend: `http://localhost:3000`;
- backend: `http://localhost:8000`;
- PostgreSQL: `localhost:5432`;
- SWE-AF host: `http://host.docker.internal:8080` no Docker Compose;
- OmniRoute host: `http://host.docker.internal:20128/v1` no Docker Compose.

Observacao: o fallback interno do frontend usa `http://localhost:8000`, alinhado com `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

## Docker Compose

Da raiz do repo:

```bash
docker compose up -d --build
```

O Compose atual:

- sobe `db` com `postgres:16-alpine`;
- builda `backend` a partir de `backend/Dockerfile`;
- roda `alembic upgrade head` antes de iniciar Uvicorn;
- inicia backend em `0.0.0.0:8000`;
- inicia frontend com `node:22-alpine`;
- ativa pnpm via Corepack;
- expõe frontend em `localhost:3000`;
- monta `C:/Users/Vitinho/Desktop/Projetos` em `/host-projects`;
- usa `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

O frontend fala apenas com o backend e nao chama SWE-AF diretamente.

Ask / Read-only e o modo padrao. Ele usa OmniRoute a partir do backend por um endpoint OpenAI-compatible `/chat/completions`, permanece read-only e nunca cria execucao SWE-AF. Build e o modo explicito e usa o caminho existente `safe_run`.

## Local Database

Use Docker Compose se quiser apenas o PostgreSQL gerenciado pelo repo:

```bash
docker compose up db
```

Para a stack completa, continue preferindo `docker compose up -d --build`.

## Arquivo `.env` Da Raiz

Para Docker Compose, crie `C:\Users\Vitinho\Desktop\Projetos\ForgeDesk\.env`.

Exemplo:

```env
POSTGRES_DB=forgedesk
POSTGRES_USER=forgedesk
POSTGRES_PASSWORD=forgedesk
POSTGRES_PORT=5432

BACKEND_PORT=8000
FRONTEND_PORT=3000

OMNIROUTE_BASE_URL=http://host.docker.internal:20128/v1
OMNIROUTE_API_KEY=sua-chave
DEFAULT_ASK_MODEL=cx/gpt-5.4
```

Nao coloque segredo em `.env.example`.

## Backend Fora Do Docker

Use `backend/.env` quando rodar o backend diretamente no Windows.

Exemplo:

```env
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
BACKEND_CORS_ORIGIN=http://localhost:3000
DATABASE_URL=postgresql+asyncpg://forgedesk:forgedesk@localhost:5432/forgedesk
SWE_AF_BASE_URL=http://localhost:8080
SWE_PLANNER_HEALTH_URL=http://localhost:8003/health
SWE_FAST_HEALTH_URL=http://localhost:8004/health
SWE_HEALTH_ENABLED=false
OMNIROUTE_BASE_URL=http://localhost:20128/v1
OMNIROUTE_API_KEY=sua-chave
DEFAULT_ASK_MODEL=cx/gpt-5.4
```

O backend usa SQLAlchemy async. Para runtime local, prefira `postgresql+asyncpg://...`.

## Frontend Fora Do Docker

Use `frontend/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Instale e rode:

```bash
pnpm --dir frontend install
pnpm --dir frontend dev
```

## Cadastro De Projeto Em Docker

Quando backend roda no container, cadastre caminhos montados. No Docker Compose, o backend monta `C:/Users/Vitinho/Desktop/Projetos` em `/host-projects`, entao registre o projeto com o caminho montado em ambos os campos:

```text
host_path=/host-projects/NOME_DO_PROJETO
container_path=/host-projects/NOME_DO_PROJETO
```

Exemplo para o proprio ForgeDesk:

```text
host_path=/host-projects/ForgeDesk
container_path=/host-projects/ForgeDesk
```

Caminhos Windows diretos, como `C:\Users\Vitinho\Desktop\Projetos\ForgeDesk`, so devem ser usados quando o backend roda fora do Docker, porque o backend dentro do Compose resolve caminhos a partir do filesystem montado do container.

Use `/host-projects/ForgeDesk` como exemplo concreto deste repositorio sempre que o backend estiver rodando no Compose. O mesmo valor deve ser usado para `host_path` e `container_path`.

Windows paths, como `C:\Users\Vitinho\Desktop\Projetos\ForgeDesk`, so devem ser usados quando o backend roda diretamente no Windows fora do Docker.

## Validacoes Rapidas

```bash
docker compose config
docker compose up -d --build
docker compose ps
curl http://localhost:8000/health
curl http://localhost:8000/projects
```

Frontend:

```text
http://localhost:3000
```

Backend:

```text
http://localhost:8000/health
```

## Testes

Backend:

```bash
python -m pytest -q backend/tests/unit backend/tests/integration
```

Frontend:

```bash
pnpm --dir frontend test -- --runInBand
pnpm --dir frontend build
```

Se a suite completa falhar por ambiente local, consulte `docs/CURRENT_STATE.md` e rode primeiro os testes focados de Ask/Build/Git.

Este slice e PostgreSQL-only. `alembic upgrade head` e o caminho esperado para preparar schema. No Docker Compose, o comando do backend executa isso automaticamente antes de iniciar o Uvicorn, entao um banco novo nao deve quebrar `/projects`.

## Backend Runtime

Inicie o backend a partir de `backend/` com a porta local documentada:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

O backend controla:

- acesso ao banco;
- health checks e execucoes SWE-AF;
- validacao de caminhos de projeto;
- toda execucao de subprocessos Git e `gh`.

Quando roda no Docker Compose, o backend alcanca os servicos SWE-AF do host via:

- `SWE_AF_BASE_URL=http://host.docker.internal:8080`;
- `SWE_PLANNER_HEALTH_URL=http://host.docker.internal:8003/health`;
- `SWE_FAST_HEALTH_URL=http://host.docker.internal:8004/health`.

No Docker Compose, Ask alcanca OmniRoute do host via:

- `OMNIROUTE_BASE_URL=http://host.docker.internal:20128/v1`;
- `OMNIROUTE_API_KEY` fornecida pelo shell ou `.env`;
- `DEFAULT_ASK_MODEL=cx/gpt-5.4`.

Se `OMNIROUTE_API_KEY` estiver ausente, Ask ainda persiste o prompt do usuario e a resposta do assistente, e a mensagem do assistente deve ser exatamente `Ask provider is not configured.`. Build continua funcionando de forma independente.

## Frontend Runtime

Instale dependencias do frontend:

```bash
pnpm --dir frontend install
```

Inicie o servidor de desenvolvimento:

```bash
pnpm --dir frontend dev
```

Abra o frontend no browser; ele chama o backend definido em `NEXT_PUBLIC_API_BASE_URL`.

O gerenciador do frontend e pnpm. `frontend/pnpm-lock.yaml` deve continuar versionado para installs reproduziveis; `node_modules/` e `.next/` sao saidas locais geradas e devem permanecer ignoradas.

Depois do startup, o loop principal do operador deve expor:

- health do backend em `/health`;
- rotas de projeto, chat, mensagem e execucao no backend;
- turns de Ask / Read-only que permanecem read-only e turns de Build que criam execucoes `safe_run`;
- rotas backend de Git status e diff que encapsulam `git status` e `git diff`;
- rotas backend de escrita para commit, pull rebase, push e criacao de PR.

O fluxo do operador permanece: project -> chat -> message -> Ask ou Build -> status/result -> Git.

Para o fluxo operacional depois do startup, continue em `docs/USAGE.md`.
