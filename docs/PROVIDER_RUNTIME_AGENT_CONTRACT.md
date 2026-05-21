# Provider Runtime Agent Contract

Status: M6 - Provider Runtime Agent Alpha concluido em fatia segura
Escopo: provider agent estruturado, bloqueado por padrao sem credential/client
Data de referencia: 2026-05-20

## 1. Objetivo

Introduzir uma superficie minima para agente com provider externo sem conceder
capacidade operacional perigosa.

Endpoint:

```http
POST /provider-runtime-agent/invocations
```

## 2. Garantias

- exige `confirm_provider_runtime=true`;
- exige role `provider_runtime_agent`;
- provider inicial permitido: `omniroute`;
- bloqueia quando credencial esta ausente;
- bloqueia quando nao ha client de provider runtime injetado;
- token fica somente em memoria;
- respostas sanitizam o segredo conhecido;
- input retornado e apenas um resumo de chaves/tamanho, nao o payload bruto;
- output e estruturado e marcado com `requires_review=true`;
- output nunca aplica mudanca diretamente;
- nao cria PatchProposal automaticamente;
- nao aplica patch;
- nao escreve arquivos do projeto;
- nao roda shell;
- nao usa CLI;
- nao opera Git;
- nao faz merge;
- nao faz deploy;
- nao cria worker, scheduler ou queue.

## 3. Resultado Estruturado

A resposta inclui:

- `status`;
- `agent_role`;
- `provider`;
- `output_kind`;
- `summary`;
- `findings`;
- `recommendations`;
- `blockers`;
- `warnings`;
- flags de seguranca;
- `sanitized_input_summary`;
- `sanitized_provider_output`.

## 4. Caminhos Permitidos

- Com credencial ausente: retorna `blocked`.
- Com credencial e sem client runtime: retorna `blocked`.
- Em testes/fakes: executa provider client injetado e valida sanitizacao.

## 5. Fora de Escopo

- provider real HTTP default em runtime de produto;
- aplicar output como patch;
- merge/deploy;
- shell livre;
- comando arbitrario;
- fila, worker ou scheduler;
- distribuicao multiagente.
