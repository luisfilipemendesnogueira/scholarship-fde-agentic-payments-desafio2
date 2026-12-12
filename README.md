# scholarship-fde-agentic-payments-desafio2

## Verificações locais

Instale as dependências de desenvolvimento:

```bash
uv sync --locked --dev
```

Execute as verificações:

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked zizmor .github/workflows/
uv run --locked semgrep scan --metrics=off --config p/default --config .semgrep/ --severity ERROR --error .
uv run --locked pytest -v
```

Após alterar dependências, regenere o arquivo utilizado pela revisão
de dependências do GitHub:

```bash
uv export --locked --all-groups --no-hashes --no-emit-project --no-header --output-file requirements.txt
```

O gerenciamento das dependências é feito pelo uv.
Não edite `uv.lock` e `requirements.txt` manualmente.

## Estrutura do repositório

- `seller/`: API FastAPI, catálogo e futuras rotas pagas com x402.
- `buyer/`: pacote reservado ao agente comprador e ao controle de orçamento.
- `frontend/`: interface web, a implementar.
- `infra/`: infraestrutura AWS como código, a implementar.
- `scripts/`: scripts auxiliares de desenvolvimento e operação.
- `docs/`: documentação de arquitetura, decisões e evidências.

Buyer e seller compartilham inicialmente o projeto uv da raiz.
Os arquivos `.gitkeep` permitem versionar diretórios ainda vazios.

## Executar a API localmente

Na raiz do repositório, após instalar as dependências:

```bash
uv run --locked uvicorn seller.app:app --reload --host 127.0.0.1 --port 8000
```

- Documentação interativa: http://127.0.0.1:8000/docs
- Estado da API: http://127.0.0.1:8000/health
- Catálogo gratuito: http://127.0.0.1:8000/catalogo/atracoes

O catálogo contém oito atrações do Vale do Aço. Pagamentos x402, buyer,
frontend e infraestrutura AWS ainda não estão implementados.

## Primeira compra x402

Veja a [evidência da primeira compra na Base Sepolia](docs/evidencias/primeira-compra.md),
incluindo os testes de orçamento e o dado entregue ao buyer.
