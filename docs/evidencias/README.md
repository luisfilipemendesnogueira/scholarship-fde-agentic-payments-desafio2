# Evidências

## Etapas de construção

| Etapa | Registro |
|---|---|
| Primeira compra x402 | [Pagamento e limites de orçamento](pagamentos/primeira-compra.md). |
| Agente local | [Haiku e pagamentos reais de teste](agente-local/README.md). |
| Acesso por convite | [Cognito e sessão autenticada](acesso/README.md). |
| Persistência | [Tarefas e orçamento no DynamoDB](tarefas/persistencia.md). |
| Execução na AWS | [Revisão do fluxo remoto](execucao-remota/README.md), [preparação local](execucao-remota/preparacao.md) e [JSON dos cenários](execucao-remota/cenarios/). |

## Baterias posteriores

| Rodada | Revisão e dados |
|---|---|
| Inicial, 37 pedidos | [Revisão](baterias/inicial/README.md). Inclui os problemas encontrados antes das correções. |
| Correções, 10 pedidos | [Revisão](baterias/correcoes/README.md). Verifica as correções publicadas. |
| Economia, 4 pedidos | [Revisão](baterias/economia/README.md). Inclui a falha de liquidação e a economia confirmada por preço. |

Os JSON de cada rodada ficam junto de seu `README.md`. `sessao.json` identifica
o dono da rodada para retomada; não contém senha nem access token.

## Registros auxiliares

- [Prévia local das respostas corrigidas](baterias/previas/correcoes-local.json):
  recomposição dos dados antigos; não é nova execução do Haiku.
- [Verificação do deploy da economia](deploy/economia.json): hashes das Lambdas
  e códigos HTTP, sem executar inferências ou pagamentos.

Falhas históricas e reservas pendentes são preservadas. Mover os arquivos não
altera resultados, transações, estimativas nem a classificação de uma rodada.
