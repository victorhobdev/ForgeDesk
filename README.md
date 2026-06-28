# ForgeDesk

Plataforma **local-first** de orquestração de tarefas técnicas com ciclo controlado por gates, agentes e entrega governada.

```
Projeto → Tarefa → Qualificação → Briefing → Gates → Planejamento → Execução → Revisão → Entrega
```

---

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.11+ / FastAPI / SQLAlchemy 2.0 (async) / Alembic |
| Banco | PostgreSQL 16 |
| Frontend | Next.js 15 / React 19 / TypeScript / pnpm |
| Infra | Docker Compose |
| LLM | OmniRoute (padrão: `cx/gpt-5.4-mini`) |
| Testes | pytest (84 testes) + node:test (3 testes) |

---

## Visão Geral

ForgeDesk é uma plataforma de orquestração de tarefas que estrutura o ciclo de vida de uma demanda técnica desde o registro até a entrega, passando por gates de controle, briefing estruturado, decomposição em blocos e planejamento de execução.

O fluxo real implementado hoje:

```
Project → Task → Qualification Gate (LLM) → Briefing manual → Briefing Gate
→ TaskBlocks (decomposição) → Decomposition Gate
→ Execution Plan (estratégia) → Strategy Gate
→ Histórico de GateDecisions + TaskContext
```

O backend expõe 68 endpoints REST, incluindo rotas para execução em sandbox, propostas de patch, revisão, aplicação, delivery Git e PR remoto. O frontend é uma SPA de três colunas (projetos, tarefas, detalhes).

---

## Funcionalidades Implementadas

### Projetos
- Cadastro de projetos com nome, caminho do repositório (host e container) e URL remota
- Validação de existência do diretório e `.git`

### Tarefas
- Criação com título e descrição original
- 7 macroestados: `received`, `qualifying`, `ready_for_briefing`, `briefing_ready`, `blocked`, `needs_human`, `cancelled`
- Transição de estado via gates

### Briefing
- Estrutura com 11 campos (objetivo, escopo, critérios de aceite, riscos, questões em aberto, etc.)
- 4 estados: `draft`, `ready`, `approved`, `needs_revision`
- Validação determinística que avança o estado da tarefa

### Gates
- 5 gates: `qualification`, `briefing`, `risk`, `decomposition`, `execution_strategy`
- Decisões: `continue`, `ask_user`, `needs_human`, `blocked`
- Gate de qualificação usa OmniRoute como provider LLM
- Demais gates usam validadores internos determinísticos

### Planejamento
- **TaskBlocks**: decomposição em blocos com dependências, área e ordem
- **ExecutionPlan**: estratégia, papéis de agente necessários, ordem de blocos, notas de risco
- Snapshot de contexto e idempotência em decisões de gate

### Execução (roteamento definido, integração parcial)
- Sandbox de execução (Runtime Alpha)
- Ciclo ExecutionIntent → ExecutionRequest → ExecutionOperation → ExecutionAttempt
- Provedor de agente autônomo com runner de comandos (allowlist)
- Artefatos, logs e resultados de execução

### Mudança Controlada (roteamento definido, integração parcial)
- PatchProposal com diff unificado, hash e metadados
- PatchReview com decisão determinística
- PatchApplication com backup e rollback

### Entrega (roteamento definido, integração parcial)
- GitDelivery: branch local, commit, rollback via revert
- RemotePR: push controlado, criação de PR via API, merge governado (squash), sync de status
- LocalChecks: verificações allowlistadas
- GuidedDeliveryFlow: fluxo em estágios

### Coordenação de Agentes
- AgentAssignment: atribuição sequencial de paths/blocos/capacidades
- AgentConflict: detecção de conflito entre agentes

### Auditoria
- TaskEvents: trilha de auditoria com tipo, entidade, metadados
- GovernedDeliveryLineage: árvore de lineage do ciclo de entrega

### Outros
- Approval Gate: política de permissão com preview
- Registry: cadastro de provedores e papéis de agente
- PermissionPolicy: controle de ações por política

---

## API (68 endpoints)

Rotas principais de task:

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Health check (banco) |
| GET/POST | `/projects` | Lista/cria projetos |
| GET | `/projects/{id}` | Detalhes do projeto |
| GET/POST | `/projects/{id}/tasks` | Lista/cria tarefas |
| GET | `/tasks/{id}/context` | Contexto consolidado |
| POST | `/tasks/{id}/qualify` | Gate de qualificação |
| GET/POST/PUT | `/tasks/{id}/briefing` | CRUD do briefing |
| POST | `/tasks/{id}/briefing/validate` | Valida briefing |
| GET/POST | `/tasks/{id}/blocks` | Task blocks |
| POST | `/tasks/{id}/decomposition/validate` | Valida decomposição |
| GET/POST/PUT | `/tasks/{id}/execution-plan` | Plano de execução |
| POST | `/tasks/{id}/execution-strategy/validate` | Valida estratégia |
| POST | `/tasks/{id}/risk/validate` | Valida risco |
| GET/POST | `/tasks/{id}/gate-decisions` | Decisões de gate |

Demais módulos: `agent_coordination`, `audit_retention`, `default_autonomous_agent`, `execution_attempts`, `execution_requests`, `git_delivery`, `governed_delivery`, `local_checks`, `patch_applications`, `patch_proposals`, `patch_reviews`, `provider_runtime_agent`, `registry`.

---

## Modelo de Dados (26 entidades)

`Project`, `Task`, `Briefing`, `GateState`, `GateDecision`, `TaskBlock`, `TaskExecutionPlan`, `TaskEvent`, `PatchProposal`, `PatchApplication`, `PatchReview`, `AgentAssignment`, `AgentConflict`, `GitDelivery`, `GitDeliveryRollback`, `LocalCheckRun`, `RemotePullRequest`, `ExecutionAttempt`, `ExecutionResult`, `ExecutionLog`, `ExecutionArtifact`, `ExecutionApprovalRecord`, `ExecutionRequest`, `ExecutionOperation`, `DefaultAutonomousAgentInvocation`, `IdempotencyRecord`.

---

## Como Executar Localmente

### Docker (recomendado)

```bash
docker compose up -d --build
```

Inicia PostgreSQL, backend (FastAPI) e frontend (Next.js). Backend aplica migrations automaticamente.

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`

### Desenvolvimento local (split)

```bash
# 1. Apenas banco
docker compose up db

# 2. Configure .env (veja .env.example)
cp .env.example .env
# Edite com suas credenciais

# 3. Backend
cd backend
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 4. Frontend
cd frontend
pnpm install
pnpm dev
```

---

## Variáveis de Ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `POSTGRES_DB` | `forgedesk` | Nome do banco |
| `POSTGRES_USER` | `forgedesk` | Usuário do banco |
| `POSTGRES_PASSWORD` | `forgedesk` | Senha do banco |
| `POSTGRES_PORT` | `5432` | Porta do banco |
| `BACKEND_PORT` | `8000` | Porta do backend |
| `FRONTEND_PORT` | `3000` | Porta do frontend |
| `DATABASE_URL` | — | URL de conexão (asyncpg) |
| `BACKEND_CORS_ORIGIN` | `http://localhost:3000` | Origem CORS |
| `OMNIROUTE_BASE_URL` | — | URL base do provider LLM |
| `OMNIROUTE_API_KEY` | — | API key do OmniRoute |
| `DEFAULT_QUALIFICATION_MODEL` | `cx/gpt-5.4-mini` | Modelo para qualificação |
| `HOST_PROJECTS_HOST_ROOT` | — | Raiz de projetos no host |
| `HOST_PROJECTS_CONTAINER_ROOT` | `/host-projects` | Raiz de projetos no container |

---

## Scripts Úteis

```bash
# Backend
cd backend && alembic upgrade head    # Aplicar migrations
cd backend && uvicorn app.main:app    # Iniciar servidor
pytest                                 # Rodar testes backend (84 testes)

# Frontend
cd frontend && pnpm dev               # Desenvolvimento
cd frontend && pnpm build             # Build de produção
cd frontend && pnpm test              # Testes frontend
```

---

## Estrutura do Projeto

```
├── backend/
│   ├── app/
│   │   ├── api/routes/          # 16 módulos de rota (68 endpoints)
│   │   ├── core/                # Config, erros de domínio
│   │   ├── db/migrations/       # 5 migrations Alembic
│   │   ├── models/              # 16 modelos SQLAlchemy
│   │   ├── schemas/             # Schemas Pydantic
│   │   └── services/            # 38 serviços
│   └── tests/                   # Testes unitários e integração
├── frontend/
│   ├── src/
│   │   ├── app/                 # Páginas Next.js (App Router)
│   │   ├── components/          # Componentes React
│   │   └── lib/                 # API client, tipos TypeScript
│   └── tests/                   # Testes com jsdom
├── docs/                        # Documentação de contratos e especificação
├── docker-compose.yml
├── .env.example
└── HANDOFF_TECNICO.md
```

---

## Limitações Conhecidas

- Agentes de execução e entrega (patch, Git, PR) têm rotas e serviços definidos, **mas o fluxo ponta-a-ponta não está fully integrated** — a integração real com execução de código e Git operacional é parcial
- Sem autenticação de usuários ou multi-tenancy
- Sem deploy automatizado, filas, workers ou agendadores
- Sem streaming para frontend, websockets ou SSE
- Sem cache externo (Redis), tracing ou métricas
- Sem comunicação entre agentes — o roteamento é endpoint-driven
- OmniRoute usado apenas na qualificação; sem fallback para outros providers
- Task.status é macroestado; detalhamento do planejamento está em GateState e TaskContext
- Sem idempotência completa — chamadas concorrentes podem criar gate decisions duplicadas

---

## Próximos Passos

- Completar integração do fluxo de execução (runtime → patch → review → git → PR)
- Adicionar comunicação entre agentes e orquestrador central
- Implementar filas/workers para execução assíncrona
- Adicionar autenticação e controle de permissões
- Melhorar observabilidade (tracing, métricas, structured logging)
- Adicionar snapshots de contexto para decisões de gate

---

## Licença

MIT
