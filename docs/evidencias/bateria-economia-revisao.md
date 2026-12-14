# Revisão da rodada de economia de consultas

Quatro tarefas executadas após o deploy da otimização. Respostas, orçamento e
alertas foram lidos dos JSON em `bateria-economia/`. Esta revisão não repetiu
compras ou executou novas inferências.

| Caso | Resultado |
|---|---|
| 02-compra | Concluído. Gasto 0,05; recomenda 16h30; chegada 14h45, 15 minutos de atraso para 14h30 e 105 de antecedência para 16h30; total R$128 para quatro pessoas. |
| 13-modos-carro | Concluído. Gasto 0,02; trajeto isolado de 45 minutos, chegada 14h45. |
| 21-sem-vagas | Interrompido. Gasto confirmado zero, reserva pendente de 0,03; nenhuma bilheteria confirmada. A economia por falta de vagas ainda não foi validada no Haiku nesta rodada. |
| 22-ingressos-insuficientes | Concluído. Gasto 0,03; informa que R$128 excede R$127, não recomenda sessão e não compra mobilidade. Economia de 0,02 frente à rodada anterior. |

## Diagnóstico da interrupção

Tarefa `b6cc68a4-daa6-44e1-893b-18e0271cd7ae`.
O log do worker de `2026-12-14T03:22:26.894Z` registra:

```text
pagamento_nao_confirmado servico=bilheteria http=402 fase=liquidacao codigo=invalid_exact_evm_transaction_failed
```

A interrupção ocorreu ao liquidar a bilheteria, antes de confirmar dados de
vagas ou preço. Os três alertas do executor refletem pedido incompleto, gasto
esperado de 30.000 versus confirmado zero e ausência de bilheteria confirmada.
Não são três falhas independentes demonstradas.

O código recebido não determina a causa interna da falha de transação.
A ausência de comprovante no resultado não comprova ausência de transferência
na rede. Preservar a reserva e investigar/reconciliar a liquidação antes de
decidir sobre reenvio ou liberação. Nenhuma alteração foi feita nessa tarefa.

## Totais e conclusão

- Estimativa AWS com margem desta rodada: US$0,1085740, não fatura medida.
- Gasto confirmado: 0,10 USDC de teste.
- Nova reserva pendente: 0,03 USDC de teste.
- Somando as três baterias documentadas, a estimativa AWS com margem é
  US$1,0692147. Isso não inclui outras atividades da conta.
- As reservas antigas de 0,04 permanecem; com a nova, há 0,07 USDC de teste
  reservados nas tarefas identificadas nessas baterias.

Três cenários aprovados nesta rodada. A otimização por preço foi demonstrada
no ambiente remoto; a de capacidade passou nos testes locais, mas continua
sem confirmação remota nesta rodada devido à falha de liquidação.
