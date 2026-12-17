# Viabilidade econômica atualizada — 16/12/2026

## O que está sendo vendido

O seller vende uma consulta de **bilheteria por 0,03 USDC**, não um ingresso.
Esta simulação considera esse único endpoint na **Base Mainnet**, com **100 e
10.000 vendas mensais**. Região AWS: **us-east-1, N. Virginia**. Valores em USD,
assumindo 1 USDC de Mainnet = US$1, antes de tributos e mão de obra.

A demo continua na **Base Sepolia**, com USDC de teste e facilitador PayAI.
O cenário comercial assume **CDP**, conforme o exercício: migrar de facilitador
é uma hipótese desta conta, não uma mudança publicada na aplicação. Os tokens
de teste gastos na bateria não são receita real.

## Premissas e fontes

Tarifas consultadas em 16/12/2026; hipóteses de uso não são uma fatura AWS.
Não se descontam créditos promocionais ou franquias AWS.

| Componente | Valor usado | Natureza e fonte |
|---|---:|---|
| Venda de bilheteria | 0,03 USDC | Preço fixo do endpoint do projeto. |
| Liquidação CDP | Primeiras 1.000/mês grátis; US$0,001 por excedente | [CDP](https://docs.cdp.coinbase.com/x402/seller/facilitator). Franquia compartilhada disponível para este endpoint. |
| Lambda x86_64 | US$0,20/milhão de chamadas; US$0,0000166667/GB-s | [Lambda](https://aws.amazon.com/lambda/pricing/), referência N. Virginia. |
| HTTP API e saída | US$1/milhão de chamadas; US$0,09/GB de saída | [API Gateway](https://aws.amazon.com/api-gateway/pricing/). |
| KMS ECC | US$1/chave/mês; US$0,15/10.000 operações | [KMS](https://aws.amazon.com/kms/pricing/), exemplo de assinatura ECC. |
| Haiku 4.5, Standard Geo Cross Region | US$1,10/milhão de tokens de entrada; US$5,50/milhão de saída | [Tabela Anthropic para Bedrock, p. 8](https://assets.claude.com/5633dc848caa431115468f31c7085d695bbfb9cc.pdf#page=8), vigente em 22/10/2026. |
| Amplify Hosting | US$0,023/GB armazenado/mês; US$0,15/GB servido | [Amplify Hosting](https://aws.amazon.com/amplify/amplifyhosting/), modalidade usada pelo app estático, sem franquia. |
| Aquisição dos dados | US$3/mês + US$0,002 por venda | Hipótese, sem cotação de fornecedor real. |

Não somar gás à tarifa CDP no cenário hospedado: o serviço submete a liquidação.
Liquidação própria exigiria outro modelo, com taxas L2, publicação na L1 e operação
do relayer; veja a [composição das taxas da Base](https://docs.base.org/specifications/transactions/network-fees).

## Seller: receita, custo e equilíbrio

Hipóteses operacionais por venda bem-sucedida:

- Duas requisições: resposta HTTP 402 e entrega após pagamento. Apenas uma
  liquidação, não duas.
- Seller com 0,5 GB, um segundo por requisição e 10 KiB de saída total.
- Custos fixos mensais: dados US$3 + chave KMS US$1 + provisão AWS complementar
  US$1 = **US$5**. Essa provisão não é uma tarifa garantida para logs e artefatos.
- Receber USDC não exige assinatura KMS do seller em cada venda.

```text
Receita = N × 0,03
AWS variável = N × 0,000019925006884765625
Liquidação = max(0, N − 1.000) × 0,001
Custo seller = 5 + N × 0,002 + AWS variável + Liquidação
Resultado parcial = Receita − Custo seller
Preço de equilíbrio = Custo seller / N
```

| Seller, USD | 100 vendas/mês | 10.000 vendas/mês |
|---|---:|---:|
| Receita | 3,00 | 300,00 |
| Custos fixos | 5,00 | 5,00 |
| Dados variáveis | 0,20 | 20,00 |
| Lambda + API + saída | 0,001993 | 0,199250 |
| Liquidação CDP | 0,00 | 9,00 |
| **Custo total** | **5,201993** | **34,199250** |
| **Resultado operacional parcial** | **−2,201993** | **265,800750** |
| **Preço de equilíbrio por consulta** | **0,052019925** | **0,003419925** |

A 0,03 por consulta, o seller não cobre esses custos com 100 vendas. Com 10.000,
a margem operacional parcial é cerca de **88,6%**. Não é lucro líquido: salários,
suporte, desenvolvimento, tributos e aquisição de clientes não foram incluídos.
Mantidas as hipóteses e a franquia, o primeiro volume inteiro que cobre os custos
é **179 vendas/mês**; isso não comprova demanda.

Os valores do seller coincidem com a análise anterior porque preços e hipóteses
foram mantidos após a revisão das fontes. Não se alteram premissas apenas para
produzir outro resultado.

## Buyer: custo separado e hospedagem incluída

Perfil comercial: **um pedido com uma consulta de bilheteria**, como o caso 03
da nova bateria. A tarefa `dec29dd8-d19f-46bc-a4f6-ebc96348199a` registrou
**11.487 tokens de entrada, 495 de saída e 0,03 USDC de teste confirmado**.
Não havia reserva pendente. Seu arquivo e hash estão no cálculo detalhado.

Foi escolhido o primeiro caso do plano que concluiu somente uma bilheteria;
não é a média da bateria, nem representa pedidos com bilheteria e mobilidade.
Os **16,995771 segundos** observados são duração fim a fim da tarefa, não tempo
faturado de Lambda. Para o worker, permanece a hipótese de 0,5 GB por 15 segundos.

Outras hipóteses: uma `GetPublicKey` e uma `Sign` por compra; uma chave KMS;
US$1/mês + US$0,001/pedido de provisão para API de tarefas, polling, SQS,
DynamoDB, Cognito, RPC e logs. Assume-se um usuário recorrente, não 10.000 MAUs.
Carteira já abastecida; sem taxa CDP ou gás de assinatura repassado ao buyer.

Para o **Amplify Hosting**, supõe-se 0,1 GB de artefatos retidos e 2 MiB servidos
por pedido, somando site e proxies. A conversão usa 1 GB = 1.024³ bytes, conforme
a convenção adotada no cálculo. São hipóteses editáveis, sem medição de tráfego.
Build local e upload manual: zero minutos de build remoto. Sem SSR e sem WAF.
Não confundir esta modalidade com os planos do novo Amplify apresentados em
outra página de preços. A hospedagem é atribuída ao buyer, sem duplicá-la no seller.

```text
Inferência/pedido = (11.487 × 1,10 + 495 × 5,50) / 1.000.000
                  = US$0,0153582
Amplify/mês = 0,1 × 0,023 + N × (2 / 1.024) × 0,15
Custo buyer = N × (0,03 + 0,0153582 + 0,000030 + 0,00012520025 + 0,001)
              + 1 KMS fixo + 1 provisão AWS fixa + Amplify
```

| Buyer, USD | 100 pedidos/mês | 10.000 pedidos/mês |
|---|---:|---:|
| Consultas ao seller | 3,00 | 300,00 |
| Inferência | 1,535820 | 153,582000 |
| Operações KMS | 0,003000 | 0,300000 |
| Worker | 0,012520 | 1,252003 |
| Plataforma variável, hipótese | 0,10 | 10,00 |
| Chave KMS + provisão AWS fixa | 2,00 | 2,00 |
| Amplify Hosting | 0,031597 | 2,931988 |
| **Custo total** | **6,682937** | **470,065990** |
| **Custo médio por pedido** | **0,066829369** | **0,047006599** |

Em 10.000 pedidos deste perfil, o custo estimado é **4,70 centavos de dólar por
pedido**. Não foi definido o preço de venda do serviço do buyer nem medido o
benefício monetário de uma decisão correta; portanto, não se calcula lucro ou
ROI do buyer. Receita do seller e custo de consultas do buyer são a mesma
transferência entre as partes; não representam receita externa duplicada.

## Sensibilidade e riscos observados

| Dados por consulta, hipótese | Resultado seller em 10.000 vendas, USD |
|---|---:|
| 0,002 | 265,800750 |
| 0,010 | 185,800750 |
| 0,030 | −14,199250 |

Se a franquia CDP já tiver sido usada por outros endpoints, o custo aumenta
US$0,10 com 100 vendas e US$1 com 10.000. A bateria inclui falha de execução
com reserva pendente; ela permanece no KPI. As tabelas mensais assumem vendas
bem-sucedidas e não transformam uma amostra pequena em previsão de falhas.
Interrupções podem gerar inferência e assinatura sem receita. Custos de
reconciliação, falhas e atendimento precisam ser medidos antes de um piloto.

## Reprodução

[Parâmetros](parametros-viabilidade-2026-12-16.json),
[cálculo detalhado](../evidencias/economia/2026-12-16-nova-analise/calculos.json) e
[resumo](../evidencias/economia/2026-12-16-nova-analise/resumo.txt).
A [análise anterior](viabilidade-economica.md) e seus arquivos são preservados.

```bash
uv run --locked python scripts/calcular_viabilidade.py \
  --parametros docs/analises/parametros-viabilidade-2026-12-16.json
```

Para registrar outra revisão, acrescente `--salvar --saida CAMINHO_NOVO`.
Não sobrescreva os JSON históricos. O comando é local e não compra dados,
não usa o modelo, não faz deploy e não transaciona na Mainnet.
