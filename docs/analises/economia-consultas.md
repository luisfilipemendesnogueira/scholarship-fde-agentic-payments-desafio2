# Economia de mobilidade na escolha de sessões

Para escolher uma sessão, o agente deve consultar primeiro a bilheteria e usar
`finalidade="sessao"` ao pedir mobilidade no mesmo dia da saída. A ferramenta
exige a bilheteria confirmada dessa data antes de criar o assinador de mobilidade.
Se vagas ou preço já descartarem todas as sessões para o grupo e destino,
retorna `dados_ja_suficientes`, sem pagamento, reserva ou bloqueio por teto.

Se alguma candidata permanecer, o deslocamento continua sendo consultado para
verificar a chegada. Se o usuário quiser o trajeto independentemente da sessão,
o agente usa `finalidade="trajeto"`; a bilheteria não impede essa consulta.
O parâmetro de finalidade é interno à ferramenta, sem mudar a rota do seller.

O modelo identifica a finalidade. Isso é uma regra de economia, não uma barreira
financeira substituta do controle de orçamento. O teto permanece controlado pelo
backend em todos os casos. A nova rodada remota deve confirmar que o Haiku segue
a ordem e informa a finalidade corretamente.

## Verificação local

- Suíte completa: 296 testes aprovados.
- Mypy: 79 fontes sem erros, mais verificação explícita do executor de cenários.
- Pre-commit, lint e formatação aprovados; Semgrep sem achados.
- Testes confirmam gasto de 0,03 em vez de 0,05 para nove pessoas e para limite
  de R$127, sem sequer criar o assinador de mobilidade.
- Testes cobrem sessão candidata, trajeto independente, bilheteria ausente ou de
  outra data, finalidade inválida e grupo desconhecido.
- Um teste do agente com modelo simulado pede mobilidade antes da bilheteria,
  corrige a ordem e termina com somente a compra útil.

Os casos 21 e 22 do executor agora exigem gasto confirmado de 30.000 unidades.
Antes aceitavam qualquer gasto dentro do teto. As evidências antigas permanecem
intactas e representam o comportamento anterior à otimização.

## Nova validação remota após publicação

Deploy autorizado executado na stack `luis-filipe-mendes-nogueira-desafio2-execucao`,
sem atualizar as demais stacks. A conferência de `2026-12-14T03:19:47Z` confirmou
as três Lambdas ativas, atualização bem-sucedida e hash igual ao ZIP local.
Health e catálogo responderam 200, agenda sem pagamento 402 e tarefa sem JWT 401.
Veja a [evidência do deploy](../evidencias/deploy/economia.json).
Essas conferências não executaram o Haiku nem realizaram uma compra.

Usar outro diretório preserva as rodadas anteriores. O plano prevê quatro pedidos
e estima US$0,06–0,16 adicionais na AWS, com margem no controle local. A estimativa
não equivale à fatura medida nem a um limite financeiro imposto pela AWS.

```bash
uv run --locked python scripts/validar_bateria.py \
  --executar --email luisfilipe3000.lf@gmail.com \
  --orcamento-usd 1 --pasta docs/evidencias/baterias/economia \
  --cenario 02-compra 13-modos-carro 21-sem-vagas 22-ingressos-insuficientes
```

Resultados esperados: compra completa 0,05; trajeto isolado 0,02; falta de vagas
0,03; orçamento de ingressos insuficiente 0,03. Soma esperada: 0,13 USDC de teste,
sem reservas pendentes novas. A senha é digitada somente no terminal.

As reservas das tarefas antigas não são liberadas nem reenviadas por esta mudança.

## Resultado da rodada publicada

Os quatro casos foram executados. Três concluíram, incluindo a economia por
orçamento insuficiente, que gastou somente 0,03. O caso de nove pessoas foi
interrompido na liquidação da bilheteria e deixou 0,03 reservados; a economia
por capacidade ainda não foi confirmada remotamente nesta rodada.
Veja a [revisão das respostas e o diagnóstico](../evidencias/baterias/economia/README.md).
