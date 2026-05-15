# Git Operations

ForgeDesk executa Git e GitHub CLI pelo backend. O browser nao executa comandos locais.

## Rotas

Read-only:

- `GET /projects/{project_id}/git/status`;
- `GET /projects/{project_id}/git/diff`.

Write com confirmacao:

- `POST /projects/{project_id}/git/commit`;
- `POST /projects/{project_id}/git/pull-rebase`;
- `POST /projects/{project_id}/git/push`;
- `POST /projects/{project_id}/git/pr`.

## Modelo De Seguranca

O backend:

- busca o projeto no banco;
- valida `host_path`;
- garante que o caminho e um repositorio Git;
- executa apenas comandos permitidos;
- retorna stdout, stderr, return code e metadados relevantes.

O frontend:

- chama apenas rotas HTTP;
- exige confirmacao visual para acoes write;
- mostra resultado do comando.

## Comandos Read-only

Status:

```bash
git status
```

Diff:

```bash
git diff
git diff --stat
```

Essas acoes nao devem alterar arquivos.

## Comandos Write

Commit:

```bash
git commit -m "<message>"
```

Pull rebase:

```bash
git pull --rebase
```

Push:

```bash
git push
```

PR:

```bash
gh pr create --title "<title>" --body "<body>" --base "<base>"
```

Cada rota write exige `confirm=true`.

## GitHub CLI

O Dockerfile do backend instala `gh`.

Ainda assim, sucesso de PR depende de:

- repo remoto configurado;
- branch adequada;
- autenticacao do `gh`;
- permissao no repositorio.

ForgeDesk nao cria credenciais nem substitui auth local.

## Relacao Com Ask E Build

Ask:

- nao executa Git;
- nao cria commit;
- nao cria PR.

Build:

- pode alterar arquivos pelo executor SWE-AF;
- nao deve fazer push ou PR automaticamente.

Git write continua sendo uma acao separada e confirmada pelo operador.
