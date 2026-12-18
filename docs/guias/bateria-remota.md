# Bateria remota reduzida

37 pedidos ao backend usado pela interface: os 12 testes iniciais, quatro meios
de transporte, outras rotas, sentido inverso, pico, UTC, mudança de dia, limites
de vagas e preço, entradas inválidas, contexto e tentativas de contornar o teto.
Não é um teste visual de navegador. O contexto de uma resposta anterior usa o
mesmo formato textual do frontend. Revisão de celular, teclado e rolagem continua
manual; os testes locais da interface usam HTTP simulado.

## Planejamento de custos

- Orçamento de planejamento: **US$3** para esta rodada, não para a conta inteira.
- Expectativa: **US$0,60–1,50** adicionais na AWS, sem depender de créditos gratuitos.
- A estimativa após cada pedido usa tokens de entrada/saída e acrescenta US$0,01
  de margem para outros serviços. Se faltarem métricas, reserva US$0,11 na conta local.
- Antes de cada POST, reserva US$0,11 e deixa US$0,50 de folga em relação ao orçamento.
  Com US$3, pausa antes de um novo pedido que leve essa previsão acima de US$2,50.
- Isso não é uma medição da fatura nem um bloqueio financeiro imposto pela AWS.
  Uma inferência em andamento não pode ser desfeita por esse controle local.
- Soma dos tetos x402: **1,10 USDC de teste**, separados dos custos AWS.
- Não inclui os custos mensais já existentes nem outros projetos da conta.

Referência do Haiku 4.5 Standard, Geo Cross Region: US$1,10 por milhão de tokens
de entrada e US$5,50 de saída, conforme a
[tabela de preços da Anthropic para Bedrock](https://assets.claude.com/5633dc848caa431115468f31c7085d695bbfb9cc.pdf#page=8).
As evidências locais anteriores registraram aproximadamente 7.615 tokens de
entrada e 632 de saída por pedido em média; novos casos podem consumir mais.

## Executar

Ver o plano sem chamadas AWS:

```bash
uv run --locked python scripts/validar_bateria.py
```

Iniciar os testes reais (senha digitada no terminal; nunca gravada):

```bash
uv run --locked python scripts/validar_bateria.py \
  --executar \
  --email luisfilipe3000.lf@gmail.com \
  --orcamento-usd 3
```

O access token fica somente em memória. O diretório `docs/evidencias/baterias/inicial`
guarda pedidos, respostas, métricas, critérios de revisão e estimativa de custo,
sem senha ou token. O usuário é conferido em `/buyer/sessao`.

Ao repetir o mesmo comando, casos já concluídos não são reenviados. Pedidos com
identificador são retomados somente por GET. Um envio registrado sem identificador
interrompe a bateria para revisão: não contornar isso escolhendo outra pasta.
HTTP 503 com identificador também segue para GET, sem repetir POST.
Se o token expirar, executar novamente o mesmo comando e autenticar outra vez.

## Avaliar

As conferências automáticas verificam teto, gasto, reserva, comprovantes,
serviços necessários, duração/chegada e as duas datas da agenda. Alertas ficam
no JSON de cada caso; uma compra incompleta não é marcada como aprovada.

As respostas precisam ainda de revisão semântica: a checagem de orçamento não
comprova que a recomendação ou explicação do modelo está correta. Os testes de
contexto dependem de uma resposta anterior concluída; caso contrário, são ignorados.
Não há repetição paga de falhas, correção de código ou deploy automático.
As alterações recomendadas serão decididas após revisar as evidências.

Após a rodada inicial, veja as [correções e a rodada direcionada](../analises/correcoes-bateria37.md).
O argumento opcional `--cenario NOME...` permite selecionar casos; os contextos
anteriores necessários são incluídos automaticamente. Sem `--executar`, mostra
somente o plano, sem autenticar nem realizar chamadas AWS.


## Verificações de destino e necessidade de mobilidade

O buyer distingue a origem do destino em construções explícitas como
“sairemos de Usipa às 13:00”. O local de saída não é incluído automaticamente
como alternativa de passeio. Esse reconhecimento textual é conservador.

Quando o pedido solicita uma sessão ou espetáculo, a ferramenta verifica
a bilheteria da data antes de comprar mobilidade, mesmo se o modelo informar
a finalidade como trajeto. Programação vazia ou sessões descartadas por vagas
ou preço dispensam essa compra. Pedidos explícitos de trajeto independente,
como “quero o trajeto mesmo sem vagas”, continuam permitidos.

Essas verificações não resolvem pagamentos anteriormente incertos.
Reservas existentes devem permanecer preservadas até reconciliação.
Alterações locais só afetam o worker remoto após empacotamento, síntese
e deploy manual. Novas execuções devem usar evidências próprias, sem
reclassificar resultados históricos.


## Diagnóstico das etapas de pagamento

O buyer registra `pagamento_falha_etapa` com a etapa da compra e o tipo
da exceção, sem mensagem completa, cabeçalhos ou assinatura.

Quando recebe um hash válido na resposta de liquidação, registra
`pagamento_transacao_observada` antes da conferência blockchain.
Esse registro não é comprovante de pagamento confirmado: a transferência
esperada ainda precisa ser verificada.

Esses logs auxiliam a investigação de novas execuções após a publicação.
Não recuperam causas de falhas históricas, não repetem pagamentos e não
liberam reservas. A coleta de diagnósticos deve exibir somente os campos
sanitizados, sem copiar mensagens completas dos provedores.


## Recibo temporariamente indisponível

Se o RPC responder `TransactionNotFound`, o buyer consulta o mesmo hash
até quatro vezes, com um segundo entre tentativas. São novas leituras
do recibo, sem nova assinatura ou envio de pagamento.

Outros erros e recibos inválidos não acionam essa repetição.
A confirmação continua exigindo status de sucesso e a transferência
esperada de USDC, com origem, destinatário e valor corretos.
Se o recibo permanecer indisponível, a reserva continua pendente.

O limite de quatro leituras não é um prazo total de três segundos:
cada chamada RPC também está sujeita ao timeout de transporte.
Esse comportamento só entra em vigor na AWS após deploy manual e
não modifica tarefas históricas.
