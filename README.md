# Viagens no Vale do Aço

Agente de viagens que decide quando vale a pena pagar por uma informação para
montar um passeio. Você informa o pedido e um teto de consultas; o agente usa
catálogos gratuitos ou compra dados via **x402 v2**, explica a resposta e mostra
o total gasto e os comprovantes.

A interface está no **Amplify Hosting**, com backend na **AWS** e acesso por
convite no Cognito. Também pode ser executada localmente para desenvolvimento.
Os pagamentos usam **USDC de teste na Base Sepolia**. Programação, preços, vagas e trajetos são
simulados; consultar não reserva ingressos. Mainnet aparece apenas na análise econômica.

## Como funciona

A interface e o backend estão na AWS. Você pode pedir ajuda ao **agente de
viagens**, que usa Claude Haiku 4.5 no Bedrock, ou consultar os serviços com
**sua própria MetaMask**. Os dois caminhos usam o mesmo seller x402.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"background": "#20253d", "primaryColor": "#2b3354", "primaryTextColor": "#f1f5f9", "primaryBorderColor": "#818cf8", "lineColor": "#a5b4fc", "secondaryColor": "#303951", "tertiaryColor": "#252c45", "clusterBkg": "#20253d", "clusterBorder": "#64748b", "edgeLabelBackground": "#20253d", "fontFamily": "Arial, sans-serif"}}}%%
flowchart LR
    Pessoa["Visitante<br/>Navegador"]
    MetaMask["MetaMask do visitante<br/>Aprova cada compra"]

    subgraph AWS["AWS · us-east-1 · publicação manual"]
        Front["Amplify Hosting<br/>React · HTTPS"]
        Cognito["Cognito<br/>Login só por convite"]
        API["API Gateway · buyer<br/>Valida access token JWT"]
        Tarefas["Lambda · tarefas<br/>Pedido, teto e histórico"]
        Fila["SQS<br/>Execução assíncrona"]
        Worker["Lambda · worker<br/>Agente Strands"]
        Modelo["Bedrock<br/>Claude Haiku 4.5"]
        DB[("DynamoDB<br/>Tarefas, reservas e gastos")]
        KMS["Role de pagamento + KMS<br/>Assina sem expor a chave"]
        Seller["API Gateway + Lambda · seller<br/>Catálogos grátis e consultas x402"]
    end

    PayAI["Facilitador PayAI<br/>Verifica e liquida"]
    Rede["Base Sepolia<br/>USDC de teste"]

    Pessoa -->|Abre o site| Front
    Front <-->|Login| Cognito
    Front <-->|Pedido, teto e resultado| API
    API -->|Token válido| Tarefas
    Tarefas <-->|Dados por usuário| DB
    Tarefas -->|Enfileira o pedido| Fila
    Fila --> Worker
    Worker <-->|Modelo e ferramentas| Modelo
    Worker <-->|1. Reserva antes de assinar| DB
    Worker -->|2. Solicita assinatura| KMS
    Worker <-->|3. Consulta e envia autorização x402| Seller
    Seller -->|4. Verifica e liquida pagamento| PayAI
    PayAI -->|Transfere USDC| Rede
    Worker -->|5. Confere transferência na rede| Rede
    Front -.->|Fluxo humano no navegador| MetaMask
    MetaMask <-->|Consulta e autorização x402| Seller

    classDef visitante fill:#1e293b,stroke:#94a3b8,color:#f8fafc,stroke-dasharray:4 3;
    classDef acesso fill:#2b3354,stroke:#818cf8,color:#f8fafc;
    classDef execucao fill:#28364c,stroke:#60a5fa,color:#f8fafc;
    classDef pagamento fill:#3b2e34,stroke:#fb923c,color:#fff7ed;
    class Pessoa,MetaMask visitante;
    class Front,Cognito,API acesso;
    class Tarefas,Fila,Worker,Modelo,DB execucao;
    class KMS,Seller,PayAI,Rede pagamento;
    linkStyle 8,9,10,11,12,13,15 stroke:#fb923c,stroke-width:2px;
```

As setas azuis mostram acesso e execução; as laranjas destacam compra,
assinatura e verificação financeira. O diagrama resume as chamadas do navegador
pelos proxies HTTPS do Amplify e as chamadas diretas do worker ao seller.

- **Acesso:** Cognito aceita somente contas convidadas. Sem access token válido,
  a API buyer responde **401 antes de invocar a Lambda de tarefas**. Cada usuário
  acessa somente suas tarefas e conversas. O seller é público para clientes x402:
  catálogos são gratuitos; dados pagos exigem pagamento válido, sem login Cognito.
- **Execução:** a Lambda registra o pedido e o teto no DynamoDB e envia a tarefa
  ao SQS. O worker executa o agente com Bedrock; a interface acompanha o resultado
  pela API. O modelo escolhe ferramentas, mas não pode aumentar o teto.
- **Pagamento do agente:** o backend valida rede, ativo, destinatário, preço e
  saldo disponível, reserva o valor e só então solicita a assinatura via role de
  pagamento e KMS. Confirma o gasto no DynamoDB após verificar a transferência.
  Na MetaMask, a assinatura depende da aprovação do visitante na própria carteira.

O backend é publicado manualmente por **CDK**; o frontend, por **CLI no Amplify**.
Workflows verificam e constroem o projeto, sem deploy automático.

| Caminho | O que você faz | Quem autoriza o pagamento |
|---|---|---|
| **Chat com o agente** | Informa o plano, as restrições e o teto em USDC de teste. O agente consulta os catálogos gratuitos e compra somente informações necessárias, se houver cobertura e limite disponível. | O backend valida a compra dentro do teto definido; a carteira do agente assina com KMS. |
| **Minha MetaMask** | Escolhe o serviço e os parâmetros, confere o preço e decide aprovar ou cancelar. Não usa o modelo de IA. | Você aprova cada autorização na sua MetaMask, usando o saldo da sua carteira. |

**Quando há cobrança?** Consultar os catálogos gratuitos ou apenas conferir uma
oferta não faz um pagamento. Para uma consulta paga, o fluxo é:

1. **Confira a oferta.** O seller responde **HTTP 402** com preço, rede, moeda e
   destinatário. Essa resposta apresenta as condições; ainda não é uma cobrança.
2. **Autorize o valor exato.** No chat, o backend valida os limites e reserva o
   valor antes da assinatura KMS. Na MetaMask, você confere e aprova a assinatura.
   Nos dois casos, rede, USDC, destinatário, preço e saldo são verificados.
3. **Receba a consulta confirmada.** O facilitador **PayAI** verifica a autorização
   e submete a transferência na **Base Sepolia**. O comprador confere o recibo e
   só confirma o gasto após verificar a transferência esperada. O resultado e o
   comprovante ficam disponíveis na interface.

Se o pagamento ficar incerto, a compra **não é repetida automaticamente**. No
chat, a reserva permanece pendente; na MetaMask, o registro local é preservado
até a conferência na rede. A chave privada do agente permanece no KMS e a da
carteira pessoal permanece sob controle da MetaMask.

**São três valores diferentes:** o orçamento dos ingressos é em **reais**; as
consultas usam **USDC de teste**; executar o agente gera **custos AWS**, mesmo sem
comprar uma consulta. Programação, preços, vagas e trajetos são simulados;
**consultar não reserva ingressos**.

Os componentes técnicos, permissões e persistência estão no
[mapa da arquitetura](docs/arquitetura.md). O passo a passo da carteira própria
está no [guia MetaMask](docs/guias/metamask-local.md).

## Abrir a aplicação

Abra **https://main.dtj725jfv72oz.amplifyapp.com** e entre com a conta convidada.
Não é necessário Docker Compose para usar o site publicado. A atualização é
manual: veja o [guia Amplify Hosting](docs/guias/amplify.md).

Para executar a interface localmente, os requisitos são: **Git, Docker com
Compose 2 ou superior**, acesso à internet e uma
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
fluxo opcional no site publicado ou em localhost, protegido pelo mesmo login
Cognito, com carteira
própria e o mesmo seller AWS. Agenda e bilheteria aparecem organizadas por local;
trajetos destacam duração e chegada. Histórico, comprovantes e JSON ficam
recolhidos. A tela permite conferir uma pendência na rede mesmo sem informar
o hash, preservando o registro antes de remover um bloqueio comprovadamente
resolvido. Essa conferência não envia outro pagamento.

Para atualizar a interface local, use `docker compose up -d --build frontend`.
Para publicar uma nova versão no Amplify, use `bash scripts/publicar_frontend.sh`
com o Node de `.nvmrc` e a sessão AWS ativa. Esse comando executa os checks do
frontend e inicia a publicação manual; acompanhe o job conforme o
[guia Amplify](docs/guias/amplify.md). Alterações no frontend não exigem
republicar o backend.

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
| KPI e viabilidade econômica | [Rodada final: 7/20 versus 20/20](docs/analises/kpi.md); [simulação Mainnet atualizada](docs/analises/viabilidade-2026-12-16.md), com seller, buyer e Amplify separados. |

As execuções vêm de rodadas identificadas. Falhas e reservas incertas foram
preservadas; as capturas recuperam tarefas existentes, sem refazer as compras.
Veja a [revisão de entrega e seus limites](docs/guias/entrega.md).

<!-- inicio-kpi-20-casos -->

## KPI final — 20 pedidos na AWS

| Indicador | Resultado |
|---|---:|
| Baseline: escolher pela agenda | 7/20 — 35% |
| Agente: decisões corretas | 20/20 — 100% |
| Melhora | +65 pontos percentuais |
| Interrupções nesta rodada | 0 |
| Gasto confirmado nesta rodada | 0,90 USDC de teste |
| Reserva pendente nesta rodada | 0,00 USDC de teste |

Decisão correta significa recomendar uma sessão com vagas, preço final
e chegada viáveis, ou recusar corretamente quando nenhuma atende.
Recusa correta não significa passeio realizado.

A baseline escolhe a primeira sessão após a saída que cabe pelo preço
de referência, sem conferir vagas, preço final ou deslocamento.
Os mesmos 20 pedidos foram executados pelo agente na AWS.

Esta rodada final de 18/12/2026 ocorreu após correções e novas execuções
durante o desenvolvimento. Os casos também orientaram os ajustes:
não são uma amostra independente de avaliação.
Os 100% descrevem somente estes 20 casos simulados, sem garantia em produção.

As rodadas anteriores e suas falhas permanecem preservadas.
Reserva zero nesta rodada não significa reconciliação de reservas antigas.
O gasto não inclui AWS nem outras rodadas.

Metodologia e evidências · Rodada final

<!-- fim-kpi-20-casos -->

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
