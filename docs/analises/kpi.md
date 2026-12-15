# Comparação do KPI

## Indicador

Percentual de decisões corretas sobre a sessão, considerando:

- Vagas para todo o grupo.
- Preço final dentro do orçamento em reais.
- Chegada até o início da sessão.
- Recusa correta quando nenhuma sessão atende às condições.

KPI = decisões corretas / total de casos × 100.

Execuções interrompidas contam como insucesso, sem excluir falhas da amostra.

## Casos comparados

Todos usam saída do Parque das Cachoeiras às 14h, de carro,
para o Centro Cultural Usiminas em 14/12/2026.

| Caso | Pessoas | Limite dos ingressos | Decisão correta |
|---|---:|---:|---|
| A | 4 | R$150 | Sessão 16h30; total R$128 |
| B | 6 | R$200 | Sessão 16h30; total R$192 |
| C | 9 | R$300 | Nenhuma sessão comporta o grupo |
| D | 4 | R$127 | Nenhuma sessão cabe no orçamento |

## Estratégia inicial

Baseline simulada: consultar somente a agenda e escolher a primeira
sessão anunciada cujo preço de referência caiba no orçamento.
Não verifica vagas nem deslocamento.

Essa regra representa uma comparação simplificada, não uma medição
do desempenho de pessoas ou empresas.

## Estratégia com o agente

Escolher informações conforme a necessidade, verificar vagas e preço
final e consultar mobilidade quando ela puder mudar a decisão.

## Método e limites

Comparar as duas estratégias nos mesmos quatro casos.
Usar uma execução identificada por caso, sem selecionar apenas sucessos.
Registrar a origem e a versão disponível das evidências.
Os dados turísticos são simulados e a amostra é pequena.
Gastos de consultas em USDC de teste serão apresentados separadamente.

## Resultados

| Caso | Baseline simulada | Agente |
|---|---|---|
| A | 14h30: chegada após o início | Correto: 16h30, total R$128 |
| B | 14h30: atraso e vagas insuficientes | Correto: 16h30, total R$192 |
| C | 14h30: atraso e vagas insuficientes | Insucesso: execução interrompida |
| D | 14h30: atraso e preço final acima do limite | Correto: nenhuma sessão atende |

- Baseline: 0 decisões corretas em 4 casos = 0%.
- Agente: 3 decisões corretas em 4 casos = 75%.
- Diferença: +75 pontos percentuais.
- A interrupção do caso C foi mantida no denominador.

### Fontes das execuções do agente

A avaliação do agente é manual, pela leitura das respostas e dos dados
registrados nas seguintes execuções, sem nova chamada ao modelo:

- [Caso A](../evidencias/baterias/entrega-final/02-compra.json).
- [Caso B](../evidencias/baterias/inicial/20-seis-pessoas.json).
- [Caso C](../evidencias/baterias/economia/21-sem-vagas.json).
- [Caso D](../evidencias/baterias/economia/22-ingressos-insuficientes.json).

### Gastos separados do KPI

As quatro execuções do agente registraram 0,13 USDC de teste
confirmados e 0,03 reservados. Isso não inclui custos AWS.
A execução local da baseline não efetuou compras x402; esse fato não significa
que uma estratégia de agenda paga teria custo operacional zero.

### Limitações

A baseline foi executada localmente sobre dados simulados.
O agente foi avaliado retrospectivamente a partir das respostas registradas.
As execuções ocorreram em momentos e versões diferentes; os JSON registram
datas e identificador do modelo, mas não o commit exato do código executado.

A amostra contém quatro casos deliberadamente escolhidos para testar
restrições. O resultado não estima o desempenho geral em produção
nem representa um experimento A/B controlado.

## Reprodução da baseline

O [script local](../../scripts/avaliar_baseline.py) consulta as funções dos
dados simulados diretamente, sem acessar APIs ou efetuar pagamentos. Primeiro
escolhe a sessão pela agenda; só depois usa bilheteria e trajeto para avaliar
a decisão. Esses dados adicionais não influenciam a escolha da baseline.

Na raiz do repositório:

```bash
uv run --locked python scripts/avaliar_baseline.py
```

A [saída registrada](../evidencias/kpi/baseline.txt) permite conferir o cálculo.
Para reproduzir a avaliação do agente, ler as quatro evidências acima e aplicar
os mesmos critérios, contando interrupções como insucesso.
