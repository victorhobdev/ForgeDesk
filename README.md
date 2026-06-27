# ForgeDesk

Plataforma de orquestração de tarefas **local-first**. O ForgeDesk coordena o ciclo completo de uma tarefa — do briefing à entrega — através de gates de aprovação, agentes autônomos e fluxo de entrega governado.

```text
Tarefa -> Briefing -> Gates -> Agentes -> Execução coordenada -> Revisão -> Entrega
```

## Estado Atual

O runtime ativo é um **Task Core / Control Plane** com **Runtime Alpha** (somente leitura) e **Default Autonomous Agent Runtime** (M10.1). O projeto está em desenvolvimento ativo.

### Implementado

- **Cadastro de Projetos** — nome, caminho host/container, URL do repositório
- **Gerenciamento de Tarefas** — 7 macroestados (`received`, `qualifying`, `ready_for_briefing`, `briefing_ready`, `blocked`, `needs_human`, `cancelled`)
- **Briefing** — objetivo, escopo, critérios de aceite, riscos
- **Blocos de Tarefa e Plano de Execução** — decomposição, estratégia, papéis de agente
- **GateState / GateDecision** — qualificação, briefing, decomposição, estratégia
- **TaskContext** — modelo de leitura consolidado com readiness informacional
- **TaskEvents** — trilha de auditoria com idempotência
- **Runtime Alpha** — sandbox temporário somente leitura, apenas ferramentas `read_only`, sem escrita em disco, shell, rede ou secrets
- **Default Autonomous Agent (M10.1)** — descoberta de arquivos, planejamento, escrita controlada, command runner com allowlist, loop coder/retry/review
- **Patch Proposal / Review / Application** — diff unificado, revisor determinístico local, aplicação com backup e rollback
- **AgentAssignment / AgentConflict** — propriedade sequencial com prevenção de conflito
- **GitDelivery** — branch/commit local, rollback por revert commit
- **Integração GitHub** — push controlado, criação de PR, merge governado (squash via API), sync de status read-only
- **Local Checks** — verificações internas allowlistadas
- **Approval Gate** — política de elegibilidade para execução
- **Auditoria** — política de retenção alpha, inventário somente leitura
- **Registry** — provedores e papéis de agente
- **UI (Next.js)** — painel de projetos, tarefas, detalhes da tarefa (briefing, blocos, plano, gates, contexto, eventos, lineage, Guided Delivery Flow), status DB/API

### Não implementado (fora de escopo atual)

- Shell livre ou comandos arbitrários
- Deploy, filas, workers ou agendadores
- Agentes runtime de provedor externo com aplicação direta
- Agentes distribuídos ou concorrentes
- SaaS, multi-usuário ou marketplace de agentes

> `Task.status` é um macroestado. O detalhamento do planejamento vem do GateState e do TaskContext. Readiness é informacional, não autorizativo.

## Stack

| Camada | Tecnologia |
|---|---|
| **Backend** | Python 3.11+ / FastAPI / SQLAlchemy 2.0 (async) / Alembic |
| **Banco** | PostgreSQL 16 |
| **Frontend** | Next.js 15 / React 19 / TypeScript / pnpm |
| **Infra** | Docker Compose |
| **LLM** | OmniRoute (padrão: cx/gpt-5.4-mini) |
| **Testes** | pytest (~38 arquivos, unitários + integração) |

## Desenvolvimento

### Docker (recomendado)

```bash
docker compose up -d --build
```

### Desenvolvimento local dividido

1. Inicie o PostgreSQL: `docker compose up db`
2. Instale dependências do backend: `python -m pip install -e backend`
3. Instale dependências do frontend: `pnpm --dir frontend install`
4. Execute as migrations: `alembic upgrade head` (de `backend/`)
5. Inicie o backend: `uvicorn app.main:app --host 127.0.0.1 --port 8000` (de `backend/`)
6. Inicie o frontend: `pnpm --dir frontend dev`

## Arquivos Legado

Código arquivado em `legacy/` — material de referência apenas, não importado pelo runtime ativo:

- `legacy/old-ask-build-swe/` — fluxo Ask/Build/Execution/SWE-AF antigo
- `legacy/old-chat-ask-git-runtime/` — shell operacional Chat/Message/Ask/Git antigo

## Documentação

A documentação completa está em `docs/` (~55 documentos). Principais:

- `FORGEDESK_PRODUCT_SPEC.md` — especificação fonte do produto
- `WORKFLOW_CONTRACT.md` — contratos de Tarefa, Briefing, Gates, Agentes, Revisão e Entrega
- `CURRENT_STATE.md` — estado real da implementação e gaps
- `RUNTIME_ALPHA_CONTRACT.md` — runtime atual somente leitura em sandbox
- `EXECUTION_PLANE_CONTRACT.md` — plano futuro além do Runtime Alpha
- `PATCH_PROPOSAL_CONTRACT.md`, `PATCH_APPLICATION_CONTRACT.md`, `AGENT_COORDINATION_CONTRACT.md`, `GIT_DELIVERY_CONTRACT.md` — fluxo de mudança controlada e entrega local
- `GOVERNED_DELIVERY_LINEAGE.md`, `LOCAL_CHECKS_CONTRACT.md`, `REMOTE_PR_READINESS_CONTRACT.md` — lineage, verificações e readiness de PR remoto
- `AUDIT_RETENTION_POLICY.md` — política de retenção alpha para registros críticos
