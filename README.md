# Viagens no Vale do Aço

Demonstração do desafio individual de Agentic Payments com x402. O agente recebe
um pedido de viagem e um teto de consultas, escolhe informações gratuitas ou
pagas e responde com dados e comprovantes. O login usa convite Cognito; a
interface roda localmente e conversa com o backend publicado na AWS.

Programação, preços, vagas e trajetos são simulados. As consultas são pagas em
USDC de teste na Base Sepolia; os ingressos são apresentados em reais. Consultar
vagas não reserva ingressos. Usar o modelo gera custo AWS mesmo com teto zero.

## Por onde começar

- [Mapa do código e da arquitetura](docs/arquitetura.md).
- [Índice da documentação](docs/README.md): guias de uso, operação e análises.
- [Índice das evidências](docs/evidencias/README.md): resultados e limitações por rodada.
- [KPI medido](docs/analises/kpi.md) e [viabilidade econômica](docs/analises/viabilidade-economica.md): comparação retrospectiva, fontes e simulação Mainnet em dois volumes.

## Estrutura

```text
buyer/                  Backend comprador
  agente/               Modelo, ferramentas, planejamento e resposta
  pagamentos/           Carteira, assinatura KMS e cliente x402
  orcamento/            Orçamento em memória e DynamoDB
  tarefas/              Persistência e API das tarefas
  acesso/               Validação da sessão autenticada
  tests/                Testes separados pelas mesmas responsabilidades
seller/                 API FastAPI vendedora
  catalogos/            Atrações e ofertas públicas
  servicos/             Agenda, bilheteria e mobilidade simuladas
  tests/                Testes dos serviços, API e pagamentos
frontend/src/           Interface React
  components/           Componentes do chat e dos destinos
  pages/                Login e primeiro acesso
  services/             API e Cognito
  utils/                Contexto e totais da conversa
  data/                 Catálogo editorial, sugestões e fotos
  styles/               Estilos da interface
infra/                  Aplicação CDK, stacks, políticas e testes
scripts/                Empacotamento, validação remota e testes dos executores
docs/                   Guias, análises e evidências
```

Buyer, seller e infraestrutura compartilham o projeto uv da raiz. As entradas
CLI e Lambda permanecem nos caminhos documentados no [mapa do projeto](docs/arquitetura.md).

## Instalar e abrir a interface

Com Docker Compose, na raiz do projeto:

```bash
docker compose up -d --build
```

Abra **http://localhost:5173**. O Compose sobe a interface e o seller local;
o chat usa o backend autenticado já publicado na AWS. Veja o
[guia Docker](docs/guias/docker.md) para desenvolvimento, testes, buyer CLI,
celular e deploy manual pelo container de ferramentas.

Também é possível executar diretamente no computador:

```bash
uv sync --locked --dev
source "$HOME/.nvm/nvm.sh"
nvm use
npm --prefix frontend ci
npm --prefix frontend run dev
```

Abra **http://localhost:5173** e use o e-mail e a senha do convite Cognito.
O chat recebe pedido e teto, acompanha a tarefa e mostra resposta, gasto e
comprovantes. Cada envio tem seu próprio teto; a interface também soma os gastos
da conversa. O [guia da interface](docs/guias/interface-local.md) explica a
configuração e como testar pelo celular.

## Executar o seller localmente

```bash
uv run --locked uvicorn seller.app:app --reload --host 127.0.0.1 --port 8000
```

- [Documentação da API](http://127.0.0.1:8000/docs).
- [Health](http://127.0.0.1:8000/health).
- [Catálogo gratuito de atrações](http://127.0.0.1:8000/catalogo/atracoes).

Configure `SELLER_ADDRESS` com o endereço público do seller para habilitar
pagamentos. O catálogo tem oito atrações. Agenda custa 0,01 USDC de teste;
bilheteria, 0,03; mobilidade, 0,02 por trajeto e meio de transporte.
Mobilidade aceita `carro`, `onibus`, `a_pe` ou `bicicleta`. A cobertura é publicada
em `/catalogo/ofertas`, sem integração com mapas ou trânsito real.

## Verificações locais

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -q
uv run --locked pre-commit run --all-files
```

Para a interface, com o Node da `.nvmrc` ativo:

```bash
npm --prefix frontend run check
npm --prefix frontend test
npm --prefix frontend run build
```

Os testes locais usam simulações; não executam o Haiku nem pagamentos reais.
Os comandos de validação na AWS estão no [guia da bateria](docs/guias/bateria-remota.md).

## Empacotar e publicar

```bash
uv run --locked python scripts/empacotar_lambda.py
cdk synth --no-lookups
```

O pacote usa dependências de execução fixadas no lock e verifica os imports
sem depender da `.venv`. O resultado fica em `build/lambda/aplicacao.zip`, ignorado
pelo Git. O synth rejeita pacotes desatualizados. Consulte o
[guia de execução remota](docs/guias/execucao-remota.md) antes de fazer deploy.

## Dependências

O gerenciamento é feito pelo uv. Após alterar dependências, regenere o arquivo
usado pela revisão de dependências do GitHub:

```bash
uv export --locked --all-groups --no-hashes --no-emit-project --no-header --output-file requirements.txt
```

Não edite `uv.lock` e `requirements.txt` manualmente.
