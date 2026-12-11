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
uv run --locked zizmor .github/workflows/
uv run --locked semgrep scan --metrics=off --config p/default --config .semgrep/ --severity ERROR --error .
```

Após alterar dependências, regenere o arquivo utilizado pela revisão
de dependências do GitHub:

```bash
uv export --locked --all-groups --no-hashes --no-emit-project --no-header --output-file requirements.txt
```

O gerenciamento das dependências é feito pelo uv.
Não edite `uv.lock` e `requirements.txt` manualmente.
