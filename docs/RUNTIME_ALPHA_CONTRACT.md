# Runtime Alpha Contract

Status: implementado inicial  
Escopo: ForgeDesk / Runtime Alpha seguro  
Data de referencia: 2026-05-18

## Objetivo

Runtime Alpha abre o menor fluxo real do ForgeDesk:

```text
ExecutionRequest -> ExecutionOperation -> ExecutionAttempt -> ExecutionResult
```

Esse fluxo existe apenas para `read_only`, dentro de sandbox temporario, com
logs/artifacts persistidos e um unico agente diagnostico controlado.

## O Que Existe

- endpoint `POST /execution-requests/{request_id}/attempts`;
- endpoint `GET /execution-attempts/{attempt_id}`;
- `ExecutionAttempt`;
- `ExecutionResult`;
- `ExecutionLog`;
- `ExecutionArtifact`;
- sandbox temporario local fora do working tree;
- path guard com bloqueio de path absoluto e escape por `..`;
- tool runner interno allowlisted;
- `diagnostic_agent` deterministico;
- artifacts `context_snapshot.json`, `runtime_metadata.json` e
  `diagnostic_report.json`.

## Preflight Obrigatorio

Uma attempt so pode nascer quando:

- `ExecutionRequest.status = approved_for_planning`;
- `ExecutionOperation.status = approved_for_planning`;
- approval record esta `approved_for_planning`;
- `permission_decision = allowed_for_planning`;
- `effective_stale = false`;
- action class e exatamente `read_only`;
- policy marca `allowed_in_current_runtime = true`;
- policy exige sandbox e logging.

Se qualquer item falhar, a rota retorna conflito e nao cria attempt.

## Sandbox

O sandbox usa diretorio temporario local em:

```text
<temp>/forgedesk-sandboxes/{task_id}/{attempt_id}
```

O projeto real nao e copiado nem montado neste alpha. O agente trabalha sobre o
`TaskContext` congelado e artifacts gerados dentro do proprio sandbox.

Limites atuais:

- sem container;
- sem rede;
- sem secrets;
- sem Git;
- sem shell;
- sem escrita no working tree real;
- limpeza controlada apenas em diretorios marcados com `.forgedesk-sandbox`.

## Tool Runner

Ferramentas permitidas:

- `summarize_task_context`;
- `write_text_artifact`.

Ferramentas desconhecidas sao bloqueadas por default. `write_text_artifact`
escreve apenas sob `artifacts/` dentro do sandbox.

O runner registra status, erro, duracao, stdout/stderr vazios para ferramentas
internas e truncamento de output.

## Agente

Agente ativo:

```text
diagnostic_agent
```

Ele e deterministico e local. Nao chama LLM/provider, shell, Git, rede, fila,
worker ou scheduler.

Input:

- `TaskContext` congelado no approval/request;
- context hash;
- resumo gerado por tool interna.

Output:

- findings;
- blockers;
- recommendations;
- `diagnostic_report.json`.

## Fora De Escopo

Runtime Alpha nao permite:

- shell livre;
- comandos allowlisted de sistema operacional;
- leitura de arquivos do projeto real;
- escrita de arquivos do projeto real;
- patch proposal;
- patch application;
- Git;
- PR;
- deploy;
- fila, worker ou scheduler;
- multiagente.

## Regra Final

```text
Runtime Alpha executa diagnostico read-only em sandbox.
Approval planning-only nao vira autorizacao irrestrita.
Contexto stale bloqueia attempt.
Artifacts/logs registram evidencia, nao aplicam mudanca.
```
