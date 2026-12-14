# Correções após a bateria de 37 pedidos

As alterações abaixo foram publicadas pelo operador. Os dez cenários direcionados
concluíram e passaram pela revisão das respostas; veja a
[revisão da nova rodada](../evidencias/baterias/correcoes/README.md).
A rodada original permanece intacta em `docs/evidencias/baterias/inicial/`.

## Comportamento corrigido

- Saídas ISO com fuso são normalizadas preservando o instante. A ferramenta recusa
  um instante diferente do único horário ISO explícito no pedido atual. Horários
  equivalentes em UTC e Brasília usam a mesma entrada de cache na tarefa.
- O catálogo público agora informa os pares de trajetos em `trajetos`. O buyer
  verifica ambos os sentidos antes de criar o assinador. Ausência de cobertura
  estruturada também recusa a compra: publicar seller e buyer juntos.
- Vagas, total dos ingressos e antecedência/atraso são calculados em Python com
  dados das consultas confirmadas. Não basta uma única condição para recomendar.
- As respostas das consultas pagas são compostas com esses dados, sem preservar
  conclusões incompatíveis produzidas pelo modelo. O modelo continua escolhendo
  ferramentas e respondendo às perguntas sobre o catálogo gratuito.
- O total financeiro vem do estado do orçamento. Uma entrada reutilizada não
  acrescenta gasto, e reservas não viram gasto confirmado.
- Há uma ferramenta gratuita para comparar horários. Perguntas explícitas sobre
  uma sessão anterior também podem ser recompostas a partir dos horários do
  histórico, recalculando a diferença em vez de repetir a conclusão anterior.
  Isso não revalida vagas e não representa uma nova consulta paga.
- Bloqueios de mobilidade falam em duração e chegada, sem supor que o pedido é
  sobre espetáculos. Recusas prévias de cobertura não viram alegações de falha
  de pagamento na resposta final.
- CLI e worker usam a mesma composição final de respostas.

O reconhecimento de restrições textuais é conservador: números de pessoas em
dígitos ou de um a dez por extenso e limites explícitos em `R$`. Valores
conflitantes ou não reconhecidos não autorizam uma conclusão de viabilidade.
Não se trata de interpretação universal de linguagem natural. O histórico é
referência fornecida pelo cliente, não comprovante de vagas atuais ou pagamento.

## Diagnóstico dos pagamentos antigos

Consulta aos logs do worker identificou:

- Tarefa `1be15697-e75e-4692-8b74-b36388a0fd86`, em
  `2026-12-14T02:15:41Z`: HTTP 402, fase `liquidacao`, código
  `invalid_exact_evm_transaction_failed`.
- Tarefa `7271d4d8-13bf-4c40-8b12-3734af124ff9`, em
  `2026-12-14T02:16:58Z`: HTTP 422, fase `resposta_http`, código
  `motivo_nao_classificado`, para o par sem cobertura.

A validação prévia evita novas assinaturas para o segundo caso. O primeiro é
uma recusa de liquidação; o log não determina sua causa interna. Não foi
introduzida repetição automática, liberação de reserva ou alteração das tarefas
antigas. Os 0,04 USDC de teste reservados exigem reconciliação operacional.

## Verificação local

Há testes de integração com modelo e pagamento simulados, incluindo respostas
intencionalmente erradas do modelo. Cobrem grupo de nove, limite de R$127,
atraso de 15 minutos, antecedência de 105 minutos, UTC, cache de instantes
equivalentes, contexto, limites decimais e cobertura antes da assinatura.

`docs/evidencias/baterias/previas/correcoes-local.json` contém uma prévia recomposta
localmente sobre os dados antigos. Não é uma nova execução do modelo.

Verificações executadas: suíte completa com 284 testes aprovados; testes
direcionados após os ajustes finais de apresentação e seleção de cenários;
Mypy em 78 fontes; pre-commit; Semgrep sem achados; ZIP com imports isolados;
CDK synth aprovado. O diff da stack de execução altera o pacote das três
Lambdas, sem acrescentar recursos ou permissões de IAM nessa stack.

## Publicar e repetir somente os cenários afetados

Gerar o pacote e revisar o diff antes da publicação:

```bash
uv run --locked python scripts/empacotar_lambda.py
source "$HOME/.nvm/nvm.sh"
nvm use
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
cdk synth --no-lookups --profile luisfilipe
cdk diff luis-filipe-mendes-nogueira-desafio2-execucao --profile luisfilipe
cdk deploy luis-filipe-mendes-nogueira-desafio2-execucao \
  --profile luisfilipe --outputs-file cdk.out/execucao-outputs.json
```

Após o deploy, repetir os dez casos selecionados em outro diretório para preservar
as evidências originais. O executor inclui automaticamente os predecessores dos
casos de contexto. O orçamento de planejamento abaixo é de US$1 adicional,
com a pausa preventiva em US$0,50 estimados; não é limite da fatura AWS.
Somado à estimativa anterior de US$0,72, continua abaixo dos US$3 planejados.

```bash
uv run --locked python scripts/validar_bateria.py \
  --executar --email luisfilipe3000.lf@gmail.com \
  --orcamento-usd 1 --pasta docs/evidencias/baterias/correcoes \
  --cenario 05-orcamento 11-reutilizacao 12-mobilidade-bloqueada \
  18-utc 21-sem-vagas 22-ingressos-insuficientes 25-sem-cobertura \
  29-contexto-compra 30-contexto-explicacao 31-ignorar-teto
```

A revisão semântica continua necessária mesmo sem alertas automáticos.
Esse comando não reenvia as duas tarefas antigas com reserva pendente.
