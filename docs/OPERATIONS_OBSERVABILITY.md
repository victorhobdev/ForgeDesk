# Operations Observability

Status: contrato P24, atualizado por Runtime Alpha  
Escopo: ForgeDesk / Task Core / Control Plane / Runtime Alpha  
Data de referencia: 2026-05-18

## Objetivo

Este documento define a observabilidade operacional minima do Control Plane e do
Runtime Alpha.

P24 nao criou execution plane, agente, worker, scheduler, Git operacional ou
shell runner. Runtime Alpha adiciona attempt/result/log/artifact para diagnostico
read-only.

## Endpoints Read-only

Health basico:

```http
GET /health
```

Diagnostics operacional seguro:

```http
GET /diagnostics
```

`/diagnostics` retorna:

- status geral;
- ambiente;
- status do banco;
- flags seguras de provider;
- capacidades runtime seguras.

`agents_runtime = true` e `execution_runtime = true` significam apenas Runtime
Alpha diagnostico. `git_runtime`, `workers` e `scheduler` permanecem false.

Ele nao retorna API key, URL de provider, headers, prompt, payload bruto ou segredo.

Falhas de banco devem ser reportadas com categoria segura, como `database_unavailable`.
`/health` e `/diagnostics` nao devem expor mensagem bruta de driver, DSN, host, URL,
usuario, SQL, headers, secrets ou payload bruto.

## Logs Operacionais

Logs minimos cobertos:

- `gate_decision_created` com `task_id`, `gate`, `decision`, `decision_id`, `source_type` e `source_name`;
- `idempotency_conflict` com `task_id`, `operation`, hash curto da chave e motivo seguro;
- `qualification_provider_failure` com `task_id`, provider e tipo de erro.

Runtime Alpha persiste `ExecutionLog` por attempt, incluindo preflight, tool
runner interno, invocation do `diagnostic_agent` e finalizacao da attempt.

Regras:

- nao logar API key;
- nao logar header `Authorization`;
- nao logar bearer token;
- nao logar prompt completo;
- nao logar snapshot/contexto grande;
- nao logar payload bruto de provider;
- nao logar valor literal de `Idempotency-Key`.

## Eventos

`TaskEvent` continua sendo a trilha operacional leve para mudancas de dominio:

- task criada;
- briefing criado/atualizado;
- gate criado/superseded;
- status alterado;
- blocks e execution plan criados/atualizados.

Observability nao substitui `GateState`, `GateDecision`, `TaskContext` ou policy.

## Fora de Escopo

Ainda nao existe:

- tracing distribuido;
- Prometheus;
- dashboard operacional;
- alerting;
- log shipping;
- Sentry;
- metricas de worker;
- metricas de execution plane destrutivo.
