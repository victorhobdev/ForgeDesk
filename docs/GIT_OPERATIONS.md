# Git Operations

Este documento define o papel de Git no ForgeDesk apos o realinhamento de produto.

Estado atual do codigo: as rotas e paineis Git operacionais antigos foram
arquivados em `legacy/old-chat-ask-git-runtime/`. O backend agora possui
`GitDelivery` local controlado, subordinado a `PatchApplication` aplicada. Ele
cria branch local e commit local dos paths aprovados, mas nao faz push, PR
remoto, merge ou deploy.

Git continua sendo ferramenta operacional importante, mas nao e fluxo principal, nem substitui briefing, gates, review ou entrega.

## Principio

Git e subordinado a Task.

Acoes Git devem existir para apoiar:

- review;
- auditoria;
- entrega;
- release;
- integracao com repositorio.

Git nao decide se uma tarefa esta pronta.

Regra:

```text
git clean != Task delivered
commit created != Task approved
PR opened != Task complete
```

## Papel No Fluxo Alvo

No fluxo:

```text
Task -> Briefing -> Gates -> Agentes -> Execucao coordenada -> Review -> Entrega
```

Git aparece principalmente em:

```text
- validacao de estado do repositorio;
- controle de diff;
- review contra briefing;
- preparacao de entrega;
- commit/PR/release quando aprovado.
```

Implementado hoje:

```http
POST /patch-applications/{application_id}/git-deliveries
GET /git-deliveries/{delivery_id}
```

Esse fluxo exige approval explicito, bloqueia contexto stale, bloqueia dirty
paths fora do escopo da aplicacao e registra `GitDelivery`.

## Read-only

Operacoes read-only continuam permitidas apenas quando subordinadas a servicos
especificos e nao como shell livre.

Exemplos futuros alem do commit local ja implementado:

```text
git status
git diff
git diff --stat
git log
git branch
```

Uso esperado:

- detectar alteracoes;
- comparar resultado com briefing;
- apoiar Reviewer Agent;
- apoiar Release Agent;
- registrar evidencias de entrega.

## Write Actions

Acoes write exigem politica, contexto, PatchApplication aplicada e confirmacao
quando aplicavel.

Exemplos:

```text
git commit
git pull --rebase
git push
gh pr create
```

Essas acoes nao devem ser acionadas apenas porque um executor terminou.

Condições minimas:

- tarefa identificada;
- briefing conhecido;
- review concluido ou politica explicita;
- risco avaliado;
- operador confirmou quando necessario.

## Relacao Com Agentes

### Reviewer Agent

Hoje nao usa Git. Futuramente podera usar Git read-only para:

- analisar diff;
- identificar arquivos alterados;
- verificar desvio de escopo;
- comparar alteracoes com briefing.

Nao pode:

- fazer commit;
- abrir PR;
- declarar entrega sem evidencia suficiente.

### Release Agent

Ainda nao existe. Futuramente podera preparar:

- commit;
- PR;
- resumo de entrega;
- informacao de branch;
- recomendacao de release.

Nao deve publicar sem politica ou confirmacao.

### Execution Agents

Ainda nao existem como agentes de escrita ampla. A alteracao atual ocorre via
PatchApplication controlada; push/PR automaticos continuam bloqueados.

## Rotas Ou Implementacoes Arquivadas

O legado arquivado em `legacy/old-chat-ask-git-runtime/` continha rotas como:

```text
/projects/{project_id}/git/status
/projects/{project_id}/git/diff
/projects/{project_id}/git/commit
/projects/{project_id}/git/pull-rebase
/projects/{project_id}/git/push
/projects/{project_id}/git/pr
```

Essas rotas nao estao ativas no runtime atual. O endpoint ativo e o
GitDelivery task/proposal/application-aware; qualquer reaproveitamento do legado
precisa preservar essa subordinacao.

O contrato novo nao e "Git por projeto/chat", e sim "Git como operacao associada a tarefa, review e release".

## Confirmacao

Write actions continuam exigindo confirmacao quando houver risco.

Confirmacao deve ser ainda mais importante quando a acao:

- altera historico;
- envia codigo para remoto;
- abre PR;
- publica release;
- afeta branch compartilhada;
- depende de credencial;
- pode sobrescrever alteracoes.

## GitHub CLI

GitHub CLI pode ser usado como ferramenta, mas nao deve ser dependencia conceitual do produto.

Sucesso de PR depende de:

- repo remoto;
- branch adequada;
- autenticacao;
- permissao;
- politica de release.

ForgeDesk nao deve esconder falhas de auth ou permissao.

## O Que Registrar

Operacoes Git relevantes devem registrar:

```text
task_id:
operacao:
comando:
stdout:
stderr:
return_code:
branch:
arquivos_afetados:
executed_at:
confirmacao:
```

Quando usadas em entrega, tambem devem registrar:

```text
relacao_com_briefing:
relacao_com_review:
pendencias:
```

## Fora Do Escopo

Git Operations nao define:

- fluxo de tarefa;
- briefing;
- estados da tarefa;
- papel dos agentes;
- runtime de execucao;
- politica completa de release.

Esses pontos pertencem aos documentos principais do ForgeDesk.

## Regra Final

Git e evidencia e mecanismo de entrega.

A autoridade sobre a tarefa continua sendo:

```text
Task -> Briefing -> Gates -> Review -> Delivery
```
