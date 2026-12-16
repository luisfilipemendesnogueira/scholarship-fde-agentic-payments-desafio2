# Diagnóstico da liquidação em 16/12/2026

O pedido `ac0cc4ca-3d75-4b7e-b3e9-9a9cc4769667` foi interrompido às
17:43:46 UTC. A leitura do DynamoDB confirmou teto de 20.000 unidades, gasto
confirmado zero e reserva de 20.000 unidades. O log do worker às 17:43:44 UTC
registrou `servico=mobilidade http=402 fase=liquidacao
codigo=invalid_exact_evm_transaction_failed`. O pedido e a reserva não foram
alterados nem reenviados.

## Testes reais pelo CLI

Não foi necessário login Cognito: o cliente usou a role de pagamento existente
e assinatura KMS. Os testes não chamaram Bedrock. As duas execuções verificaram
chain ID, saldo, oferta e orçamento; reservaram antes da assinatura e simularam
`transferWithAuthorization` por `eth_call` antes da requisição paga. Assinaturas
e credenciais ficaram somente em memória. Os JSON contêm apenas os campos
públicos da autorização e os resultados sanitizados.

| Teste distinto | Seller / facilitador | Resultado |
|---|---|---|
| USIPA → Parque Ipanema, bicicleta, 21/12 às 14h | AWS / x402.org | [HTTP 402 na liquidação](2026-12-16-cli-mobilidade-01.json), sem hash retornado; 0,02 USDC de teste reservados localmente e gasto confirmado zero. |
| Agenda de 22/12 | Aplicação seller local / PayAI | [HTTP 200](2026-12-16-cli-agenda-payai-01.json), transferência de 0,01 USDC de teste verificada no recibo; reserva zero. |

Transação confirmada:
[0x389a3769…1ad7c14](https://base-sepolia.blockscout.com/tx/0x389a3769aa3d55458ba6b8fcb84ca9d78f17c2ccf95b2a2d093cd198b1ad7c14).

O teste com PayAI injetou `HTTPFacilitatorClient` em `seller.app.criar_app` e
executou a aplicação com `fastapi.testclient.TestClient`. O cliente chamou
`buyer.pagamentos.compra.comprar_recurso`, com orçamento de 10.000 unidades,
serviço `AGENDA` e `buyer.primeira_compra.confirmar_transferencia` para conferir
o recibo real. O teste com x402.org usou a mesma função de compra, o seller AWS
e o serviço `MOBILIDADE`, com teto de 20.000 unidades. Cada autorização foi
enviada uma única vez. Os roteiros exploratórios ficaram em `/tmp`; estes JSON
preservam os resultados, mas não constituem um executor reproduzível da bateria.

## Conclusão e limites

A simulação aceita e a compra confirmada com outro facilitador sustentam trocar
o facilitador do seller, preservando o protocolo x402 e as validações financeiras.
Não comprovam a causa interna do erro no x402.org. Sua mensagem foi classificada
como contendo referência a revert; o texto livre não foi gravado, para evitar
persistir dados sensíveis do provedor.

O teste PayAI foi feito com seller local; por si só não valida uma publicação
AWS. A troca exige empacotamento, synth e deploy manual. Não há fallback ou
reenvio automático. A reserva adicional de 0,02 do teste CLI está preservada no
JSON, fora do DynamoDB, e também exige revisão. Não foi liberada reserva nem
reclassificada falha histórica como sucesso.
