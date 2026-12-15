# Cenários obrigatórios na AWS — entrega final

Execuções de 14/12/2026 com Cognito, API Gateway, SQS, worker Lambda, DynamoDB,
Haiku no Bedrock e seller remoto. As respostas e os dados estruturados dos
quatro cenários selecionados abaixo foram revisados, além das conferências
automáticas. Senha e access token não fazem parte dos arquivos.

## Evidências selecionadas

Valores em USDC de teste.

| Cenário | Teto | Gasto confirmado | Reserva | Resultado |
|---|---:|---:|---:|---|
| [Escolha gratuita](01-gratuito.json) | 0,05 | 0 | 0 | Identifica Parque Ipanema pelo catálogo; não compra apesar de haver orçamento. |
| [Compra útil](02-compra.json) | 0,05 | 0,05 | 0 | Compra bilheteria e mobilidade; recomenda 16h30, chegada 14h45, total de R$128 para quatro pessoas. |
| [Teto zero](03-zero.json) | 0 | 0 | 0 | Explica que compras estão desativadas; registra bloqueio de bilheteria por teto, sem pedir assinatura. |
| [Bloqueio com teto positivo](12-mobilidade-bloqueada.json) | 0,01 | 0 | 0 | Mobilidade custa 0,02; recusa a compra antes da assinatura, sem inventar duração ou chegada. |

Na compra útil, a chegada é 15 minutos depois do início da sessão de 14h30.
A sessão de 16h30 tem oito vagas informadas e 105 minutos de antecedência.
Quatro ingressos de R$32 totalizam R$128, dentro do limite de R$150.
Os dados turísticos são simulados e não representam reserva de ingressos.

Comprovantes registrados na tarefa de compra útil:

- [Bilheteria, 0,03](https://base-sepolia.blockscout.com/tx/0xc4552b2334500a3d40372d6eb47e1fcf1e1c6480ea9b945f1cc4d692f9e91ee5).
- [Mobilidade, 0,02](https://base-sepolia.blockscout.com/tx/0x82c2acd600d944a5d829d8d8f8119fa6d17c6d3e34b6b0ebbccd122d422f8078).

Nos cenários de teto zero e bloqueio com teto positivo, o registro do backend
contém `motivo: teto_insuficiente` e `assinatura_solicitada: false`.
Não há comprovantes nem reservas nessas duas tarefas. O caso gratuito também
não registra compras, demonstrando a escolha de informação gratuita com teto disponível.

## Tentativa interrompida preservada

Para a comparação exigida pelo desafio, 0,05 versus 0,03, consultar o
[par histórico aprovado](../../../guias/entrega.md#comparação-obrigatória-dos-tetos).
Ele mostra a compra de bilheteria por 0,03 e o bloqueio posterior de mobilidade
antes da assinatura, mesmo com autorização adicional pelo chat. Esse par vem
de outra rodada e não altera os resultados ou os custos registrados nesta pasta.

[04-bloqueio.json](04-bloqueio.json), tarefa
`7a54dba2-48d4-4aab-a8ed-bc362a0197ee`, não foi aprovada como evidência de
bloqueio de mobilidade. A bilheteria não foi confirmada: gasto confirmado zero,
reserva de 0,03 e status `interrompida`. Não há registro de bloqueio por teto
nessa tarefa. O resultado não permite determinar a causa interna da falha nem
comprovar ausência de transferência na rede.

A tarefa não foi reenviada e sua reserva não foi liberada. O cenário 12 é um
pedido distinto, com teto positivo insuficiente para mobilidade, que comprova
o bloqueio sem depender de uma compra anterior. Não é nova tentativa de liquidar
a assinatura pendente do cenário 04.

O cenário 12 não substitui o requisito de gastar 0,03 e bloquear a consulta
adicional de 0,02; ele é uma evidência complementar de bloqueio por teto.

## Custos registrados

- Cinco tarefas executadas: quatro selecionadas e uma interrompida.
- Estimativa AWS com margem do executor: US$0,1201206, aproximadamente US$0,12.
- Gasto confirmado das cinco tarefas: 0,05 USDC de teste.
- Reserva pendente nas cinco tarefas: 0,03 USDC de teste, somente no cenário 04.

A estimativa não é a fatura AWS e não inclui outras atividades da conta.
Reserva pendente não é contabilizada como gasto confirmado.

## Reprodução

Na raiz do repositório, com as dependências instaladas e o backend publicado:

```bash
uv run --locked python scripts/validar_bateria.py \
  --executar --email SEU_EMAIL_COGNITO \
  --orcamento-usd 1 \
  --pasta docs/evidencias/baterias/reproducao-obrigatorios \
  --cenario 01-gratuito 02-compra 03-zero 12-mobilidade-bloqueada
```

A senha é solicitada no terminal. Um diretório novo cria novas tarefas, com
custo AWS e até 0,05 USDC de teste de gasto confirmado esperado nesta seleção.
Falhas de liquidação podem impedir concluir uma compra; a conferência deve
considerar status, reserva, comprovantes e conteúdo da resposta.

Ao repetir com o mesmo diretório, o executor preserva casos já capturados e
retoma por identificador quando possível, sem repetir automaticamente POSTs
incertos. Nunca apagar um registro pendente para forçar o reenvio.

O [guia da bateria](../../../guias/bateria-remota.md) detalha os controles.
Os identificadores, horários UTC, uso do modelo, orçamentos e respostas estão
nos JSON desta pasta. Esta etapa não inclui novas medições de KPI ou análise
de viabilidade econômica.
