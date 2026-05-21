# Default Autonomous Agent Runtime

Status: M10.1 implementado em fatia vertical
Escopo: agente desenvolvedor padrao local-first, sem deploy
Data de referencia: 2026-05-20

## Objetivo

O ForgeDesk passa a orientar o roadmap para um agente desenvolvedor autonomo por
padrao. O operador cria uma task e acompanha o trabalho pelo Guided Delivery
Flow; o agente entende contexto, planeja, edita arquivos, roda comandos
configurados, registra logs/artifacts e sugere proximos passos.

Governanca continua existindo, mas como audit trail, limites de dano, escopo de
projeto, configuracao de permissoes, logs e artifacts. Ela nao deve exigir
aprovacao manual em toda microetapa quando o projeto e local/teste e a
configuracao permite autonomia.

## Contrato Do Modo Padrao

Fluxo desejado:

```text
Task
  -> Default Autonomous Agent
  -> TaskContext
  -> leitura de arquivos permitidos
  -> plano curto
  -> edicao direta controlada
  -> command runner de projeto
  -> loop limitado de correcao
  -> logs/artifacts/diff
  -> Guided Delivery Flow
  -> commit/PR/merge conforme configuracao
```

O fluxo governado antigo continua disponivel. `PatchProposal`, `PatchReview` e
`PatchApplication` podem continuar como trilha conservadora ou configuravel,
mas nao devem ser obrigatorios para cada alteracao no modo autonomo padrao.

## Fatias Implementadas

Endpoint:

```http
POST /tasks/{task_id}/autonomous-agent/invocations
```

### M10.0 - Base Do Agente Padrao

A base:

- cria uma invocation persistente de agente para uma task;
- carrega `TaskContext` e `context_hash`;
- le arquivos relativos ao projeto;
- produz plano curto;
- edita arquivos dentro do projeto quando `allow_file_write=true`;
- registra diff e arquivos alterados;
- roda comando allowlisted com `cwd` no projeto;
- captura stdout/stderr com limite;
- tenta uma correcao simples via `fallback_file_edits` quando o comando falha;
- registra logs/artifacts em storage gerenciado;
- atualiza o Guided Delivery Flow com status, plano, arquivos, comandos,
  iteracoes e diff.

### M10.1 - SWE-AF Coder Loop Adaptation

O M10.1 adapta o know-how do SWE-AF como padroes nativos do ForgeDesk. Nao ha
copia de runtime, prompts ou ferramentas do SWE-AF. A adaptacao ficou limitada
a ideias de fluxo:

- planner rapido antes da edicao;
- file discovery com candidatos e limites;
- loop coder -> command feedback -> retry decision;
- deteccao simples de falha repetida;
- review leve final;
- resultado final estruturado;
- artifacts por invocation.
- exibicao ampliada no Guided Delivery Flow e UI minima de leitura do loop.

Campos estruturados adicionados a `DefaultAutonomousAgentInvocation`:

- `file_candidates`;
- `iterations_detail`;
- `retry_decisions`;
- `review`;
- `final_result`.

Estados atuais:

- `succeeded`: loop terminou com sucesso operacional;
- `failed`: validacao falhou sem retry seguro restante;
- `blocked`: preflight/policy bloqueou antes ou durante a execucao;
- `needs_human`: falha repetida ou loop sem progresso suficiente.

## Configuracao

Configuracao padrao por env/settings:

```text
AUTONOMOUS_AGENT_ENABLED=true
AUTONOMOUS_AGENT_ALLOW_FILE_WRITE=true
AUTONOMOUS_AGENT_ALLOW_PROJECT_COMMANDS=true
AUTONOMOUS_AGENT_ALLOW_GIT_COMMIT=true
AUTONOMOUS_AGENT_ALLOW_REMOTE_PR=true
AUTONOMOUS_AGENT_ALLOW_MERGE=false
AUTONOMOUS_AGENT_ALLOW_DEPLOY=false
AUTONOMOUS_AGENT_MAX_ITERATIONS=3
AUTONOMOUS_AGENT_COMMAND_TIMEOUT_SECONDS=120
AUTONOMOUS_AGENT_OUTPUT_LIMIT_BYTES=20000
AUTONOMOUS_AGENT_MAX_FILES_READ=20
AUTONOMOUS_AGENT_MAX_FILES_CHANGED=10
```

O request pode restringir permissoes para a invocation. Deploy segue bloqueado
mesmo se alguem tentar habilitar por payload.

## Command Runner De Projeto

Nao existe shell livre. Existe command runner de projeto.

Comandos iniciais allowlisted:

- `npm test`;
- `npm run build`;
- `pnpm test`;
- `pnpm run build`;
- `python -m pytest`;
- `cargo test`;
- `go test ./...`.

Garantias:

- `cwd` resolvido para o `host_path` do projeto;
- `shell=False`;
- timeout obrigatorio;
- output limitado;
- env com chaves de segredo removidas;
- output sanitizado para tokens conhecidos;
- output entra no loop como `AutonomousAgentCommandResult`;
- sem deploy;
- comando fora da allowlist bloqueia a invocation.

## File Editing

O agente pode escrever arquivos quando `allow_file_write=true`.

Garantias:

- paths precisam ser relativos;
- path resolvido precisa permanecer dentro do projeto;
- diff e arquivos alterados sao registrados;
- arquivos sensiveis como `.env`, chaves e certificados sao bloqueados por
  padrao;
- conteudo anterior parcial fica disponivel para rollback local/manual;
- nenhuma escrita fora do projeto e permitida;
- `PatchProposal` manual nao e exigido nesta fatia.

## File Discovery

O agente usa `read_paths` explicitos quando fornecidos. Sem `read_paths`, ele
faz descoberta limitada por termos da task/prompt e extensoes configuradas no
payload.

Diretorios ignorados:

- `.git`;
- `node_modules`;
- `.venv`/`venv`;
- `dist`;
- `build`;
- `__pycache__`.

Arquivos grandes ou sensiveis nao sao lidos. Candidatos e arquivos lidos entram
no response e no artifact.

## Retry E Review

O retry advisor inicial e deterministico:

- comando nao allowlisted bloqueia;
- path invalido bloqueia;
- falha de comando com `fallback_file_edits` e iteracao restante gera
  `retry_modified`;
- falha repetida gera `needs_human`;
- limite de iteracoes encerra o loop.

O review leve registra:

- se a alteracao parece relacionada a task;
- se os arquivos alterados fazem sentido;
- se o comando passou;
- blockers/warnings;
- proxima acao sugerida.

## Provider Runtime Agent

Provider real passa a ser configuravel, mas a primeira fatia executa com
`provider_mode=fake` por padrao.

`provider_mode=real` bloqueia com motivo claro enquanto nao houver credencial e
client provider real. Isso permite mocks/fakes nos testes sem fingir que runtime
real esta pronto.

Regras permanentes:

- token apenas via env/config segura;
- token nunca em logs/artifacts/responses;
- input/output estruturado;
- custo, iteracoes e timeout precisam ter limite;
- provider nao deve editar fora do projeto nem bypassar audit trail.

## Fora Desta Fatia

- deploy real;
- worker/scheduler distribuido;
- atuacao fora do projeto selecionado;
- comando sem `cwd` controlado;
- comando fora de allowlist;
- loops sem limite;
- push/merge automatico sem configuracao explicita;
- UI completa.

## Proximas Fatias

- provider client real com custo/retry/timeout;
- commit local automatico conforme `allow_git_commit`;
- PR remoto automatico conforme `allow_remote_pr`;
- merge governado opcional conforme `allow_merge`;
- UI operacional completa no Guided Delivery Flow;
- rollback local mais ergonomico para edicoes diretas;
- policy por projeto persistida em banco.
