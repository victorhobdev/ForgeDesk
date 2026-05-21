# Dry-Run Execution Planner

Status: contrato e service P28  
Escopo: ForgeDesk / Task Core / Control Plane / dry-run preview  
Data de referencia: 2026-05-18

## Objetivo

O dry-run planner gera uma simulacao deterministica de uma execucao futura sem
executar nenhum passo.

Ele responde:

```text
Se uma execucao futura fosse preparada, quais passos, permissoes e blockers existiriam?
```

Ele nao responde:

```text
Execute esses passos agora.
```

## Service

P28 adiciona:

```text
DryRunExecutionPlannerService
```

O service e read-only/avaliativo. Ele consome TaskContext, execution_readiness,
approval eligibility, permission policy e operation model conceitual.

Ele retorna apenas dados de planejamento.

## Entradas

Entradas permitidas:

- TaskContext persistido;
- `execution_readiness`;
- eligibility de `execution_approval`;
- Permission / Safety Policy;
- action class futura;
- contratos de request/operation.

O planner nao le arquivos reais do projeto. `host_path` e `container_path`
continuam informativos.

No P29, as action classes e seus requisitos ficam detalhados em
`docs/TOOL_PERMISSION_MATRIX.md`.

## Saida

A saida lista:

- passos futuros;
- action class por passo;
- permission decision por passo;
- approval requerido;
- destructive flag;
- blockers;
- missing requirements;
- flags explicitas de nao side effect.

Flags obrigatorias:

- `creates_execution = false`;
- `creates_operation = false`;
- `creates_gate_decision = false`;
- `creates_task_event = false`;
- `changes_task_status = false`;
- `reads_project_files = false`;
- `calls_runtime = false`.

## Passos Conceituais

O preview pode listar passos como:

- checar TaskContext vigente;
- confirmar eligibility de approval;
- preparar escopo futuro de escrita sem ler/escrever arquivos;
- preparar lista futura de testes sem rodar testes;
- preparar evidencias futuras de review sem chamar agente.

Todos os passos retornam `will_execute = false`.

## Blockers

Blockers esperados:

- readiness incompleta;
- gates obrigatorios ausentes;
- gates superseded sem gate vigente equivalente;
- approval nao concedido;
- policy exigindo humano;
- policy bloqueada;
- risk pedindo usuario, humano ou bloqueando.

Blockers dos passos individuais tambem entram no conjunto agregado de
`blockers` do plano. Assim, um passo futuro que exige approval humano impede
que o checklist trate o dry-run como livre de blockers.

Dry-run sem approval deve retornar blocker. Dry-run com readiness incompleta
deve retornar missing requirements.

## Fora De Escopo

P28 nao:

- executa passos;
- toca arquivos;
- le arquivos do projeto alem do contexto persistido;
- roda testes;
- executa comandos;
- opera Git;
- chama agente;
- chama provider runtime;
- cria fila;
- cria worker;
- cria scheduler;
- cria GateDecision;
- cria TaskEvent;
- altera Task.status.

## Regra Final

```text
Dry-run planeja o que seria necessario.
Dry-run nao executa o necessario.
Dry-run nao substitui approval.
Dry-run nao substitui policy.
Dry-run nao substitui review.
```

## Relacao Com Pre-Execution Checklist

O P30 usa dry-run como uma das entradas do checklist em
`docs/PRE_EXECUTION_REVIEW_CHECKLIST.md`.

Dry-run com blockers torna o checklist falso. Checklist nao transforma dry-run
em execucao.
