# Pre-Execution Review Checklist

Status: contrato e checklist P30; usado como referencia pelo Runtime Alpha  
Escopo: ForgeDesk / Task Core / Control Plane / pre-execution review / Runtime Alpha  
Data de referencia: 2026-05-18

## Objetivo

Este documento define o checklist formal antes de qualquer primeira execucao
real futura.

P30 nao executa nada. O checklist e read-only/avaliativo e nao cria approval,
nao cria ExecutionOperation, nao altera `Task.status`, nao opera Git, nao chama
shell, nao chama agente, nao cria fila, nao cria worker e nao agenda scheduler.

Runtime Alpha foi aberto depois do P30 com preflight proprio. O checklist
continua sendo referencia avaliativa; quem bloqueia a attempt alpha e o
preflight de runtime usando intent current, policy `read_only`, sandbox e
staleness.

## Service

P30 adiciona:

```text
PreExecutionReviewChecklistService
```

Ele consolida:

- TaskContext;
- gates vigentes;
- risk;
- `execution_readiness`;
- approval eligibility;
- permission policy;
- context hash;
- dry-run;
- sandbox definido;
- rollback definido;
- observability definida;
- secret handling definido;
- ausencia de legacy reactivation;
- ausencia de Git implicito.

## Itens Do Checklist

Itens avaliados:

- `briefing_gate_current`;
- `decomposition_gate_current`;
- `execution_strategy_gate_current`;
- `risk_gate_current`;
- `execution_readiness_candidate`;
- `approval_eligible`;
- `policy_allowed_for_planning`;
- `context_hash_available`;
- `dry_run_without_blockers`;
- `sandbox_defined`;
- `rollback_defined`;
- `observability_defined`;
- `secret_handling_defined`;
- `no_legacy_reactivation`;
- `no_implicit_git`.

Qualquer item falso torna `ready_for_runtime_milestone = false`.

`context_hash_available` exige hash nos gates obrigatorios vigentes:
briefing, decomposition, execution strategy e risk.

`dry_run_without_blockers` considera blockers agregados do plano e dos passos
individuais do dry-run.

## Semantica

Checklist true significa apenas que os contratos conhecidos estao alinhados para
discutir um milestone futuro de runtime.

Checklist true nao executa nada.

Checklist false deve retornar blockers explicitos.

## Fora De Escopo

P30 nao implementa:

- execucao destrutiva;
- review de diff real;
- fix loop;
- delivery;
- rollback operacional real;
- sandbox para leitura/escrita do projeto real;
- Git;
- agente alem de `diagnostic_agent`;
- fila;
- worker;
- scheduler;
- approval persistido;
- operation persistida.

## Regra Final

```text
Checklist verifica.
Checklist nao aprova automaticamente.
Checklist nao executa.
Checklist nao substitui decisao explicita para abrir runtime futuro.
```
