# ForgeDesk Scope

## O Que E O ForgeDesk

ForgeDesk e uma camada local de produto, orquestracao e governanca para desenvolvimento assistido por IA.

No estado atual do repositorio, ForgeDesk e composto por:

- backend FastAPI em `backend/`;
- frontend Next.js em `frontend/`;
- persistencia PostgreSQL;
- Docker Compose para subir banco, backend e frontend;
- cadastro de projetos locais;
- chats e mensagens persistidos;
- modo Ask / Read-only;
- modo Build via execucao `safe_run`;
- integracao HTTP com SWE-AF para Build;
- operacoes Git mediadas pelo backend.

ForgeDesk nao e apenas um agente de codigo. O papel do produto e decidir quando perguntar, planejar, executar, revisar, corrigir, registrar e expor o estado ao operador.

## O Que O ForgeDesk Nao E

ForgeDesk nao e:

- substituto do SWE/SWE-AF;
- clone de Archon, Cline, OpenHands ou Aider;
- plataforma SaaS;
- sistema multiusuario;
- executor remoto aberto na internet;
- hub para integrar varias ferramentas externas neste momento;
- automacao livre para comandos destrutivos.

O foco atual e estabilizar o produto local em cima do fluxo ja existente.

## Papel Do SWE/SWE-AF

O SWE/SWE-AF aparece no codigo como executor pesado de Build.

Evidencia atual:

- `ExecutionService` cria execucoes `safe_run`.
- `SweAfClient.create_safe_run` chama `/api/v1/execute/async/swe-planner.build`.
- o frontend chama Build por meio de `create_execution=true`.

ForgeDesk deve orquestrar o SWE. O SWE nao deve decidir sozinho que uma tarefa acabou sem uma validacao/review controlada pelo ForgeDesk.

## Papel Do OmniRoute

OmniRoute aparece no repo como provider OpenAI-compatible para Ask / Read-only.

Evidencia atual:

- `OMNIROUTE_BASE_URL`;
- `OMNIROUTE_API_KEY`;
- `DEFAULT_ASK_MODEL`;
- `AskService` chama `/chat/completions` quando provider esta configurado.

OmniRoute nao e o orquestrador do ForgeDesk. Ele e um runtime/model provider para respostas de Ask.

## ForgeDesk Versus Executor

ForgeDesk controla:

- projetos;
- chats;
- mensagens;
- escolha de modo;
- estado da execucao;
- integracao com backend, banco, Git e UI;
- rastreabilidade esperada;
- politica de loop.

O executor controla:

- execucao pesada de implementacao;
- retorno de status remoto;
- payload remoto da execucao.

O executor nao deve substituir o estado e a politica do ForgeDesk.

## Escopo Do MVP

O MVP atual deve focar em:

- fluxo local com Docker Compose;
- Ask / Read-only como caminho rapido;
- Build explicito para execucao SWE-AF;
- persistencia de projetos, chats, mensagens e execucoes;
- status de execucao visivel;
- Git status/diff/commit/push/PR por backend com confirmacao;
- documentacao clara do estado atual;
- formalizacao incremental de PLAN, REVIEW, FIX e FINAL_REPORT.

## Fora Do Escopo Por Enquanto

Fora do MVP atual:

- varios executores concorrentes;
- integracao obrigatoria com LangGraph, Langfuse, Activepieces, Cline, OpenHands ou Aider;
- Telegram, WhatsApp e email como dependencia central;
- dashboards avancados;
- multiusuario;
- SaaS;
- execucao remota aberta;
- PR automatico sem acao e confirmacao explicitas.

