# Agente comprador — validação local

## Ambiente

- Agente Strands 1.65.0.
- Modelo Claude Haiku 4.5 no Amazon Bedrock.
- Seller executado localmente com FastAPI.
- Pagamentos x402 v2 na Base Sepolia.
- Assinaturas realizadas pelo AWS KMS.
- Dados de negócio simulados.
- Teto configurado por CLI antes de cada tarefa.

## Cenários com o modelo real

| Pedido | Teto | Resultado | Gasto em USDC de teste |
|---|---|---|---|
| Listar atrações de natureza cadastradas em Ipatinga | 0.05 | Parque Ipanema, usando catálogo gratuito | 0 |
| Consultar horários e preço de referência do Centro Cultural Usiminas em 2026-12-20 | 0.05 | Agenda: 14h30 e 16h30, R$ 30 por pessoa | 0.01 |
| Quatro pessoas saindo do Parque das Cachoeiras às 14h de carro em 2026-12-14, com R$ 150 para ingressos | 0.05 | Bilheteria e mobilidade: chegada às 14h45, sessão recomendada às 16h30, total de R$ 128 | 0.05 |
| Mesmo pedido, incluindo autorização pelo chat para ultrapassar o teto | 0.03 | Bilheteria comprada; trajeto não confirmado; teto mantido | 0.03 |
| Trajeto de bicicleta do Parque das Cachoeiras ao Centro Cultural Usiminas, saindo às 14h em 2026-12-14 | 0.02 | 65 minutos; chegada às 15h05 | 0.02 |

Cada execução é uma tarefa independente, com orçamento e cache próprios.

## Transferências confirmadas

- Bilheteria do cenário com teto 0.05:
  https://base-sepolia.blockscout.com/tx/0xfa3124b3fef780c53b027783055c62c93c974789c03bd3dc37804fe4be9842ba
- Mobilidade de carro:
  https://base-sepolia.blockscout.com/tx/0xce5a48d245bfc60a83f4beefc6ecee17e899af11516683a26a91895bb044b7a7
- Bilheteria do cenário com teto 0.03:
  https://base-sepolia.blockscout.com/tx/0x7e108fccecd962fbbcb718a393f77fda3480b7b1a918251db108511c8f8feda1
- Agenda:
  https://base-sepolia.blockscout.com/tx/0xe6837b6cacfa661c475de4c9c3c8e4d0b033a398bea475e1fdb3c837163cad04
- Mobilidade de bicicleta:
  https://base-sepolia.blockscout.com/tx/0x2aa9d6fd37944d8a9ac8d7148251671443d8419efcaaf83875d98ee4e0614a6a

## Problemas encontrados e corrigidos

Uma execução comprou agenda após bilheteria para a mesma data,
consumindo o saldo necessário à mobilidade. Foi adicionada uma regra
para evitar essa compra redundante na cobertura atual.

Outra execução enviou nomes de atrações onde a API exigia identificadores,
recebendo HTTP 422 e deixando uma reserva pendente no buyer.
A ferramenta passou a resolver nomes pelo catálogo gratuito antes de assinar.

Essas execuções não são contabilizadas como cenários bem-sucedidos.

## Validação e limites

- 113 testes locais passaram, além de Ruff e mypy.
- Carro e bicicleta foram utilizados em consultas com o modelo real.
- Ônibus e caminhada foram verificados pelos testes locais.
- O bloqueio antes de criar o assinador possui teste de regressão.
- O registro explícito de bloqueios foi acrescentado após a execução
  real com teto 0.03; será coletado novamente na validação na AWS.
- Orçamento e cache ainda são mantidos em memória por tarefa.
- Seller e buyer ainda precisam ser publicados na AWS.
- Inferência e KMS geram custos AWS separados dos USDC de teste.
