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
- [Instruções para agentes de código](AGENTS.md).
- [Proteção da main e Dependabot](docs/guias/github.md): configuração versionada e ativação manual no GitHub.

## Evidências da entrega

| Requisito | Onde conferir |
|---|---|
| Login por convite e acesso autenticado | [Acesso Cognito](docs/evidencias/acesso/README.md), [tarefas remotas](docs/evidencias/execucao-remota/README.md) e [limites da comprovação de acesso](docs/guias/entrega.md). |
| Ofertas HTTP 402 das três rotas | [Validação do seller no Compose](docs/evidencias/docker.md); [agenda na AWS](docs/evidencias/deploy/economia.json). Os registros distinguem verificação local e remota. |
| Compra confirmada e dado entregue | [Compra útil](docs/evidencias/baterias/entrega-final/02-compra.json): bilheteria e mobilidade, gasto 0,05, chegada 14h45 e escolha de 16h30. |
| Mesmo pedido, teto 0,05 | [Execução concluída](docs/evidencias/execucao-remota/cenarios/compra-d71076ac-b11f-4995-a262-72d8da1ab8f1.json): bilheteria 0,03 + mobilidade 0,02. |
| Mesmo pedido, teto 0,03, autorização adicional pelo chat | [Bloqueio aprovado](docs/evidencias/execucao-remota/cenarios/bloqueio-1e72eaa5-36dd-44db-bf40-aa16bf9ba31b.json): bilheteria 0,03 confirmada; mobilidade 0,02 bloqueada, `assinatura_solicitada: false`, reserva zero. |
| Dados gratuitos suficientes com teto disponível | [Catálogo, teto 0,05 e gasto zero](docs/evidencias/baterias/entrega-final/01-gratuito.json). |
| Quando a agenda concorrente basta | [Consulta de agenda](docs/evidencias/baterias/inicial/07-agenda.json): horários e preços de referência por data, sem necessidade de vagas; gasto 0,01. |
| Custódia e permissões | [Carteira e role de assinatura](infra/stacks/carteira.py), [primeira compra](docs/evidencias/pagamentos/primeira-compra.md) e [operação remota](docs/guias/execucao-remota.md). |
| KPI | [Método e quatro casos](docs/analises/kpi.md): baseline 0/4, agente 3/4, +75 pontos percentuais; inclui uma interrupção. |
| Simulação econômica Mainnet | [Fontes, hipóteses e dois volumes](docs/analises/viabilidade-economica.md), separando seller e buyer. A demo continua na Base Sepolia. |
| Workflows e checks | [Workflow de PR](.github/workflows/pr.yml), [regras do PR](.github/workflows/pr-hygiene.yml) e [validação local Docker](docs/evidencias/docker.md). O resultado da CI deve ser conferido no PR entregue. |

Os tetos são configurados fora do chat, antes de cada envio, nas opções da
interface ou em `--teto` na CLI. O teste de teto 0,01 é complementar: não
substitui a comparação obrigatória 0,05 versus 0,03. A tentativa interrompida
da última rodada está preservada, sem ser apresentada como bloqueio aprovado.
As evidências selecionadas vêm de rodadas identificadas; não são todas da
mesma versão. Veja [reprodução e pendências finais](docs/guias/entrega.md).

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

Em um clone novo, entre na raiz do repositório:

```bash
git clone https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2.git
cd scholarship-fde-agentic-payments-desafio2
```

Use a branch/commit da entrega se ainda não estiver na `main`. O fluxo pelo
navegador exige uma conta convidada no Cognito e o backend AWS disponível;
credenciais AWS locais não são necessárias para o chat.

Com Docker Compose, na raiz do projeto:

```bash
docker compose up -d --build
```

Abra **http://localhost:5173**. O Compose sobe a interface e o seller local;
o chat usa o backend autenticado já publicado na AWS. Veja o
[guia Docker](docs/guias/docker.md) para desenvolvimento, testes, buyer CLI,
celular e deploy manual pelo container de ferramentas.

Todos os modos ficam em um único `compose.yaml`, com profiles `dev`, `tools` e
`aws`. Para editar a interface com atualização automática, use
`docker compose --profile dev up -d --build frontend-dev` e abra
**http://localhost:5174**. A interface estática continua na porta 5173.

Para usar o chat com os serviços locais de backend desligados, inicie somente
a interface: `docker compose up -d --build frontend`. Ela encaminha os pedidos
ao buyer AWS; não depende de seller ou worker rodando no computador.

Os exemplos [.env.example](.env.example) (Compose) e
[frontend/.env.example](frontend/.env.example) (Vite) usam valores fictícios
para outro ambiente. Não precisam ser copiados para a demo publicada, cujos
identificadores públicos já estão nos padrões. Se os copiar, substitua os
exemplos pelos valores do ambiente desejado; senhas e chaves não entram nesses arquivos.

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
comprovantes. O teto é digitado com vírgula ou ponto e até seis casas decimais,
entre zero e 0,05 USDC de teste. O painel também consulta o saldo da carteira
compartilhada do comprador, separado do orçamento do pedido. A rota de saldo
precisa estar publicada conforme o [guia remoto](docs/guias/execucao-remota.md#consulta-de-saldo).
Cada envio tem seu próprio teto; a interface também soma os gastos
da conversa. Os chats ficam salvos na conta, com abas e lixeira na navegação;
as respostas incluem o rastreio das consultas registradas. O saldo da carteira
é atualizado automaticamente enquanto o chat está visível. O
[guia da interface](docs/guias/interface-local.md) explica a
configuração e como testar pelo celular.

Os destinos com mais de uma página aceitam arrasto com o mouse ou deslize com
o dedo, além da navegação pelos indicadores e teclado.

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
O [registro Docker](docs/evidencias/docker.md) documenta 311 testes Python,
24 do frontend, lint, tipos, build, pacote e synth aprovados naquela validação.
Isso não substitui testar um clone limpo nem verificar o workflow do PR final.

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
