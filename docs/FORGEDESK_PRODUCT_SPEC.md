# ForgeDesk Product Spec

Este arquivo e uma especificacao operacional atual, reescrita a partir do estado real do repositorio.

As fontes principais de verdade sao:

- `docs/CURRENT_STATE.md`;
- `docs/FORGEDESK_SCOPE.md`;
- `docs/FORGEDESK_ROADMAP.md`;
- `docs/WORKFLOW_CONTRACT.md`.

Se houver conflito entre este arquivo e o codigo real, prevalece `docs/CURRENT_STATE.md` e o codigo.

## Produto

ForgeDesk e uma camada local de produto, orquestracao e governanca para desenvolvimento assistido por IA.

Ele organiza:

- projetos locais;
- chats;
- mensagens;
- modos de operacao;
- execucoes Build;
- status e erros;
- Git status/diff;
- acoes Git confirmadas;
- integracao com SWE-AF;
- integracao opcional com OmniRoute para Ask.

ForgeDesk nao e apenas um agente de codigo. Ele e o operador local que decide quando responder, planejar, executar, revisar, corrigir e reportar.

## Estado Atual Confirmado

### Aplicacao

- Backend: FastAPI.
- Frontend: Next.js.
- Banco: PostgreSQL.
- Package manager frontend: pnpm.
- Runtime local principal: Docker Compose.

### Persistencia

Entidades atuais:

- Project;
- Chat;
- Message;
- Execution.

### Modos Implementados

Ask / Read-only:

- modo padrao da UI;
- endpoint `POST /chats/{chat_id}/ask`;
- persiste mensagem do usuario e resposta do assistente;
- nao chama SWE-AF;
- pode usar OmniRoute quando configurado;
- persiste resposta de provider ausente quando OmniRoute nao esta configurado.

Build:

- modo explicito;
- usa `safe_run`;
- cria registro em `executions`;
- chama SWE-AF em `/api/v1/execute/async/swe-planner.build`;
- pode alterar arquivos via executor.

### Git

Implementado via backend:

- status;
- diff;
- commit;
- pull rebase;
- push;
- PR via `gh pr create`.

Writes exigem confirmacao.

## Modos Planejados

PLAN:

- read-only;
- gera plano tecnico;
- lista impacto, arquivos provaveis, riscos e validacoes.

REVIEW:

- read-only ou diff-only;
- valida se a mudanca cumpre o plano;
- analisa testes, riscos e escopo.

FIX:

- write;
- corrige falhas objetivas de build/test/review;
- respeita limite de iteracoes.

FINAL_REPORT:

- consolida status final, arquivos, comandos, validacoes, pendencias e bloqueios.

Esses modos sao contrato/roadmap. Nao foram encontrados como endpoints ou estados persistidos dedicados no codigo atual.

## Runtime E Configuracao

Portas operacionais:

- frontend: `localhost:3000`;
- backend: `localhost:8000`;
- PostgreSQL: `localhost:5432`.

Compose backend:

```env
DATABASE_URL=postgresql+asyncpg://forgedesk:forgedesk@db:5432/forgedesk
SWE_AF_BASE_URL=http://host.docker.internal:8080
OMNIROUTE_BASE_URL=http://host.docker.internal:20128/v1
```

Frontend:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

## Papel Do SWE-AF

SWE-AF e executor pesado de Build.

ForgeDesk:

- cria a execucao;
- controla o estado local;
- persiste payload/status;
- exibe resultado;
- deve futuramente revisar e decidir status final.

SWE-AF:

- executa a tarefa pesada;
- retorna status remoto;
- nao deve substituir a politica de conclusao do ForgeDesk.

## Papel Do OmniRoute

OmniRoute e provider OpenAI-compatible para Ask.

Ele nao e orquestrador nem executor Build.

## MVP Atual

O MVP atual deve estabilizar:

- setup local;
- Docker Compose;
- Ask / Read-only;
- Build / `safe_run`;
- persistencia;
- painel de execucoes;
- Git status/diff;
- acoes Git manuais confirmadas;
- documentacao clara.

## Fora Do Escopo Do MVP

- SaaS;
- multiusuario;
- execucao remota aberta;
- Telegram/WhatsApp/email como dependencia;
- LangGraph/Langfuse/Activepieces como dependencia;
- Cline/OpenHands/Aider como dependencia;
- PR automatico;
- comandos destrutivos sem politica/aprovacao.

## Gaps Principais

- PLAN/REVIEW/FIX ainda nao estao implementados como modos formais.
- Nao ha `max_iterations` persistido.
- Nao ha entidade separada de task/run alem de `executions`.
- FINAL_REPORT ainda nao tem formato padronizado.
- UI de Ask nao expoe selecao de arquivos.
- UI de Ask ainda usa um campo simples de arquivos relativos, sem seletor avancado.
