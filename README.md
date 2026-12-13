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

- `seller/`: API FastAPI, catálogos gratuitos e três rotas pagas com x402.
- `buyer/`: agente comprador, orçamento persistente, API de tarefas e worker.
- `frontend/`: interface web, a implementar.
- `infra/`: stacks CDK de carteiras, acesso, tarefas e execução.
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

O catálogo contém oito atrações do Vale do Aço. Para habilitar os pagamentos,
configure `SELLER_ADDRESS` com o endereço público do seller. A interface web
ainda será implementada e continuará local.

## Primeira compra x402

Veja a [evidência da primeira compra na Base Sepolia](docs/evidencias/primeira-compra.md),
incluindo os testes de orçamento e o dado entregue ao buyer.

## Meios de transporte

`GET /mobilidade/tempo-de-trajeto` aceita `meio=carro`, `onibus`,
`a_pe` ou `bicicleta`. Sem o parâmetro, o padrão da API é `carro`.
Cada consulta de um meio custa **0,02 USDC de teste**; comparar os quatro
custa 0,08 USDC de teste, sujeito ao teto da tarefa.

Tempos e acréscimos de horário de pico são fictícios. Os trajetos cobertos,
nos dois sentidos, são Parque Ipanema ↔ Centro Cultural Usiminas,
Parque das Cachoeiras ↔ Centro Cultural Usiminas e Centro Cultural Usiminas
↔ Centro Cultural Aperam. Não há integração com mapas ou trânsito real.

## Agente comprador

Veja os [cenários locais com o Haiku e pagamentos x402](docs/evidencias/agente-local.md).

## Persistência de tarefas e orçamento

Veja a [implementação e validação local da persistência](docs/evidencias/persistencia-tarefas.md).

## Execução remota

A API autenticada de tarefas, o worker SQS e o seller em Lambda foram
publicados na AWS. Quatro cenários com Cognito e Haiku reais validaram compra
útil, escolha gratuita, teto zero e bloqueio apesar da autorização pelo chat.
A interface React roda localmente e se conecta a esse backend.

## Interface local

```bash
source "$HOME/.nvm/nvm.sh"
nvm use
npm --prefix frontend ci
npm --prefix frontend run dev
```

Abra **http://localhost:5173**. Use o e-mail e a senha do convite Cognito.
O layout se adapta a PC e celular. Depois do login, o chat recebe mensagens,
acompanha pedidos e mostra respostas, gastos e comprovantes da API remota.
Cada envio tem seu próprio teto; a interface também mostra o total da conversa. Navegar nos destinos não cria tarefas;
enviar um pedido gera uso AWS mesmo com teto zero.

Veja o [guia da interface, configuração e teste no celular](docs/interface-local.md).

## Pacote do backend

Antes de sintetizar ou publicar a infraestrutura, gere o pacote Linux:

```bash
uv run --locked python scripts/empacotar_lambda.py
cdk synth --no-lookups
```

O build usa apenas dependências de execução fixadas no `uv.lock`, verifica
os imports sem a `.venv` e gera `build/lambda/aplicacao.zip`, ignorado pelo Git.
O synth rejeita pacotes antigos se os fontes ou o lock mudarem.

Veja a [arquitetura, configuração e operação](docs/execucao-remota.md),
as [evidências reais e limitações](docs/evidencias/execucao-remota.md)
e o [histórico dos testes locais](docs/evidencias/execucao-remota-preparacao.md).
