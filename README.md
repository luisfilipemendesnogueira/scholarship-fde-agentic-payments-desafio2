# Viagens no Vale do Aço

Agente de viagens que decide quando vale a pena pagar por uma informação para
montar um passeio. Você informa o pedido e um teto de consultas; o agente usa
catálogos gratuitos ou compra dados via **x402 v2**, explica a resposta e mostra
o total gasto e os comprovantes.

A interface roda **localmente** e o backend está na **AWS**. Os pagamentos usam
**USDC de teste na Base Sepolia**. Programação, preços, vagas e trajetos são
simulados; consultar não reserva ingressos. Mainnet aparece apenas na análise econômica.

## Como funciona

```mermaid
flowchart TD
    Front["Frontend local · React + Nginx"] -->|Login por convite| Cognito
    Front <-->|Pedido, teto, token e resultado| API
    subgraph AWS["AWS · us-east-1"]
        Cognito["Cognito · cadastro público desabilitado"]
        API["API Gateway · valida access token JWT"] --> Tarefas["Lambda · API de tarefas"]
        Tarefas --> DB["DynamoDB · tarefas, histórico e orçamento"]
        Tarefas --> Fila["SQS"] --> Worker["Lambda · agente Strands"]
        Worker <--> Modelo["Bedrock · Claude Haiku"]
        Worker <--> DB
        Worker --> Assinatura["Role de pagamento + KMS · assinatura"]
        Worker <-->|Catálogos e consultas x402| Seller["Seller · API Gateway + Lambda"]
    end
    Seller --> Facilitador["Facilitador x402"] --> Rede["Base Sepolia · USDC de teste"]
```

O backend reserva o valor **antes de assinar** e confirma o gasto somente após
verificar a transferência. Rede, ativo, destinatário, preço e orçamento são
validados; a chave privada permanece no KMS. Pagamentos incertos mantêm a reserva
e não são repetidos automaticamente. [Detalhes da arquitetura](docs/arquitetura.md).
O seller usa o facilitador PayAI para verificar e liquidar os pagamentos x402.

## Abrir a aplicação

Requisitos: **Git, Docker com Compose 2 ou superior**, acesso à internet e uma
conta convidada no Cognito. No WSL, habilite a integração com o Docker Desktop.

```bash
git clone https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2.git
cd scholarship-fde-agentic-payments-desafio2
docker compose up -d --build frontend
```

Abra **http://localhost:5173** e entre com a conta convidada. Esse comando sobe
somente a interface: **buyer, seller e demais serviços do backend usam a AWS**.
Não é necessário configurar credenciais AWS no computador para usar o chat.

Antes de enviar, defina o **Teto deste pedido** em USDC de teste, com até seis
casas decimais. O limite fixo de 0,05 foi removido: você escolhe o valor.
Zero desativa compras. Mensagens do chat não aumentam o teto. O saldo da carteira,
o teto de consultas e o orçamento de ingressos em reais são valores separados.
O uso do modelo gera custo AWS mesmo quando nenhuma consulta é comprada.

Não precisa copiar `.env` para acessar a demo. Os arquivos
[.env.example](.env.example) e [frontend/.env.example](frontend/.env.example)
contêm valores fictícios para configurar outro ambiente. Nunca coloque senhas
ou chaves privadas nesses arquivos.

Para parar: `docker compose down`. Desenvolvimento com atualização automática,
seller local, CLI e acesso pelo celular estão no [guia Docker](docs/guias/docker.md).
A instalação direta com Node está no [guia da interface](docs/guias/interface-local.md).

A [página de pagamento humano com MetaMask](docs/guias/metamask-local.md) é um
fluxo opcional em localhost, protegido pelo mesmo login Cognito, com carteira
própria e o mesmo seller AWS. Agenda e bilheteria aparecem organizadas por local;
trajetos destacam duração e chegada. Histórico, comprovantes e JSON ficam
recolhidos. A tela permite conferir uma pendência na rede mesmo sem informar
o hash, preservando o registro antes de remover um bloqueio comprovadamente
resolvido. Essa conferência não envia outro pagamento.

Alterações apenas nessa interface são publicadas localmente com
`docker compose up -d --build frontend`, sem deploy AWS.

## O que o seller vende

| Endpoint público | USDC de teste | Informação |
|---|---:|---|
| `GET /agenda/cotacoes` | 0,01 | Horários e preços de referência por data; não confirma vagas. |
| `GET /bilheteria/cotacoes` | 0,03 | Horário, preço final e vagas por sessão. |
| `GET /mobilidade/tempo-de-trajeto` | 0,02 | Duração e chegada estimada por trajeto, saída e meio de transporte. |

`GET /catalogo/atracoes` e `GET /catalogo/ofertas` são gratuitos. O segundo
publica preço, cobertura e atualização das ofertas. As rotas pagas respondem
**HTTP 402** com a oferta e entregam o recurso após pagamento válido, sem Cognito.
O login é exigido nas rotas do **buyer**, que iniciam e acompanham as tarefas.

Exemplo: quatro pessoas saem do Parque das Cachoeiras às 14h, com R$150 para
os ingressos. A bilheteria informa vagas e total de R$128; o trajeto de 45 minutos
elimina a sessão das 14h30 e torna viável a das **16h30**. Para pedir apenas
horários e preços de referência, a agenda de 0,01 pode bastar.

A [programação fictícia de 20 a 26/12/2026](docs/guias/programacao-simulada.md)
inclui Usiminas, Aperam e Usipa (CEBUS e atividades educativas). Agenda e
bilheteria usam uma base compartilhada; datas sem cadastro retornam sessões
vazias. O cenário anterior de 14/12 permanece cadastrado.
Não há sessões cadastradas em 25/12. Os atalhos de datas da MetaMask são uma
referência mantida no frontend, não uma consulta de vagas.

## Evidências da entrega

| Requisito | Registro |
|---|---|
| Instalação a partir de clone limpo | [Comandos, versões e resultados](docs/evidencias/clone-limpo/2026-12-15/README.md). |
| Login, teto, respostas e comprovantes | [12 capturas da interface e do terminal](docs/evidencias/capturas/2026-12-15/README.md). |
| HTTP 402 das três ofertas na AWS | [Agenda](docs/evidencias/capturas/2026-12-15/09-agenda.txt), [bilheteria](docs/evidencias/capturas/2026-12-15/09-bilheteria.txt) e [mobilidade](docs/evidencias/capturas/2026-12-15/09-mobilidade.txt). |
| Acesso sem token e autenticado | [Mesmo pedido: HTTP 401, ausência de tarefa, autenticação e execução](docs/evidencias/acesso/sequencia-35816ec8-ead6-4433-99ae-3a0f879fb644/README.md). |
| Compra útil, teto 0,05 | [Bilheteria + mobilidade, gasto 0,05 e dado entregue](docs/evidencias/baterias/entrega-final/02-compra.json). |
| Mesmo pedido, teto 0,03 | [Bilheteria confirmada e mobilidade bloqueada antes da assinatura, mesmo com autorização no chat](docs/evidencias/execucao-remota/cenarios/bloqueio-1e72eaa5-36dd-44db-bf40-aa16bf9ba31b.json). |
| Dados gratuitos suficientes | [Teto 0,05 disponível e gasto zero](docs/evidencias/baterias/entrega-final/01-gratuito.json). |
| Quando a agenda basta | [Horários e preços de referência por 0,01](docs/evidencias/baterias/inicial/07-agenda.json). |
| Carteira e assinatura KMS | [Primeira compra](docs/evidencias/pagamentos/primeira-compra.md) e [permissões](infra/stacks/carteira.py). |
| KPI e viabilidade econômica | [Baseline 0/4 versus agente 3/4](docs/analises/kpi.md); [Mainnet simulada em 100 e 10.000 vendas/mês](docs/analises/viabilidade-economica.md), com fontes e custos de seller e buyer separados. |

As execuções vêm de rodadas identificadas. Falhas e reservas incertas foram
preservadas; as capturas recuperam tarefas existentes, sem refazer as compras.
Veja a [revisão de entrega e seus limites](docs/guias/entrega.md).

## Testes e publicação

Os testes abaixo usam simulações e não iniciam pagamentos ou inferências:

```bash
docker compose build tools frontend-dev
docker compose run --rm tools
docker compose run --rm --no-deps frontend-dev npm run check
docker compose run --rm --no-deps frontend-dev npm test
docker compose run --rm --no-deps frontend-dev npm run build
```

A [CI](.github/workflows/pr.yml) verifica lint, tipos, testes, segurança, build e
síntese CDK. **O deploy AWS é manual**, pelo terminal; não há deploy por CI/CD.
O [PR das evidências](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/pull/38)
foi mergeado com os workflows aprovados. Consulte os checks do PR correspondente
a qualquer alteração posterior.

Para publicar mudanças no backend, gere o pacote antes do synth:

```bash
uv run --locked python scripts/empacotar_lambda.py
cdk synth --no-lookups
```

Configuração AWS, bootstrap, permissões e comandos de deploy estão no
[guia remoto](docs/guias/execucao-remota.md). Testes reais exigem conta convidada,
saldo de teste e geram custos: [guia da bateria](docs/guias/bateria-remota.md).

## Onde encontrar o código

`frontend/`: interface · `buyer/`: agente, orçamento e pagamentos · `seller/`: API
e dados · `infra/`: CDK e políticas · `scripts/`: validações · `docs/`: guias e evidências.

[Documentação completa](docs/README.md) · [Instruções para agentes](AGENTS.md) ·
[Workflows e proteção da main](docs/guias/github.md).

Dependências: Python com **uv**, JavaScript com **npm**, versões fixadas nos lockfiles.
Após alterar dependências Python, regenere o arquivo usado pela revisão de dependências:

```bash
uv export --locked --all-groups --no-hashes --no-emit-project --no-header --output-file requirements.txt
```

Não edite os lockfiles ou `requirements.txt` manualmente.
