# TASK_LIFECYCLE_AND_GATE_CONTRACT

Status: proposta de contrato técnico  
Escopo: ForgeDesk / Task Core / Control Plane  
Versão inicial: 2026-05-17  
Responsabilidade: definir o ciclo de vida oficial de uma Task, os Gates, as transições permitidas, as regras de invalidação e os limites entre planejamento, execução e auditoria.

---

## 1. Objetivo

Este documento define o contrato operacional do ciclo de vida de uma `Task` no ForgeDesk.

O objetivo é impedir que o sistema avance para agentes, execução de código, Git operacional ou automação destrutiva antes de possuir uma base confiável de:

- estado;
- gates;
- contexto;
- versionamento de artefatos;
- auditoria;
- prevenção de bypass manual;
- invalidação de decisões antigas.

O ForgeDesk deve tratar a `Task` como a unidade central de trabalho. Todo agente, operação técnica, decisão, briefing, decomposição, plano de execução, revisão ou entrega futura deve estar subordinado a uma `Task`.

---

## 2. Princípios obrigatórios

### 2.1 Control Plane antes de Execution Plane

O ForgeDesk deve consolidar primeiro o plano de controle:

```text
Task + Briefing + Gates + Estado + Contexto + Auditoria
```

Somente depois disso deve avançar para:

```text
Agentes + Execução + Git + Review + Delivery
```

Nenhum executor, agente de código, comando Git ou operação destrutiva deve ser tratado como parte do ciclo atual enquanto não houver contrato formal de estado, permissão, contexto e auditoria.

### 2.2 Planejamento não é execução

Os seguintes artefatos são apenas planejamento:

- `Briefing`;
- `TaskBlock`;
- `TaskExecutionPlan`;
- `GateDecision` de `qualification`, `briefing`, `decomposition` ou `execution_strategy`.

Mesmo que todos os gates passem, isso não significa que código foi alterado, commitado, testado, revisado ou entregue.

### 2.3 GateDecision é histórico, não estado vigente

`GateDecision` deve ser append-only.

Ela registra que uma decisão ocorreu em determinado momento, com determinado contexto e determinada versão dos artefatos.

Ela não deve ser usada sozinha como fonte de verdade do estado vigente.

O sistema deve separar:

```text
GateDecision = histórico imutável de decisões
GateState    = estado vigente de cada gate para uma Task
Task.status  = estado operacional consolidado da Task
```

### 2.4 Toda decisão deve ser rastreável

Toda decisão que altera ou influencia o estado da Task deve registrar:

- `task_id`;
- `gate`;
- `decision`;
- `source`;
- `reason`;
- `evidence`;
- `questions`, quando aplicável;
- artefatos e versões usados;
- snapshot ou hash do contexto usado;
- status anterior da Task;
- status resultante da Task;
- timestamp;
- ator ou origem técnica;
- provider/model/prompt version, quando houver IA.

---

## 3. Glossário

### Task

Unidade central de trabalho do ForgeDesk.

Uma Task representa uma intenção técnica, funcional ou operacional registrada pelo usuário dentro de um Project.

### Project

Representa um projeto local registrado no ForgeDesk, normalmente associado a um repositório Git acessível pelo backend.

### Briefing

Contrato de escopo da Task.

Deve explicar objetivo, escopo incluído, escopo excluído, fluxo esperado, regras, integrações, critérios de aceite, perguntas abertas, premissas e riscos.

### TaskBlock

Bloco planejado de trabalho derivado do Briefing.

Não é uma execução. Não representa job, processo, agente rodando ou operação técnica concluída.

### TaskExecutionPlan

Plano de estratégia futura para coordenação.

Também não é execução. Ele descreve ordem, papéis necessários, riscos e estratégia, mas não dispara agentes.

### Gate

Ponto formal de decisão no ciclo de vida da Task.

Um Gate responde se a Task pode avançar, precisa de mais informação, precisa de intervenção humana ou deve ser bloqueada.

### GateDecision

Evento histórico de decisão de Gate.

Deve ser imutável e append-only.

### GateState

Estado vigente de um Gate para uma Task.

Deve apontar para a decisão vigente, indicar se ela está válida, inválida, obsoleta ou pendente, e conter referências às versões dos artefatos usados.

### Context Snapshot

Representação do contexto oficial usado para tomar uma decisão.

Pode ser salvo integralmente ou por hash, desde que seja possível auditar qual contexto foi usado.

---

## 4. Escopo atual e fora de escopo

### 4.1 Dentro do escopo deste contrato

Este contrato cobre:

- estados da Task;
- gates iniciais;
- transições permitidas;
- validações obrigatórias;
- invalidação de gates;
- versionamento mínimo de artefatos;
- prevenção de bypass manual;
- auditoria;
- idempotência;
- contexto oficial da Task.

### 4.2 Fora do escopo deste contrato

Ainda estão fora do escopo operacional imediato:

- agentes executores reais;
- alteração automática de código;
- execução de comandos no projeto;
- commits, branches, pull requests ou pushes;
- workers assíncronos;
- filas;
- deploy;
- review automatizado de código;
- delivery final;
- memória vetorial;
- autenticação completa multiusuário.

Esses itens podem ser projetados, mas não devem ser implementados como atalhos antes do fechamento do Task Core.

---

## 5. Estados oficiais da Task

### 5.1 Estados atuais reconhecidos

O runtime atual reconhece, no mínimo:

```text
received
qualifying
ready_for_briefing
briefing_ready
blocked
needs_human
cancelled
```

Esses estados continuam válidos para compatibilidade.

### 5.2 Estados futuros ou derivados de planejamento

No estado P19, `Task.status` continua sendo macroestado e nao deve receber novos valores persistidos para decomposicao, estrategia ou planejamento pronto.

Para reduzir ambiguidade entre briefing, decomposicao e estrategia, estes nomes podem ser discutidos futuramente como valores derivados ou como uma migracao explicita posterior:

```text
decomposition_ready
strategy_ready
ready_for_execution
```

Enquanto essa migracao nao existir, a granularidade vigente deve vir de `GateState`, `TaskContext.active_gates` e `TaskContext.readiness`.

### 5.3 Estados futuros de execução

Estados de execução real devem ser introduzidos somente quando existir runtime de execução, agente ou worker.

Estados futuros possíveis:

```text
executing
reviewing
fixing
delivered
failed
```

Esses estados não devem ser adicionados apenas para simular progresso. Eles só devem existir quando houver artefatos reais de execução, logs, outputs, operações técnicas e critérios de conclusão.

---

## 6. Semântica dos estados

### 6.1 `received`

A Task foi criada, mas ainda não passou por qualificação.

Permitido:

- editar título e pedido original, se a UI/API permitir;
- chamar Qualification Gate;
- cancelar Task.

Não permitido:

- criar briefing como aprovado;
- criar blocos;
- criar plano de execução;
- executar agentes.

### 6.2 `qualifying`

A Task está em processo de qualificação ou aguardando resposta de perguntas de qualificação.

Esse estado não deve ser usado genericamente para qualquer pendência do usuário no sistema. No longo prazo, recomenda-se separar `awaiting_user_input`, mas enquanto esse estado não existir, `qualifying` pode continuar sendo usado como estado de espera compatível.

Permitido:

- responder perguntas de qualificação;
- rodar novamente Qualification Gate;
- cancelar Task;
- bloquear Task com motivo.

### 6.3 `ready_for_briefing`

A intenção inicial foi qualificada e a Task pode receber um Briefing.

Permitido:

- criar Briefing;
- editar Briefing;
- validar Briefing;
- registrar perguntas abertas;
- cancelar Task.

Não permitido:

- criar TaskBlocks;
- criar ExecutionPlan;
- executar agentes.

### 6.4 `briefing_ready`

O Briefing vigente foi validado e não possui pendências bloqueantes.

Permitido:

- criar TaskBlocks;
- editar TaskBlocks;
- validar Decomposition Gate;
- editar Briefing, mas isso deve invalidar o Briefing Gate e todos os gates posteriores;
- cancelar Task.

Não permitido:

- tratar Task como executável;
- criar execução real;
- disparar agentes executores.

### 6.5 `decomposition_ready`

A decomposição vigente foi validada.

Esse estado deve ser introduzido para diferenciar uma Task com briefing pronto de uma Task com blocos prontos.

Permitido:

- criar ou atualizar TaskExecutionPlan;
- validar Execution Strategy Gate;
- editar TaskBlocks, mas isso deve invalidar Decomposition Gate e gates posteriores.

Não permitido:

- executar agentes;
- alterar código;
- criar commit.

### 6.6 `strategy_ready`

A estratégia de execução foi validada.

Esse estado representa que o planejamento está consistente, mas ainda não existe autorização final para execução.

Permitido:

- revisar plano;
- exigir aprovação humana;
- preparar futura execução;
- cancelar Task;
- bloquear Task.

Não permitido:

- executar automaticamente sem um estado explícito de autorização;
- assumir que houve entrega.

### 6.7 `ready_for_execution`

A Task passou pelos gates necessários de planejamento e está apta a entrar futuramente no Execution Plane.

Esse estado só deve ser usado se o sistema já tiver políticas mínimas para execução, permissões, auditoria e contexto congelado.

Enquanto não houver Execution Plane real, esse estado pode existir apenas como marco de planejamento final, sem disparar código.

No P21, esse conceito existe apenas como `TaskContext.execution_readiness`, um read model derivado e informativo. Ele nao e estado persistido, nao altera `Task.status` e nao autoriza execucao.

### 6.8 `needs_human`

A Task precisa de intervenção humana.

Esse estado não deve ser tratado como falha terminal.

Causas possíveis:

- decisão arquitetural sensível;
- risco operacional;
- dúvida que IA não deve resolver sozinha;
- falha de provider classificada como exigindo revisão humana;
- conflito entre artefatos;
- aprovação manual obrigatória.

Para sair de `needs_human`, deve haver uma ação explícita:

- resposta do usuário;
- decisão humana registrada;
- alteração de artefato;
- novo gate validado.

### 6.9 `blocked`

A Task está bloqueada por inviabilidade, risco, conflito ou condição externa.

Deve sempre ter `reason`.

Não deve ser possível marcar uma Task como `blocked` sem motivo rastreável.

Sair de `blocked` deve exigir ação explícita de desbloqueio, com nova evidência ou decisão humana.

### 6.10 `cancelled`

A Task foi cancelada.

Estado terminal.

Não deve haver avanço automático a partir de `cancelled`.

---

## 7. Gates oficiais

### 7.1 Gates atuais

Os gates reconhecidos no ciclo atual são:

```text
qualification
briefing
decomposition
execution_strategy
risk
```

### 7.2 Gates futuros possíveis

Gates futuros podem incluir:

```text
human_approval
execution_approval
execution_readiness
review
delivery
rollback
```

No P26, `execution_approval` existe apenas como contrato e eligibility preview
avaliativo, documentado em `docs/APPROVAL_GATE_CONTRACT.md`. Ele nao e gate
persistido em `GateDecision`, nao altera `Task.status`, nao cria operation e nao
executa nada.

Os demais gates nao devem ser implementados antes de haver artefatos reais
correspondentes.

---

## 8. Decisões permitidas por Gate

Cada Gate pode produzir uma das decisões abaixo:

```text
continue
ask_user
needs_human
blocked
```

### 8.1 `continue`

O gate passou e a Task pode avançar para o próximo estágio permitido.

Requer pelo menos um dos seguintes:

- evidência objetiva;
- validação determinística;
- resposta estruturada de provider validada;
- decisão humana formalmente registrada.

### 8.2 `ask_user`

O gate não pode avançar porque faltam informações do usuário.

Requer `questions` não vazio.

Não deve ser usado para falhas técnicas internas, indisponibilidade de provider ou exceções de sistema.

### 8.3 `needs_human`

O gate não deve ser resolvido automaticamente.

Requer `reason` ou `questions`.

Deve ser usado para:

- decisões sensíveis;
- riscos não automatizáveis;
- conflitos de arquitetura;
- baixa confiança;
- falha operacional que não deve ser mascarada como sucesso.

### 8.4 `blocked`

O gate identificou uma condição que impede avanço.

Requer `reason` obrigatório.

---

## 9. Matriz de transições permitidas

### 9.1 Transições principais

| Estado atual | Evento/Gate | Decisão | Próximo estado |
|---|---|---:|---|
| `received` | `qualification` | `continue` | `ready_for_briefing` |
| `received` | `qualification` | `ask_user` | `qualifying` |
| `received` | `qualification` | `needs_human` | `needs_human` |
| `received` | `qualification` | `blocked` | `blocked` |
| `qualifying` | `qualification` | `continue` | `ready_for_briefing` |
| `qualifying` | `qualification` | `ask_user` | `qualifying` |
| `ready_for_briefing` | `briefing` | `continue` | `briefing_ready` |
| `ready_for_briefing` | `briefing` | `ask_user` | `ready_for_briefing` |
| `ready_for_briefing` | `briefing` | `needs_human` | `needs_human` |
| `ready_for_briefing` | `briefing` | `blocked` | `blocked` |
| `briefing_ready` | `decomposition` | `continue` | `decomposition_ready` |
| `briefing_ready` | `decomposition` | `ask_user` | `briefing_ready` |
| `briefing_ready` | `decomposition` | `needs_human` | `needs_human` |
| `briefing_ready` | `decomposition` | `blocked` | `blocked` |
| `decomposition_ready` | `execution_strategy` | `continue` | `strategy_ready` |
| `decomposition_ready` | `execution_strategy` | `ask_user` | `decomposition_ready` |
| `decomposition_ready` | `execution_strategy` | `needs_human` | `needs_human` |
| `decomposition_ready` | `execution_strategy` | `blocked` | `blocked` |
| `strategy_ready` | `human_approval` | `continue` | `ready_for_execution` |
| `strategy_ready` | `human_approval` | `needs_human` | `needs_human` |
| qualquer não terminal | cancelamento explícito | - | `cancelled` |

### 9.2 Compatibilidade com estado atual

Enquanto `decomposition_ready` e `strategy_ready` não existirem no banco, o sistema pode manter `briefing_ready` após `decomposition + continue` e `execution_strategy + continue`.

Porém, nesse caso, a UI e os services devem usar `GateState` para diferenciar:

```text
Briefing validado
Decomposition validada
Execution Strategy validada
```

Ou seja: se o status continuar `briefing_ready`, a decisão vigente dos gates posteriores deve carregar a semântica que ainda não está expressa em `Task.status`.

---

## 10. Regras de pré-condição por Gate

### 10.1 Qualification Gate

Entrada mínima:

- `Task.title`;
- `Task.original_request`;
- `Project`, quando seguro e disponível.

Saída obrigatória:

- `decision`;
- `reason`;
- `confidence`, quando provider IA for usado;
- `questions`, se `ask_user`;
- `evidence`, se `continue`.

Não deve:

- aprovar briefing completo;
- decompor tarefa;
- planejar execução;
- executar código;
- alterar projeto.

### 10.2 Briefing Gate

Pré-condições:

- Task em `ready_for_briefing` ou estado compatível;
- Briefing existente;
- campos mínimos preenchidos.

Campos mínimos para `continue`:

- `objective`;
- `included_scope`;
- `acceptance_criteria`;
- `open_questions` vazio ou explicitamente declarado como sem pendências.

Deve bloquear ou pedir intervenção quando houver:

- risco destrutivo;
- decisão arquitetural crítica;
- escopo contraditório;
- critérios de aceite ausentes;
- perguntas abertas reais;
- premissas perigosas.

### 10.3 Decomposition Gate

Pré-condições:

- Briefing Gate vigente com `continue`;
- Task em `briefing_ready` ou estado compatível;
- pelo menos um `TaskBlock` planejado.

Cada TaskBlock deve ter:

- título;
- descrição;
- área;
- ordem;
- critérios de aceite;
- status coerente.

Deve detectar:

- blocos sem critério de aceite;
- duplicidade de ordem;
- dependências inexistentes;
- blocos bloqueados;
- conflito entre blocos;
- decomposição que extrapola o Briefing.

### 10.4 Execution Strategy Gate

Pré-condições:

- Decomposition Gate vigente com `continue`;
- TaskBlocks vigentes;
- TaskExecutionPlan existente.

O plano deve conter:

- `strategy_summary`;
- `required_agent_roles`;
- `block_order`;
- `risk_notes`, quando houver;
- `human_approval_required` explícito;
- status coerente.

Esse gate não executa agentes.

Ele apenas decide se a estratégia de coordenação é aceitável.

### 10.5 Risk Gate

O Gate `risk` possui validador deterministico minimo no P20.

Fluxo oficial:

```http
POST /tasks/{task_id}/risk/validate
```

O validador considera apenas artefatos ja registrados:

- `Briefing.risks`;
- `Briefing.assumptions`;
- `TaskExecutionPlan.risk_notes`;
- `TaskExecutionPlan.human_approval_required`.

Regras vigentes:

- `risk + continue` manual e bloqueado; use o endpoint oficial de validacao.
- `risk + continue` oficial nao autoriza execucao.
- `risk + blocked` exige motivo forte.
- `risk + needs_human` registra que a Task precisa de decisao humana.
- `risk` nao substitui Briefing Gate, Decomposition Gate ou Execution Strategy Gate.
- mudancas relevantes em Briefing ou ExecutionPlan invalidam o risk gate vigente.

---

## 11. Regras contra bypass manual

### 11.1 Gates protegidos

Os seguintes gates são protegidos:

```text
qualification
briefing
risk
decomposition
execution_strategy
```

Para esses gates, `continue` só pode ser criado por service oficial de validação ou provider controlado pelo backend.

O endpoint manual de `GateDecision` não deve permitir:

```text
qualification + continue
briefing + continue
risk + continue
decomposition + continue
execution_strategy + continue
```

`risk` e gate de controle e seguranca. `risk + continue` oficial registra apenas que o validador minimo nao encontrou sinal bloqueante no contexto atual; nao e approval de execucao, nao libera execution plane e nao concede permissao para comandos, Git, agentes ou alteracao de arquivos.

### 11.2 Manual GateDecision não deve alterar status sem política

Uma decisão manual deve ser tratada como anotação/auditoria, exceto quando houver regra explícita permitindo transição de estado.

Exemplo permitido:

```text
manual blocked com reason -> Task pode ir para blocked
```

Exemplo proibido:

```text
manual briefing + continue sem validar Briefing -> briefing_ready
```

### 11.3 UI não deve ser orquestrador de autoridade

A UI pode chamar endpoints, mas não deve decidir transições.

A autoridade de transição deve estar no backend, em services de domínio.

---

## 12. Versionamento mínimo de artefatos

Para evitar decisões obsoletas, cada artefato usado por Gate deve possuir versão lógica.

### 12.1 Artefatos versionáveis

Devem ser versionados, no mínimo:

```text
Task
Project context relevante
Briefing
TaskBlock set
TaskExecutionPlan
Prompt/policy de Gate
Provider/model config, quando aplicável
```

### 12.2 Estratégia mínima aceitável

Não é obrigatório criar histórico completo de todos os campos no primeiro passo.

Uma estratégia mínima aceitável:

- adicionar `revision` inteiro aos artefatos principais;
- incrementar `revision` a cada alteração relevante;
- gravar em `GateDecision` quais revisões foram usadas;
- marcar `GateState` como `stale` quando uma revisão usada não for mais vigente.

### 12.3 Exemplo

```text
Briefing revision 1 -> Briefing Gate continue
Briefing editado -> Briefing revision 2
Briefing Gate anterior -> stale
Decomposition Gate anterior -> stale
Execution Strategy Gate anterior -> stale
Task volta para ready_for_briefing ou estado compatível
```

---

## 13. Regras de invalidação

### 13.1 Alteração em Task

Se `Task.title` ou `Task.original_request` mudar após Qualification Gate:

Deve invalidar:

- `qualification`;
- `briefing`;
- `decomposition`;
- `execution_strategy`.

A Task deve voltar para:

```text
received
```

ou para estado equivalente definido pela política de edição.

### 13.2 Alteração em Project

Se metadados do Project usados no contexto mudarem, como path, descrição, branch ou container path:

Deve invalidar gates que dependeram desse contexto.

A invalidação pode ser seletiva se o GateDecision registrar claramente quais campos do Project foram usados.

### 13.3 Alteração em Briefing

Qualquer alteração relevante em Briefing deve invalidar:

- `briefing`;
- `decomposition`;
- `execution_strategy`;
- futuros gates de execução/review.

A Task deve voltar para:

```text
ready_for_briefing
```

ou estado compatível.

### 13.4 Alteração em TaskBlocks

Qualquer criação, edição, remoção ou reordenação de TaskBlocks deve invalidar:

- `decomposition`;
- `execution_strategy`;
- futuros gates de execução/review.

A Task deve voltar para:

```text
briefing_ready
```

ou estado compatível.

### 13.5 Alteração em TaskExecutionPlan

Qualquer alteração relevante em TaskExecutionPlan deve invalidar:

- `execution_strategy`;
- futuros gates de execução/review.

A Task deve voltar para:

```text
decomposition_ready
```

ou, enquanto esse estado não existir, manter `briefing_ready` com GateState posterior inválido.

### 13.6 Mudança de prompt, modelo ou provider

Mudanças em prompt, modelo ou provider não precisam invalidar automaticamente decisões antigas, mas devem ser registradas nas próximas decisões.

Se a decisão depender criticamente de política nova, o sistema pode marcar gates antigos como `stale_by_policy`.

---

## 14. GateState

### 14.1 Objetivo

`GateState` representa a situação vigente de um Gate para uma Task.

Ele impede que o sistema precise inferir estado vigente apenas lendo uma lista histórica de `GateDecision`.

### 14.2 Campos recomendados

```text
id
task_id
gate
current_decision_id
status
artifact_revisions
context_snapshot_id
invalidated_by
invalidated_reason
created_at
updated_at
```

### 14.3 Status possíveis de GateState

```text
not_started
pending
passed
asking_user
needs_human
blocked
stale
superseded
```

### 14.4 Relação com GateDecision

- `GateDecision` registra evento.
- `GateState` aponta para a decisão vigente.
- Uma nova decisão pode superseder uma anterior.
- Uma edição de artefato pode tornar o GateState `stale` sem apagar decisões antigas.
- Quando `GateState` existir, pre-condicoes operacionais entre gates devem consultar `GateState` como fonte vigente.
- `GateDecision.status` indica estado historico/invalidação da decisão e nao deve ser a unica fonte de autorizacao operacional.

---

## 15. Context Object oficial da Task

Antes de chamar qualquer provider IA, agente ou validador complexo, o backend deve montar um contexto oficial da Task.

### 15.1 Estrutura recomendada

```json
{
  "task": {
    "id": "...",
    "title": "...",
    "original_request": "...",
    "status": "...",
    "revision": 1
  },
  "project": {
    "id": "...",
    "name": "...",
    "host_path": "...",
    "container_path": "...",
    "default_branch": "..."
  },
  "briefing": {
    "id": "...",
    "revision": 1,
    "objective": "...",
    "included_scope": "...",
    "excluded_scope": "...",
    "acceptance_criteria": "...",
    "open_questions": "...",
    "assumptions": "...",
    "risks": "..."
  },
  "task_blocks": [
    {
      "id": "...",
      "revision": 1,
      "title": "...",
      "area": "...",
      "order_index": 1,
      "depends_on": [],
      "acceptance_criteria": "...",
      "status": "planned"
    }
  ],
  "execution_plan": {
    "id": "...",
    "revision": 1,
    "strategy_summary": "...",
    "required_agent_roles": "...",
    "block_order": "...",
    "risk_notes": "...",
    "human_approval_required": false,
    "status": "ready"
  },
  "gate_states": [
    {
      "gate": "briefing",
      "status": "passed",
      "current_decision_id": "..."
    }
  ],
  "policy": {
    "contract_version": "2026-05-17",
    "prompt_versions": {},
    "provider_config_refs": {}
  }
}
```

### 15.2 Regras

O Context Object deve:

- ser montado pelo backend;
- ser derivado de dados persistidos;
- excluir segredos;
- registrar versões dos artefatos;
- poder gerar hash estável;
- ser referenciado por GateDecision;
- ser usado como base única para agentes futuros.

---

## 16. Idempotência e concorrência

### 16.1 Idempotência

Endpoints de validação de Gate devem ser idempotentes sempre que possível.

Uma chave lógica mínima pode ser:

```text
task_id + gate + artifact_revision_set + prompt_version + provider + model
```

Se a mesma validação for chamada repetidamente com o mesmo contexto, o backend deve retornar a decisão existente ou criar uma nova decisão marcada como re-run, sem causar transição contraditória.

Se a mesma `Idempotency-Key` for reutilizada com contexto relevante diferente, o backend deve retornar conflito (`409`) e nao deve replayar uma decisão antiga. Para os validadores atuais, o contexto relevante inclui as revisões e campos dos artefatos usados e o gate vigente exigido pela etapa.

Se o registro de idempotencia apontar para uma `GateDecision` que ja nao e vigente para aquele gate/contexto, o replay deve conflitar.

### 16.2 Concorrência

O backend deve evitar que duas validações simultâneas alterem o status da mesma Task de forma não determinística.

Estratégias aceitáveis:

- lock transacional por Task;
- optimistic concurrency com `revision`;
- constraint de unicidade para GateState vigente;
- serialização por endpoint de domínio;
- idempotency key.

### 16.3 Regra mínima

Duas chamadas simultâneas para o mesmo Gate e mesma revisão de artefatos não devem produzir dois estados vigentes diferentes.

---

## 17. Auditoria

### 17.1 Eventos obrigatórios

Devem ser auditáveis:

- criação de Project;
- criação de Task;
- alteração de Task;
- criação/edição de Briefing;
- criação/edição/remoção de TaskBlock;
- criação/edição de ExecutionPlan;
- execução de Gate;
- invalidação de Gate;
- mudança de Task.status;
- decisão humana;
- bloqueio;
- cancelamento.

### 17.2 Campos mínimos de auditoria

```text
id
task_id
event_type
actor_type
actor_id/source
before_state
after_state
artifact_refs
reason
created_at
```

### 17.3 Segredos

Auditoria nunca deve gravar:

- API keys;
- tokens;
- headers sensíveis;
- conteúdo integral de `.env`;
- credenciais de providers;
- segredos de projeto.

---

## 18. Providers IA

### 18.1 Uso atual

Provider IA deve ser tratado como ferramenta subordinada ao Gate, não como autoridade absoluta.

No estado atual, o uso de IA deve permanecer restrito principalmente ao `qualification` até que o Context Object esteja consolidado.

### 18.2 Falhas de provider

Falha operacional de provider não deve ser misturada silenciosamente com decisão de produto.

Exemplo ruim:

```text
Provider caiu -> needs_human sem classificação operacional
```

Exemplo melhor:

```text
Provider caiu -> GateDecision needs_human com reason operacional e error_category=provider_failure
```

### 18.3 Campos recomendados para decisões com IA

```text
provider
model
base_url_host
prompt_version
response_format
latency_ms
error_category
confidence
raw_response_ref
```

`raw_response_ref` deve apontar para armazenamento seguro ou log redigido, nunca para payload sensível exposto.

### 18.4 Registry de providers e agentes

O registry P23 e catalogo/read model:

```http
GET /registry/providers
GET /registry/agent-roles
```

Ele pode informar que OmniRoute esta configurado para qualification por meio de booleans seguros, mas nao chama o provider.

Ele lista `diagnostic_agent` como role do Runtime Alpha e `reviewer_agent` como
reviewer deterministico/local de PatchProposal. Roles conceituais como
`control_agent`, `reviewer` e `future_execution_agent` seguem sem runtime amplo.
Um role listado nao autoriza execucao destrutiva, nao altera gates, nao cria
eventos de dominio e nao substitui Permission / Safety Policy.

---

## 19. API e services

### 19.1 Regra de autoridade

Apenas services de domínio devem alterar `Task.status`.

Rotas HTTP devem:

- validar input;
- chamar service;
- retornar resultado;
- não conter lógica própria de transição complexa.

### 19.2 Endpoints manuais

Endpoints manuais de GateDecision devem ser restritos.

Eles podem registrar:

- observação;
- bloqueio com motivo;
- necessidade humana;
- resposta humana;
- evidência complementar.

Eles não devem pular validação formal.

### 19.3 Resposta padrão recomendada

Mutations relevantes devem retornar:

```json
{
  "task": {},
  "gate_decision": {},
  "gate_state": {},
  "invalidated_gates": [],
  "next_allowed_actions": []
}
```

Isso reduz a chance de a UI inferir estado incorretamente.

### 19.4 Diagnostics e logs seguros

Operacao do Control Plane deve usar endpoints read-only para status:

```http
GET /health
GET /diagnostics
```

Logs operacionais podem registrar `task_id`, gate, decision, evento, source e motivo seguro de falha. Eles nao devem registrar API key, token, prompt completo, payload bruto de provider, snapshot grande ou valor literal de `Idempotency-Key`.

---

## 20. UI

### 20.1 UI como operador, não fonte de verdade

A UI deve mostrar:

- estado atual da Task;
- gates vigentes;
- gates obsoletos;
- histórico bruto;
- próximas ações permitidas;
- diferença entre planejamento e execução.

A UI não deve decidir sozinha que uma Task pode avançar.

### 20.2 Indicações obrigatórias

A UI deve diferenciar visualmente:

```text
Gate passed
Gate stale
Gate blocked
Gate needs human
Gate asking user
```

Também deve diferenciar:

```text
Planejamento pronto
Execução pronta
Execução em andamento
Entrega concluída
```

Enquanto não houver execução real, a UI não deve usar textos que sugiram que algo foi implementado.

---

## 21. Regras para futuro Execution Plane

Antes de introduzir agentes executores, o sistema deve possuir:

- estados de Task fechados;
- GateState implementado ou equivalente;
- invalidação de gates;
- Context Object oficial;
- auditoria mínima;
- política de path/root permitida;
- separação clara entre plano e execução;
- logs por operação;
- permissão explícita para comandos destrutivos;
- estratégia de rollback ou contenção.

A primeira execução técnica deve ser read-only sempre que possível.

No P25, o contrato formal do futuro Execution Plane esta documentado em
`docs/EXECUTION_PLANE_CONTRACT.md`. Esse contrato separa `TaskExecutionPlan`
de futuras entidades como `ExecutionRequest`, `ExecutionOperation`,
`ExecutionAttempt` e `ExecutionResult`.

No P27, essa separacao foi detalhada em
`docs/EXECUTION_OPERATION_MODEL.md`. O modelo permanece conceitual: nao ha
request persistida, operation persistida, attempt, result, fila ou worker.

Essa separacao nao implementa runtime. Enquanto nao houver approval, operation
model, dry-run, tool permission matrix, sandbox, rollback e observability, os
estados de runtime como `queued`, `running`, `completed` e `failed` continuam
fora de `Task.status`, schemas ativos e endpoints ativos.

No P30, `docs/PRE_EXECUTION_REVIEW_CHECKLIST.md` consolida os requisitos antes
de qualquer milestone futuro de runtime. O checklist e avaliativo e nao cria
approval, operation ou execucao.

Ordem recomendada:

```text
1. Git status read-only
2. leitura controlada de arquivos
3. análise de diff
4. geração de plano de alteração
5. alteração em branch/sandbox
6. testes
7. review
8. commit manual ou aprovado
```

---

## 22. Critérios de aceite para implementar este contrato

A implementação inicial deste contrato pode ser considerada concluída quando:

- `GateDecision` não for mais a única fonte de estado vigente;
- gates protegidos não puderem ser aprovados manualmente sem validação;
- edição de Briefing invalidar gates posteriores;
- edição de TaskBlocks invalidar decomposição e estratégia;
- edição de ExecutionPlan invalidar estratégia;
- houver registro de revisão dos artefatos usados por decisão;
- chamadas repetidas de validação não criarem estados conflitantes;
- UI mostrar claramente gates vigentes versus obsoletos;
- docs do repo refletirem que o ForgeDesk ainda é Control Plane, não plataforma de execução completa.

---

## 23. Ordem recomendada de implementação

### Fase 1 — Higiene e proteção

1. Bloquear `briefing + continue` manual sem validação.
2. Bloquear `qualification + continue` manual ou restringir fortemente.
3. Garantir `reason` obrigatório para `blocked`.
4. Garantir `questions` obrigatório para `ask_user`.
5. Ajustar docs que confundem planejamento com execução.

### Fase 2 — GateState

1. Criar tabela/modelo `gate_states`.
2. Atualizar services para manter GateState.
3. Adaptar endpoints para retornar GateState.
4. Atualizar UI para exibir decisão vigente.

### Fase 3 — Artifact revision

1. Adicionar `revision` a `tasks`, `briefings`, `task_blocks`, `task_execution_plans`.
2. Incrementar revision em alterações relevantes.
3. Gravar revisions usadas em `GateDecision`.
4. Marcar GateState como `stale` quando artefato mudar.

### Fase 4 — Estados intermediários

1. Adicionar `decomposition_ready`.
2. Adicionar `strategy_ready`.
3. Opcionalmente adicionar `ready_for_execution` como marco sem execução.
4. Migrar transições sem quebrar dados existentes.

### Fase 5 — Context Object

1. Criar service agregador de contexto.
2. Gerar hash/snapshot por gate.
3. Usar Context Object em Qualification/Briefing/Decomposition/Strategy quando aplicável.
4. Preparar interface para agentes futuros.

### Fase 6 — Auditoria e idempotência

1. Criar trilha de eventos ou ampliar GateDecision com campos suficientes.
2. Adicionar idempotency key ou run key para gates.
3. Adicionar controle mínimo de concorrência por Task.
4. Adicionar logs estruturados com `task_id`, `gate`, `decision` e `request_id`.

---

## 24. Regras de não regressão

O ForgeDesk não deve regredir para o modelo antigo de `Chat -> Ask/Build -> Execution -> Git` sem subordinar isso à Task.

Rotas, serviços ou componentes legados não devem ser reativados como atalho para execução.

Qualquer futura integração com Git, SWE, executor, terminal ou agente deve obedecer:

```text
Task -> Briefing -> Gates -> Context -> Execution Plan -> Approval/Readiness -> Execution -> Review -> Delivery
```

---

## 25. Resumo executivo

Este contrato define que o ForgeDesk deve evoluir primeiro como um Control Plane confiável.

A prioridade não é gerar código automaticamente.

A prioridade é garantir que cada Task tenha:

- estado claro;
- contexto oficial;
- gates vigentes;
- decisões auditáveis;
- artefatos versionados;
- invalidação correta;
- proteção contra bypass;
- separação entre planejamento e execução.

Depois disso, agentes e execução coordenada podem ser adicionados como camadas subordinadas.
