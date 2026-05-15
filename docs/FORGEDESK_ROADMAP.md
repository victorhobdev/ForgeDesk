# ForgeDesk Roadmap

Este roadmap separa o estado desejado por fases. Ele nao substitui o estado real documentado em `docs/CURRENT_STATE.md`.

## v0.1 - Estabilizar ForgeDesk + SWE

Objetivo: deixar o fluxo local atual confiavel e compreensivel.

Itens:

- estabilizar Ask / Read-only como caminho rapido e padrao;
- garantir que Ask nao chame `swe-planner.build`;
- manter Build via `safe_run` e SWE-AF apenas como acao explicita;
- melhorar acompanhamento no painel de execucoes;
- manter Git status/diff e acoes Git write com confirmacao explicita;
- estabilizar setup local, Docker Compose e envs;
- manter testes basicos para fronteira Ask/Build, execucoes e Git;
- documentar estado atual e limites reais;
- manter Docker Compose como fluxo local principal;
- preservar PostgreSQL, FastAPI, Next.js e pnpm.

Estado atual:

- ASK existe de forma parcial/funcional.
- BUILD existe via `safe_run` e SWE-AF.
- painel de execucoes e painel Git existem.
- PLAN, REVIEW, FIX, loop formal e FINAL_REPORT ficam para fases posteriores.

## v0.2 - Loop Controlado

Objetivo: evitar execucoes indefinidas e tornar falhas acionaveis.

Itens:

- implementar ou formalizar `max_iterations`;
- usar `max_iterations` padrao 3;
- formalizar PLAN como etapa read-only antes de Build quando necessario;
- formalizar REVIEW como etapa read-only/diff-only apos Build;
- formalizar FIX como write controlado por falha objetiva;
- se teste/build falhar, acionar FIX quando a falha for corrigivel;
- se review reprovar, acionar FIX quando houver acao objetiva;
- parar com status claro:
  - `PASSED`;
  - `BLOCKED`;
  - `MAX_ITERATIONS_REACHED`;
  - `NEEDS_HUMAN`;
- persistir motivo de parada.

## v0.3 - Rastreabilidade E Governanca

Objetivo: tornar cada run auditavel.

Itens:

- registrar plano, comandos, diff, review e resultado;
- padronizar FINAL_REPORT com status, arquivos, comandos, validacoes e pendencias;
- separar explicitamente chat, task e run;
- padronizar artifacts/logs;
- estruturar historico de execucao;
- relacionar mensagens, execucoes, diffs e relatorio final;
- impedir que resultados do executor substituam validacao do ForgeDesk.

## v0.4 - UX Operacional

Objetivo: melhorar operacao diaria sem mudar a arquitetura base.

Itens:

- melhorar acompanhamento de execucao;
- tornar status e erro visiveis;
- expor comandos claros: Ask, Plan, Build, Review, Stop/Cancel;
- exibir relatorio final;
- separar visualmente respostas Ask de execucoes Build;
- deixar claro quando uma acao pode alterar arquivos.

## v0.5 - Acionamento Remoto

Objetivo: permitir triggers externos sem transformar a execucao em remota/descontrolada.

Itens:

- Telegram, webhook ou email apenas como trigger;
- execucao continua local;
- comandos destrutivos continuam exigindo politica/aprovacao;
- nenhum push, PR ou comando destrutivo deve ocorrer sem confirmacao explicita;
- registrar origem do trigger.
