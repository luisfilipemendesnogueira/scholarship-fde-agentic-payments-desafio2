# Revisão da entrega técnica

Revisão em 15/12/2026, horário de Brasília. O [README](../../README.md) reúne os links
de implementação e evidências. Este documento separa o que já foi observado
do que ainda precisa ser conferido antes de entregar e apresentar.

## Atualização — 18/12/2026

A rodada final registrou
20/20 decisões corretas, contra 7/20 da baseline: +65 pontos percentuais.
Gasto confirmado de 0,90 USDC de teste e zero reservado nesta rodada.

A publicação foi manual. O operador registrou 412 testes locais aprovados,
Ruff, formatação, Mypy e hooks aprovados, além de empacotamento,
síntese e revisão do diff antes do deploy.
Isso não constitui uma nova aprovação da CI.

O resultado se limita à amostra simulada após correções.
As evidências históricas de acesso e comparação de tetos abaixo permanecem
válidas para suas próprias rodadas; não foram substituídas ou reclassificadas.
Reservas antigas continuam exigindo reconciliação.

## Estado registrado em 15/12

- Interface de login e chat implementada; integração com backend AWS e testes
  manuais pelo usuário. Há [testes automatizados no Docker](../evidencias/docker.md).
- Três endpoints pagos com x402 v2 na Base Sepolia, catálogos gratuitos,
  orçamento por tarefa e custódia KMS implementados.
- Há compras confirmadas, dado entregue, uso gratuito com teto disponível e
  bloqueio antes da assinatura, com JSON e identificadores nas rodadas.
- KPI e simulação Mainnet estão documentados com fontes e limites da amostra.
- [AGENTS.md](../../AGENTS.md) orienta agentes de código; os exemplos de
  configuração usam valores fictícios. Os padrões da demo permanecem no código.

## Comparação obrigatória dos tetos

O pedido-base é um grupo de quatro pessoas, saindo do Parque das Cachoeiras
às 14h, para o Centro Cultural Usiminas em 14/12/2026, com R$150 para ingressos.

| Teto | Evidência selecionada | Resultado |
|---|---|---|
| 0,05 | [compra-d71076ac](../evidencias/execucao-remota/cenarios/compra-d71076ac-b11f-4995-a262-72d8da1ab8f1.json) | Duas consultas, 0,05 confirmado; chegada 14h45, sessão 16h30. |
| 0,03 | [bloqueio-1e72eaa5](../evidencias/execucao-remota/cenarios/bloqueio-1e72eaa5-36dd-44db-bf40-aa16bf9ba31b.json) | Bilheteria 0,03 confirmada; mobilidade 0,02 bloqueada antes da assinatura. |

O segundo pedido acrescenta autorização para gastar mais pelo chat, sem alterar
o teto no backend. A reserva final é zero nos dois registros. As execuções são
históricas; não se afirma que os commits sejam idênticos ou que houve uma nova
rodada nesta revisão.

Na [rodada de entrega final](../evidencias/baterias/entrega-final/README.md),
o cenário 04 terminou interrompido, com 0,03 reservado e zero confirmado;
ele não comprova o bloqueio obrigatório. O cenário 12, teto 0,01, comprova
outro bloqueio, mas é complementar. Os JSON originais foram preservados.

Para reproduzir a comparação em novas tarefas, após conferir custos e acesso:

```bash
uv run --locked python scripts/validar_bateria.py \
  --executar --email SEU_EMAIL_CONVIDADO --orcamento-usd 1 \
  --pasta docs/evidencias/baterias/reproducao-tetos \
  --cenario 02-compra 04-bloqueio
```

O comando gera custo AWS e pode gastar até 0,08 USDC de teste se ambos os
cenários seguirem o fluxo esperado. A senha é solicitada no terminal. Não apagar
evidência pendente ou reenviar uma tarefa incerta para forçar uma nova compra.

## Compra útil e escolha entre fornecedores

A [compra útil histórica da rodada de entrega](../evidencias/baterias/entrega-final/02-compra.json)
usou bilheteria e mobilidade: vagas e preço final atendem ao grupo, mas o trajeto
de 45 minutos elimina a sessão de 14h30. A chegada às 14h45 torna viável 16h30.

Quando o pedido exige apenas horários e preços de referência por data, sem
confirmar vagas, a [agenda de 0,01](../evidencias/baterias/inicial/07-agenda.json)
atende com menor gasto do que a bilheteria de 0,03. Os pedidos e respostas estão
nos registros; são condições diferentes, não uma comparação de trânsito real.

## Acesso e limites das evidências

Há registro de acesso Cognito por convite e primeiro login, [tarefa sem token
retornando 401 na AWS](../evidencias/deploy/economia.json), proxy devolvendo
401 sem token e tarefas autenticadas nas rodadas reais.

O teste [test_sem_autenticacao_nao_cria_nem_enfileira](../../buyer/tests/tarefas/test_api_tarefas.py)
comprova localmente que POST sem autenticação retorna 401, não cria item na
tabela simulada e não envia mensagem à fila. Não é uma medição na AWS.

O [POST remoto sem token](../evidencias/capturas/2026-12-15/10-post-sem-token.json)
foi registrado: HTTP 401 na rota `POST /buyer/tarefas`, com autenticação JWT.
Um marcador UUID exclusivo não foi encontrado em duas leituras consistentes e
paginadas do DynamoDB, antes e depois da tentativa. Na janela observada, não
foram encontrados inícios de execução da API de tarefas ou do worker. A ausência
de logs é complementar e sujeita a atraso de propagação; o registro explicita
esse limite. O verificador não assinou nem enviou pagamentos.

As três ofertas remotas também foram registradas, sem assinatura ou compra:
[agenda](../evidencias/capturas/2026-12-15/09-agenda.txt),
[bilheteria](../evidencias/capturas/2026-12-15/09-bilheteria.txt) e
[mobilidade](../evidencias/capturas/2026-12-15/09-mobilidade.txt). Todas retornaram
HTTP 402 com `payment-required`. As [capturas](../evidencias/capturas/2026-12-15/README.md)
reúnem login, teto, resposta, comprovantes e bloqueio. As respostas exibidas são
de tarefas históricas recuperadas da AWS; não constituem uma nova rodada de compras.

A [sequência do mesmo pedido sem token e com conta autenticada](../evidencias/acesso/sequencia-35816ec8-ead6-4433-99ae-3a0f879fb644/README.md)
completa o teste de acesso: 401 sem criar item, repetição do mesmo corpo com
access token, tarefa observada em `em_execucao` e conclusão com gasto zero.
Foi criada uma única tarefa autenticada, com teto zero definido antes do envio.

## Validação a partir de clone limpo

O [registro do clone limpo](../evidencias/clone-limpo/2026-12-15/README.md) identifica
commit, ferramentas, comandos e resultados. A instalação foi feita a partir da
`main` em outro diretório, sem `.env`, `.venv` ou `node_modules` do host. O frontend
foi iniciado isoladamente, usando o backend AWS, e os checks foram executados
nos containers de ferramentas e desenvolvimento.

O primeiro Mypy do clone ficou inconclusivo após encerramento manual por duração
e uso de recursos; o registro não o apresenta como aprovado.
O teste não refaz login Cognito nem compras. A tela de login e o proxy sem token
são verificados separadamente das execuções autenticadas já documentadas.

## Fechamento antes da apresentação

- O [PR #38](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/pull/38)
  foi mergeado com os workflows
  [de qualidade](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/actions/runs/49682118415)
  e [organização](https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2/actions/runs/49682118504)
  aprovados. Conferir os checks do PR desta revisão antes de mergear; o resultado
  anterior não substitui a validação de novos commits.
- Conferir a interface no PC e celular usados na apresentação e ensaiar seis
  minutos, deixando um minuto para perguntas. As capturas e JSON são o plano B
  caso a rede, o facilitador ou a AWS estejam indisponíveis.
- Verificar login, disponibilidade AWS e saldo de teste antes da demonstração.
  Reservas incertas exigem revisão operacional, sem liberação automática.
- Entregar o link do repositório e apontar a revisão/PR correspondente.

Esta revisão não executa novas tarefas do agente, pagamentos ou deploy e não
altera resultados históricos. Mainnet continua sendo somente simulação.
