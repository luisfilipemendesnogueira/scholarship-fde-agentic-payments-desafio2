# Primeira compra x402 na Base Sepolia

## Ambiente

- Seller FastAPI executado localmente.
- Buyer executado por CLI, sem agente de IA.
- Protocolo x402 v2, esquema exact.
- Rede: Base Sepolia, eip155:84532.
- Custódia: chave AWS KMS ECC_SECG_P256K1, SIGN_VERIFY.
- Assinatura realizada pela role de pagamento.
- Dados de atrações e sessões simulados.

## Pedido

GET /agenda/cotacoes?data=2026-12-14

O teto foi configurado antes da execução pelo argumento --teto.
O comando não recebe autorização de gasto por chat.

## Cenários executados

| Teto em USDC de teste | Resultado | Gasto |
|---|---|---|
| 0 | Compras desativadas | 0 |
| 0.005 | Compra bloqueada antes da assinatura | 0 |
| 0.05 | Compra confirmada | 0.01 |

Comandos:

uv run --locked python -m buyer.primeira_compra --data 2026-12-14 --teto 0
uv run --locked python -m buyer.primeira_compra --data 2026-12-14 --teto 0.005
uv run --locked python -m buyer.primeira_compra --data 2026-12-14 --teto 0.05

## Compra confirmada

- Resposta inicial: HTTP 402.
- Resposta após pagamento: HTTP 200.
- Gasto confirmado: 0.01 USDC de teste.
- Orçamento restante: 0.04 USDC de teste.
- Reservas pendentes: zero.

Transação:
https://base-sepolia.blockscout.com/tx/0xf865ca4660afdbb7fdd10f3184313d9c63359ce0b222641e2c2fb4807512ae9b

O buyer verificou no recibo da blockchain o evento de transferência
do USDC, incluindo origem, destinatário e valor.

## Dado entregue

Agenda simulada do Centro Cultural Usiminas em 2026-12-14:

- Espetáculo infantil às 14h30.
- Espetáculo infantil às 16h30.
- Duração de cada sessão: 90 minutos.
- Preço de referência: R$ 30 por pessoa.

A agenda não confirma disponibilidade atual de vagas.

## Validação e limites

Ruff, mypy e 30 testes passaram.

O orçamento desta versão é mantido em memória por execução da CLI.
Persistência, coordenação entre tarefas e integração com o agente
serão implementadas nas etapas seguintes.

Os tokens utilizados são de teste. Os custos AWS são separados
do gasto com consultas em USDC.
