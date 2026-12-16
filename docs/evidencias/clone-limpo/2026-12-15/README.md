# Validação de clone limpo

Iniciada em 15/12/2026 e concluída em 16/12/2026, horário de Brasília,
na branch de documentação `docs/readme-clone-limpo`.

Foi clonado o repositório público em outro diretório, usando a `main` no commit
`bb1e330147002ccfa92b30d3a6379caba6d227e9` (merge do PR #38). Esse commit contém
o código testado; a revisão do README é posterior e não altera a aplicação.

## Ambiente e isolamento

- Clone em `/tmp/desafio2-clone-limpo-20261215`, com árvore Git limpa.
- Sem `.env`, `.venv` ou `frontend/node_modules` do host.
- Projeto Compose separado: `desafio2-clone-limpo`; frontend na porta **15173**,
  para não interferir na aplicação da porta 5173.
- Somente o frontend foi iniciado como serviço; seller e buyer locais não foram iniciados.
- Dependências instaladas pelos Dockerfiles com `npm ci` e `uv sync --locked`.
  O cache compartilhado do Docker foi permitido; não é um teste de download sem cache.
- Containers de teste sem montagem do diretório AWS. Nenhum deploy, login Cognito,
  inferência ou pagamento foi executado nesta validação.

As [versões registradas](versoes.json) são Python 3.13.5, uv 0.13.9,
Node 24.22.3 e npm 11.19.1. A [verificação do ambiente](ambiente.json) inclui
commit, estado Git, isolamento e códigos HTTP.

## Reprodução

Na pasta em que deseja guardar o clone:

```bash
git clone --depth 1 --branch main https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2.git
cd scholarship-fde-agentic-payments-desafio2
FRONTEND_PORT=15173 docker compose -p desafio2-clone-limpo up -d --build --wait --wait-timeout 90 frontend
docker compose -p desafio2-clone-limpo build tools frontend-dev
```

Abrir `http://localhost:15173`. A mudança de porta e nome do projeto serve
somente para executar este teste ao lado de outra instalação. No README,
a execução habitual usa a porta 5173 e o nome padrão do Compose.

```bash
docker compose -p desafio2-clone-limpo run --rm --no-deps tools ruff check .
docker compose -p desafio2-clone-limpo run --rm --no-deps tools ruff format --check .
docker compose -p desafio2-clone-limpo run --rm --no-deps tools mypy
docker compose -p desafio2-clone-limpo run --rm --no-deps tools python -m pytest -q -p no:cacheprovider
docker compose -p desafio2-clone-limpo run --rm --no-deps frontend-dev npm run check
docker compose -p desafio2-clone-limpo run --rm --no-deps frontend-dev npm test
docker compose -p desafio2-clone-limpo run --rm --no-deps frontend-dev npm run build
```

## Resultados

**340 testes Python e 68 testes de frontend passaram**, assim como Ruff,
formatação, check TypeScript/Prettier e build Vite. Pytest registrou um aviso de
depreciação do Mangum (`There is no current event loop`), sem falha de teste.
Mypy ficou inconclusivo, conforme explicado abaixo. Cores ANSI e espaços finais
foram normalizados nos logs de texto, preservando os resultados.


O [registro dos checks](checks.json) contém comandos, códigos de saída,
duração e nomes dos logs. As saídas foram guardadas durante a execução,
sem reconstruir resultados a partir de testes anteriores.

| Verificação | Registro |
|---|---|
| Ruff lint | [Saída](python-lint.txt) |
| Ruff formatação | [Saída](python-format.txt) |
| Mypy | Inconclusivo: encerrado após 345,51 s; [saída](python-tipos.txt). |
| Pytest | [Saída](python-testes.txt) |
| Tipos e formatação do frontend | [Saída](frontend-check.txt) |
| Testes jsdom | [Saída](frontend-testes.txt) |
| Build Vite | [Saída](frontend-build.txt) |
| Frontend `/` | HTTP 200; [HTML entregue](frontend.html). |
| Health local `/healthz` | HTTP 200; [Corpo](health.txt). |
| Proxy `/api/buyer/sessao` | HTTP 401 sem token; [Corpo](proxy_buyer_sem_token.txt). |

## Limites

A primeira análise Mypy no container foi encerrada manualmente após 345,51 s
(código 137), com cerca de 2,6 GB de memória residente no ambiente Docker de
3,8 GB. Não houve diagnóstico de erro de tipos antes da interrupção. Isso não
é aprovação do Mypy nem uma medição de falta de memória: o encerramento foi
uma decisão para liberar recursos e seguir os demais checks. A CI do PR #38
já tinha passado, mas esse resultado anterior não substitui o check inconclusivo.


Esta rodada verifica a instalação, os checks simulados e a resposta HTTP da
interface/proxy. Não refaz o fluxo autenticado do agente nem demonstra uma nova
compra. O teste visual da tela de login iniciado antes da interrupção não teve
seu artefato temporário preservado; ele não é usado como prova desta rodada.
As [capturas já versionadas](../../capturas/2026-12-15/README.md) documentam o
login e as tarefas históricas, com suas próprias datas e limites.

Não houve empacotamento Lambda, síntese ou deploy neste teste de documentação.
Depois de conferir os resultados, o projeto de teste foi encerrado com:

```bash
docker compose -p desafio2-clone-limpo down
```

O container da aplicação original não é encerrado por esse comando.
