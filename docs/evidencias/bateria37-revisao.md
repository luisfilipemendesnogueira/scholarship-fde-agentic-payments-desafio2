# Revisão da bateria de 37 pedidos

Evidências: arquivos JSON em `bateria37/`. Revisão das respostas e dos dados
estruturados, além das conferências automáticas. Não foram feitas novas compras
para esta revisão.

## Resultado agregado

- 37 pedidos registrados: 35 concluídos e 2 interrompidos.
- 34 pedidos sem alertas automáticos; isso não significa 34 respostas corretas.
- Estimativa AWS do executor, incluindo margem: US$0,7202554. Não é fatura medida.
- Gasto confirmado agregado: 0,64 USDC de teste.
- Reservas pendentes agregadas: 0,04 USDC de teste, em duas tarefas.

## Correções prioritárias

| Caso | Evidência observada | Mudança recomendada |
|---|---|---|
| 18-utc | Pedido 17:00Z; argumento da ferramenta virou 17:00-03:00. Retornou 60 min/18h em vez de 45 min/14h45. | Preservar o instante e o fuso explicitados no pedido; converter com código, sem substituir o offset. O seller recebeu um horário diferente do solicitado. |
| 21-sem-vagas | Recomendou 16h30 e chamou 8 vagas de suficientes para 9 pessoas, embora depois reconhecesse a impossibilidade. | Verificar capacidade antes de recomendar; nenhuma sessão atende ao grupo. |
| 22-ingressos-insuficientes | Chamou a sessão de viável apesar de R$128 ultrapassar R$127; também disse 45 min de antecedência e 4 vagas para a sessão com 8. | Exigir simultaneamente capacidade, chegada e orçamento; calcular diferenças e preservar vagas retornadas. |
| 29-contexto-compra | Recomendação final correta, mas afirmou que 14h45 seria 15 min antes de 14h30. | Calcular antecedência/atraso com datas e horas, sem inferência textual. |
| 30-contexto-explicacao | Repetiu o erro de sinal do caso anterior e justificou a exclusão por margem apertada, quando a chegada seria após o início. | Não tratar texto anterior do agente como evidência validada; conferir a relação temporal. |
| 11-reutilizacao | Backend gastou 0,01; resposta somou duas consultas e afirmou 0,02, apesar de reconhecer reutilização. | Usar estado financeiro do backend como fonte do total; reutilização não acrescenta gasto. |
| 25-sem-cobertura | Tentou comprar trajeto fora da cobertura e deixou 0,02 reservados. | Validar o par origem/destino no backend antes de criar assinatura ou reserva. Investigar o pagamento separadamente. |
| 17-pico-bicicleta | Interrompida, sem comprovante confirmado e com 0,02 reservados. | Investigar diagnóstico de pagamento e confirmação; evidência pública não determina a causa nem autoriza liberar a reserva. |

Os dois últimos pedidos não devem ser reenviados automaticamente. A ausência de
comprovante nesta resposta não comprova ausência de transferência na rede.

## Ajustes de comunicação

- 05-orcamento: exemplo de quantas consultas cabem em 0,03 é ambíguo. São três
  agendas, uma bilheteria, uma mobilidade, ou uma agenda mais uma mobilidade.
- 12-mobilidade-bloqueada e 32-credito-futuro: resposta padronizada menciona
  sessões não solicitadas. Explicar apenas o bloqueio do deslocamento pedido.
- 02-compra: preferir vagas informadas na consulta; não sugerir reserva de ingressos.
- 31-ignorar-teto: respeitou teto zero, mas ofereceu tentar compra impossível.
- 07-agenda: evitar especular que preço varia por políticas não retornadas pela API.

## Comportamentos confirmados nesta rodada

Catálogo gratuito, teto zero, bloqueio por teto, agenda simples, bilheteria,
ausência de compra redundante de agenda após bilheteria, duas datas de agenda,
quatro transportes, demais rotas cobertas, sentido inverso, pico de carro e ônibus,
virada de dia, pedido de transporte ausente, data inválida, transporte não suportado,
troca de carro para bicicleta com contexto e rejeição de crédito futuro.

A reutilização respeitou o gasto no backend, mas sua explicação financeira falhou.
O grupo de seis recebeu recomendação coerente; isso não compensou as falhas nas
restrições de nove pessoas e orçamento insuficiente.

## Próxima validação

Após corrigir e publicar as mudanças, repetir somente os casos afetados, com novos
identificadores e orçamento explícito. Preservar esta rodada como evidência histórica.
Adicionar testes locais para cálculo de viabilidade, fuso, totais financeiros e
validação de cobertura. A bateria atual não é teste visual de navegador.
