# Deploy Governance Contract

Status: M9 - Deploy Governance Alpha contrato inicial
Escopo: contrato futuro; nenhuma implementacao de deploy
Data de referencia: 2026-05-20

## 1. Objetivo

Definir os prerequisitos minimos para qualquer deploy futuro sem abrir uma
superficie operacional de deploy nesta fase.

## 2. Estado Atual

Deploy permanece indisponivel.

Nao existe:

- endpoint de deploy;
- provider de deploy;
- ambiente alvo configurado;
- secrets de deploy em runtime;
- rollback remoto de deploy;
- worker, scheduler ou queue de deploy;

M8.1 adicionou merge governado mutavel para PR remoto via API GitHub-first, mas
isso nao satisfaz sozinho os requisitos de deploy. Deploy continua sem endpoint
e sem provider.

## 3. Pre-Requisitos Para Futuro Deploy

Antes de qualquer implementacao de deploy, devem existir:

- Merge Governance com endpoint mutavel seguro e auditavel;
- PR remoto sincronizado com review/checks aprovados;
- policy de ambientes;
- modelo de credentials/secrets que nao exponha valores em logs;
- rollback remoto definido e testado;
- dry-run/readiness de deploy separado de deploy real;
- confirmacao explicita e especifica por ambiente;
- audit trail com artifacts e snapshots;
- limites de timeout/retry/custo;
- estrategia de failure/partial deploy/manual recovery;
- testes com fake provider antes de provider real.

## 4. Guardrails

Qualquer deploy futuro deve:

- ser bloqueado por default;
- exigir confirmacao humana especifica;
- nunca usar shell livre;
- nunca aceitar comando arbitrario;
- nunca vazar secrets;
- nunca rodar via worker/scheduler sem contrato adicional;
- nunca ser acionado automaticamente por merge;
- persistir status, artifact, ambiente, commit/PR e operador.

## 5. Blocker Atual

A proxima etapa alem deste contrato exigiria implementar deploy ou preparar
infraestrutura operacional de deploy. Mesmo com merge mutavel governado em M8.1,
isso permanece bloqueado ate existirem policy de ambientes, rollback remoto,
modelo de secrets, readiness/dry-run de deploy e testes com fake provider.
