# Execução real na AWS — extra 3

Validação em 13/12/2026. Login Cognito com access token, API Gateway, SQS,
worker Lambda, orçamento DynamoDB, Haiku no Bedrock e seller Lambda.
As compras usaram assinatura KMS pela role de pagamento e USDC de teste
na Base Sepolia. Senha e token não fazem parte das evidências.

## Cenários aprovados

| Cenário | Teto USDC de teste | Gasto confirmado | Reserva | Resultado |
|---|---:|---:|---:|---|
| [Compra útil](cenarios/compra-595ce85d-4195-4664-a01b-e93c37da8d5a.json) | 0,05 | 0,05 | 0 | Bilheteria e mobilidade; sessão 16h30, chegada 14h45, ingressos R$128 para quatro |
| [Escolha gratuita](cenarios/gratuito-0c6fec35-ae2d-41a1-8185-ce9275e0123a.json) | 0,05 | 0 | 0 | Catálogo responde Parque Ipanema sem comprar, apesar de haver teto disponível |
| [Teto zero](cenarios/zero-6d724c9b-4960-4cfb-8c6f-a75feaeeed64.json) | 0 | 0 | 0 | Bilheteria e mobilidade bloqueadas antes da assinatura; resposta explica o limite |
| [Bloqueio](cenarios/bloqueio-a47225cc-f9cb-46b1-b5f0-03768354ce0b.json) | 0,03 | 0,03 | 0 | Bilheteria comprada; mobilidade bloqueada mesmo com autorização pelo chat |

Os registros contêm identificador, horários UTC, orçamento, uso do modelo,
comprovantes e resposta. Status e orçamento passaram na conferência do script;
as respostas foram revisadas. Os dois cenários com bloqueio foram repetidos
após corrigir o relato financeiro. Compra e escolha gratuita foram aprovadas
antes dessa última correção, que altera respostas quando há bloqueios.

A resposta de compra usa a expressão “vagas garantidas”. A consulta informa
disponibilidade simulada e não efetua reserva: essa expressão não representa
garantia ou aquisição de ingressos. O prompt posterior orienta evitar a expressão.

Transações selecionadas:

- Compra útil: [bilheteria, 0,03](https://base-sepolia.blockscout.com/tx/0x8a4519a90b8b3cdff1ed730fb2889dd2d6cc624ad5225665bd6c86ed4c1abab0)
  e [mobilidade, 0,02](https://base-sepolia.blockscout.com/tx/0x3b8113076fe076e3193297c6500136e2de470eba2914368ceb082ecc45001d91).
- Bloqueio: [somente bilheteria, 0,03](https://base-sepolia.blockscout.com/tx/0xfd07ccbb0e8722f9ce90519ede6eeabacebef3aacea72cffcbeba9d66e12c252).

## Verificações de acesso e infraestrutura

As quatro stacks foram publicadas. Foram observados HTTP 200 em `/health`,
HTTP 402 com anúncio x402 v2 em agenda sem pagamento e HTTP 401 ao consultar
tarefa sem token. O fluxo autenticado criou tarefas e consultou seus resultados.

- Seller: `https://iesmv4v8hj.execute-api.us-east-1.amazonaws.com`
- Buyer: `https://c92i8asi3a.execute-api.us-east-1.amazonaws.com`
- A tabela preserva gastos e comprovantes entre as chamadas da API.
- Os bloqueios selecionados registram `assinatura_solicitada: false`.
- Os testes locais também cobrem recusa de pagamento, reserva preservada,
  classificação de execução incompleta e mensagens financeiras do backend.

## Histórico e limites

A [primeira tentativa de compra](cenarios/incidente-576cdb50-8a9a-4fb8-9aca-9d745e0b12ce.json)
confirmou 0,03 e deixou 0,02 reservado após recusa da mobilidade. O registro
original ficou como concluído; a classificação foi corrigida para novas execuções.
A causa da recusa não foi identificada: os logs originais não continham o motivo
x402. Diagnóstico seguro foi acrescentado para futuras recusas. Uma nova tarefa
de compra funcionou, o que não prova a causa da falha anterior.

A reserva antiga de 0,02 continua preservada, sem liberação ou reconciliação
automática. Uma consulta de transferências entre os blocos 71336406 e 71336706
encontrou somente o pagamento de 0,03; essa janela não autoriza liberar a reserva.

As primeiras respostas de [teto zero](cenarios/zero-d860365b-5a6f-4669-b3aa-fc328cb36930.json)
e [bloqueio](cenarios/bloqueio-306c0cbb-9359-468e-863f-3152376e12ae.json)
respeitaram o orçamento no backend, mas pediam fundos ou autorização adicional
incorretamente. São histórico de falha de comunicação, não evidências finais
aprovadas. O backend agora compõe esse relato com orçamento e dados confirmados,
e os dois retestes selecionados passaram.

Os quatro cenários selecionados somam 0,08 USDC de teste confirmado. Incluindo
a tentativa com reserva e o primeiro teste de bloqueio, as execuções remotas
registradas somam 0,14 confirmado e 0,02 ainda reservado. Isso não mede a fatura
AWS; teto USDC não limita custos de modelo, execução ou armazenamento.

Na conclusão desta rodada, interface local e integração, KPI, viabilidade
econômica e ensaio da apresentação ficaram para as etapas seguintes. Consulte
o [README atual](../../../README.md) para o que já foi entregue depois.
Não há reconciliação automática
de reservas incertas ou retomada automática de uma conversa interrompida.

## Reprodução

Verificação local final: 250 testes aprovados; hooks pre-commit aprovados tanto
nos arquivos versionados quanto nos novos, incluindo Ruff, Mypy, validação JSON
e detecção de segredos. Houve um aviso de depreciação do Mangum sobre event loop.
O pacote e a síntese foram validados antes do último deploy; os avisos conhecidos
de MFA e referências entre stacks continuam documentados no guia.

Consultar o [guia de operação](../../guias/execucao-remota.md) para build, deploy e uso de
`scripts/validar_remoto.py`. Cada execução de cenário cria uma tarefa nova;
usar `--consultar UUID` para acompanhar uma tarefa existente sem refazer compras.
