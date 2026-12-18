# Comparação do KPI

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

## Evidências e reprodução

[Plano registrado](../evidencias/kpi/20261218-181938-recibo-corrigido/metadados/plano.json) ·
[Consolidado](../evidencias/kpi/20261218-181938-recibo-corrigido/consolidado.json) ·
[Avaliação por caso](../evidencias/kpi/20261218-181938-recibo-corrigido/avaliacao-manual.json)

A revisão semântica assistida comparou as respostas e consultas confirmadas
aos critérios de cada caso. Cada avaliação está vinculada ao SHA-256 do
registro local; o acerto não foi deduzido apenas do status concluído.

Nos casos 03, 04, 10 e 18, vagas ou preço dispensaram mobilidade.
No caso 20, a ausência de programação permitiu encerrar sem comprar trajeto.

Recalcular o arquivo derivado consolidado, sem compras ou inferências:

```bash
uv run --locked python -m scripts.rodada_kpi --consolidar --plano docs/evidencias/kpi/20261218-181938-recibo-corrigido/metadados/plano.json --pasta docs/evidencias/kpi/20261218-181938-recibo-corrigido

## Correções e histórico

Antes desta rodada foram publicados ajustes de origem/destino,
necessidade de mobilidade, programação vazia e diagnóstico de pagamentos.
O buyer também passou a fazer até quatro leituras do mesmo recibo quando
o RPC retorna TransactionNotFound, sem repetir assinatura ou pagamento.
A transferência esperada continua sendo validada antes da confirmação.

A análise anterior preserva os
resultados históricos. As rodadas intermediárias continuam em suas pastas.

A simulação econômica mantém suas hipóteses
e perfil próprios. O gasto desta bateria não é receita real nem uma
medição do custo médio de produção.
