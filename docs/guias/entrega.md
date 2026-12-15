# Revisão da entrega técnica

Revisão documental em 15/12/2026. O [README](../../README.md) reúne os links
de implementação e evidências. Este documento separa o que já foi observado
do que ainda precisa ser conferido antes de entregar e apresentar.

## Estado atual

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

A [compra útil mais recente](../evidencias/baterias/entrega-final/02-compra.json)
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

Ainda falta um registro remoto específico de **POST `/buyer/tarefas` sem token**,
acompanhado da verificação de que a tentativa não criou tarefa nem iniciou
compra. O 401 de um GET e o teste local não são apresentados como essa evidência.

Os HTTP 402 das três rotas foram [conferidos no seller Docker](../evidencias/docker.md).
O [registro de deploy](../evidencias/deploy/economia.json) contém 402 da agenda
remota, mas não uma captura completa dos três anúncios remotos. Capturar esses
anúncios na AWS e reuni-los à entrega continua sendo uma pendência de evidência,
sem necessidade de pagar pelas consultas.

## Fechamento antes da apresentação

- Validar um clone limpo seguindo o README; registrar commit, ferramentas,
  comandos e resultado. Build em uma pasta de trabalho existente não substitui isso.
- Conferir os checks do PR final e entregar seu link junto do repositório.
  Há [workflows versionados](../../.github/workflows/pr.yml); esta revisão não
  afirma que uma execução específica do GitHub Actions passou.
- Completar os registros remotos de acesso e anúncios descritos acima.
- Conferir a interface no PC e celular usados na apresentação, preparar capturas
  ou vídeo e ensaiar seis minutos, deixando um minuto para perguntas.
- Verificar login, disponibilidade AWS e saldo de teste antes da demonstração.
  Reservas incertas continuam exigindo revisão operacional, sem liberação automática.

Esta revisão de documentação não executa novas tarefas, testes pagos ou deploy,
nem altera os resultados históricos. Mainnet continua sendo somente simulação.
