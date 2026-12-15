# Viabilidade econômica — bilheteria na Base Mainnet

Referência: **14/12/2026**. Região AWS: **us-east-1, N. Virginia**.
Valores em **USD**, antes de tributos e mão de obra.

Esta é uma simulação comercial de **um endpoint**, `GET /bilheteria/cotacoes`,
na Base Mainnet (`eip155:8453`), ao preço de **0,03 USDC por consulta**.
Compara **100 e 10.000 vendas mensais** e separa seller de buyer.
Assume 1 USDC de Mainnet = US$1; não faz conversão de reais para dólares.

A aplicação e todas as compras registradas continuam na **Base Sepolia**.
USDC de teste não representa receita real ou dólares recebidos. Não foram
feitas transações na Mainnet, novas inferências ou alterações no deploy
para produzir esta análise.

## O que foi observado e o que foi estimado

| Natureza | Entrada | Origem |
|---|---|---|
| Medido na execução | 13.450 tokens de entrada e 751 de saída | [Caso D, uma bilheteria confirmada](../evidencias/baterias/economia/22-ingressos-insuficientes.json). |
| Medido na execução | 7,764286 segundos entre criação e atualização final da tarefa | Mesma evidência; não é duração faturada da Lambda. |
| Medido na execução | 0,03 USDC de teste confirmado, reserva zero | Mesma evidência; não é receita em dólares. |
| Observado no código | Seller e worker configurados com 512 MB e arquitetura x86_64 | [Stack de execução](../../infra/stacks/execucao.py). |
| Observado no código | Uma leitura da chave pública e uma assinatura KMS por compra | [Assinador](../../buyer/pagamentos/assinatura.py). |
| Preço publicado | Tarifas de CDP, Lambda, HTTP API, transferência, KMS e Bedrock | Fontes oficiais relacionadas ao final. |
| Hipótese de volume | 100 ou 10.000 consultas vendidas por mês | Não é demanda medida ou previsão de clientes. |
| Hipótese de uso | Seller: duas execuções de 1 segundo por venda; buyer: um worker de 15 segundos por pedido | Parâmetros de planejamento, sem medição de duração faturada. |
| Hipótese de dados e infraestrutura | Licença, custo variável dos dados e provisões complementares | Não há cotação ou contrato de fornecedor para esses valores. |

A referência do buyer é **uma tarefa**, com somente bilheteria. A média de toda
a aplicação não foi medida por esse caso. Os limites dessa amostra e do KPI
estão explicitados em [Comparação do KPI](kpi.md).

## Tarifas de referência

| Serviço | Tarifa usada | Fonte |
|---|---|---|
| CDP Facilitator, EVM `exact` | 1.000 transações mensais gratuitas; US$0,001 por excedente | [Documentação CDP](https://docs.cdp.coinbase.com/x402/seller/facilitator). |
| Lambda x86_64 | US$0,20 por milhão de requisições; US$0,0000166667 por GB-segundo | [AWS Lambda](https://aws.amazon.com/lambda/pricing/). |
| API Gateway HTTP API | US$1 por milhão de requisições na faixa utilizada | [API Gateway](https://aws.amazon.com/api-gateway/pricing/). |
| Transferência de saída | US$0,09 por GB, sem descontar franquia | [Exemplo regional de transferência da AWS](https://aws.amazon.com/api-gateway/pricing/). |
| KMS | US$1 por chave/mês; US$0,15 por 10.000 operações assimétricas ECC | [KMS](https://aws.amazon.com/kms/pricing/) e [catálogo regional](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/awskms/current/us-east-1/index.json). |
| Haiku 4.5, Standard Geo Cross Region | US$1,10 por milhão de tokens de entrada e US$5,50 por milhão de saída | [Tabela da Anthropic para Bedrock, página 8](https://assets.claude.com/5633dc848caa431115468f31c7085d695bbfb9cc.pdf#page=8), vigente em 22/10/2026. |

O modelo observado é `us.anthropic.claude-haiku-4-5-20251001-v1:0`, pelo perfil
geográfico US, não pela modalidade Global mais barata. Os valores do catálogo
KMS consultado têm publicação de `2026-12-10T17:55:52Z`. As operações com chaves
assimétricas não usam a franquia de 20.000 requisições do KMS.

Não se descontam créditos promocionais ou franquias AWS nos componentes
precificados. A franquia do **CDP**, parte da tarifa do facilitador, é aplicada
explicitamente. O [arquivo de parâmetros](parametros-viabilidade.json) registra
as tarifas e URLs utilizadas, sem buscar preços automaticamente na reprodução.

## Liquidação e gás

O cenário comercial usa **CDP Facilitator autenticado**. Ele não é o
facilitador público `https://x402.org/facilitator` configurado na demo.
O CDP documenta suporte à Base Mainnet e um pagamento EVM `exact` aceito por
transação de liquidação. A verificação não é cobrada separadamente.
[Fonte CDP](https://docs.cdp.coinbase.com/x402/seller/facilitator).

A [Coinbase informa patrocínio de gás no facilitador](https://www.coinbase.com/developer-platform/discover/launches/x402facilitator-polygon).
Portanto, o modelo cobra a tarifa CDP, sem somar novamente gás em ETH.
Assume que a franquia de 1.000 está disponível para esse único endpoint/conta.
Se outros endpoints a consumirem, a conta muda, como mostra a sensibilidade.

Liquidação própria seria outro modelo: taxas L2, publicação de dados na L1 e
eventual taxa de operador, além da operação do relayer. Essas taxas variam e
não foram substituídas por uma suposta taxa fixa de gás.
[Fonte Base](https://docs.base.org/specifications/transactions/network-fees).

## Hipóteses do seller

- Uma venda bem-sucedida gera dois pedidos HTTP: anúncio 402 e resposta paga.
  Ambos geram execução/API; somente a liquidação é tratada como uma transação.
- Cada execução do seller usa 0,5 GB por 1 segundo em média. São hipóteses,
  inclusive no baixo volume em que partidas frias podem elevar a duração.
- Cada venda produz 10 KiB de saída total, com 1 GB = 1.024³ bytes no cálculo.
- Uma chave KMS de custódia do seller custa US$1/mês. Receber a transferência
  não exige uma assinatura dessa chave por venda neste modelo.
- Provisão AWS complementar: **US$1/mês**, para componentes não discriminados,
  como artefatos, logs, armazenamento seguro das credenciais CDP e tráfego auxiliar.
  É uma hipótese orçamentária, não uma tarifa publicada nem cobertura garantida.
- Dados: **US$3/mês mais US$0,002 por consulta**, hipótese de aquisição/licença.
  Os dados da demo são fictícios; não comprovam custo ou valor comercial de dados reais.
- O volume corresponde a vendas liquidadas com sucesso. Não inclui custo de
  novas tentativas após falhas, reembolsos, saques ou aquisição inicial de USDC.

Custos fixos considerados: **US$5/mês** = KMS 1 + AWS complementar 1 + dados 3.
Suporte, desenvolvimento, tributos, marketing, câmbio e distribuição comercial
não estão precificados. O resultado abaixo é operacional **parcial**, não lucro líquido.

### Fórmulas do seller

```text
P = 0,03 USD por venda
N = vendas mensais
c_AWS = 2 × (0,0000002 + 0,5 × 1 × 0,0000166667)
        + 2 × 0,000001 + (10 × 1024 / 1024³) × 0,09
c_AWS = 0,000019925006884765625 USD por venda

Receita = N × P
Liquidação = max(0, N − 1000) × 0,001
Custo = 5 + N × (0,002 + c_AWS) + Liquidação
Resultado = Receita − Custo
Preço de equilíbrio no volume N = Custo / N
```

### Resultado do seller

| Componente em USD | 100 vendas/mês | 10.000 vendas/mês |
|---|---:|---:|
| Receita | 3,00 | 300,00 |
| Liquidação CDP | 0,00 | 9,00 |
| Lambda + HTTP API + saída | 0,001993 | 0,199250 |
| AWS complementar fixa, hipótese | 1,00 | 1,00 |
| Custódia KMS fixa | 1,00 | 1,00 |
| Dados fixos, hipótese | 3,00 | 3,00 |
| Dados variáveis, hipótese | 0,20 | 20,00 |
| **Custo total** | **5,201993** | **34,199250** |
| **Resultado operacional parcial** | **−2,201993** | **265,800750** |
| **Preço de equilíbrio por consulta** | **0,052019925** | **0,003419925** |

Com a hipótese de paridade, o preço de equilíbrio tem o mesmo valor numérico
em USDC de Mainnet. A 0,03 por consulta, 100 vendas não cobrem os custos
considerados; 10.000 cobrem. Isso depende de efetivamente vender o volume e
dos custos assumidos, não demonstra a existência dessa demanda.

## Custos do buyer, separados

O perfil comercial usa **um pedido com uma consulta de bilheteria** por vez,
como o caso D. Portanto, N pedidos geram N vendas do endpoint analisado.
Um roteiro completo que também compra mobilidade tem outro custo; a tabela
não apresenta este perfil de uma consulta como custo de todos os pedidos.

Premissas adicionais:

- A inferência repete o perfil observado de 13.450 tokens de entrada e 751 de
  saída, sem cache. Isso é extrapolação de uma tarefa, não média de produção.
- Uma chamada `GetPublicKey` e uma `Sign` por compra, com chave ECC; duas
  operações assimétricas ao preço regional e uma chave KMS por mês.
- Um worker de 0,5 GB por **15 segundos faturados estimados**, além de uma
  requisição Lambda por pedido. Os 7,764286 segundos observados são apenas
  duração fim a fim da tarefa; não foram usados como medição de faturamento.
- Plataforma complementar: **US$1 fixo/mês mais US$0,001 por pedido**, hipótese
  para API de tarefas, polling, SQS, DynamoDB, Cognito, RPC e logs não detalhados.
  Assume um usuário ativo que repete os pedidos; não representa 10.000 usuários
  distintos. O polling ocioso da fila não é presumido gratuito.
- A carteira já está abastecida. Não há taxa de facilitador repassada ao buyer
  no cenário CDP escolhido, nem ETH pago pelo buyer para assinar a autorização.

### Fórmulas do buyer

```text
Inferência por pedido = (13450 × 1,10 + 751 × 5,50) / 1000000
                     = 0,0189255 USD
KMS variável por pedido = 2 × 0,000015 = 0,000030 USD
Worker por pedido = 0,5 × 15 × 0,0000166667 + 0,0000002
                  = 0,00012520025 USD

Custo buyer = N × (0,03 + 0,0189255 + 0,000030 + 0,00012520025 + 0,001)
              + 1 KMS fixo + 1 AWS complementar fixo
```

| Componente em USD | 100 pedidos/mês | 10.000 pedidos/mês |
|---|---:|---:|
| Consultas ao seller | 3,00 | 300,00 |
| Inferência | 1,892550 | 189,255000 |
| Operações KMS | 0,003000 | 0,300000 |
| Worker | 0,012520 | 1,252003 |
| Plataforma variável, hipótese | 0,10 | 10,00 |
| Chave KMS fixa | 1,00 | 1,00 |
| AWS complementar fixa, hipótese | 1,00 | 1,00 |
| **Custo total** | **7,008070** | **502,807002** |
| **Custo médio por pedido** | **0,070080700** | **0,050280700** |

Não foi definido quanto um cliente pagaria ao buyer, nem medido o benefício
monetário de uma decisão correta. Portanto, **não se conclui que o buyer é
lucrativo**. Seu preço ou benefício por pedido precisaria cobrir ao menos o custo
médio acima, além dos itens excluídos, para atingir equilíbrio.

No projeto, o mesmo operador controla buyer e seller. A receita do seller é
custo do buyer: uma transferência interna não cria receita externa para o
conjunto. As duas perspectivas não devem ser somadas como se fossem lucro
gerado para o mesmo dono.

## Sensibilidade e limites

Mantendo 10.000 vendas, preço 0,03 e as demais hipóteses:

| Custo dos dados por consulta, hipótese | Resultado seller em USD |
|---|---:|
| 0,002 | 265,800750 |
| 0,010 | 185,800750 |
| 0,030 | −14,199250 |

Se a franquia CDP já tiver sido consumida, o custo sobe US$0,10 no cenário
de 100 vendas e US$1 no de 10.000. Se cada requisição do seller demorar cinco
segundos em vez de um, o acréscimo em 10.000 vendas é US$0,666668, pelas mesmas tarifas.

Falhas de liquidação ocorreram na demo e não foram excluídas do KPI. Podem
consumir inferência, execução e assinaturas sem gerar venda. O modelo mensal
principal assume vendas bem-sucedidas e não estimou uma taxa de falha de
produção a partir dessa amostra pequena. Disponibilidade do facilitador e
reconciliação de reservas continuam relevantes para uma operação comercial.

Assim, a conclusão é condicional: há margem no seller no cenário de maior volume
**sob as hipóteses escolhidas**; não há validação de demanda, cotação de dados
reais ou demonstração de lucro do buyer. O KPI de 75% em quatro casos não foi
convertido em uma estimativa fictícia de retorno financeiro.

## Reprodução e evidências

- [Parâmetros editáveis](parametros-viabilidade.json): tarifas, fontes, região e hipóteses.
- [Calculadora local](../../scripts/calcular_viabilidade.py): aritmética Decimal, sem rede.
- [Cálculo detalhado](../evidencias/economia/calculos.json): entradas, hash da medição e componentes.
- [Resumo gerado](../evidencias/economia/resumo.txt).

```bash
uv run --locked python scripts/calcular_viabilidade.py
uv run --locked python scripts/calcular_viabilidade.py --salvar
uv run --locked pytest scripts/tests/test_viabilidade.py -q
```

O primeiro comando mostra a conta; `--salvar` atualiza os dois arquivos de
resultado localmente. Alterar hipóteses exige regenerar a saída e revisar esta
análise. As fontes devem ser reconferidas antes de usar o modelo em uma decisão
comercial futura. A margem de US$0,01 por pedido do executor de testes não é
medição de AWS e não foi tratada como fatura neste cálculo.
