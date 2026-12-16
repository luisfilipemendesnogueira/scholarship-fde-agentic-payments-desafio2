# Evidências

O [README principal](../../README.md#evidências-da-entrega) reúne a seleção
para os requisitos. A [revisão de entrega](../guias/entrega.md) distingue
registros locais, registros remotos e pendências, incluindo o par obrigatório
de tetos 0,05 e 0,03 aprovado em uma rodada anterior.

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
| Entrega final, cenários obrigatórios | [Compra útil, bloqueio e gasto zero](baterias/entrega-final/README.md), com a tentativa interrompida identificada separadamente. |
| Inicial, 37 pedidos | [Revisão](baterias/inicial/README.md). Inclui os problemas encontrados antes das correções. |
| Correções, 10 pedidos | [Revisão](baterias/correcoes/README.md). Verifica as correções publicadas. |
| Economia, 4 pedidos | [Revisão](baterias/economia/README.md). Inclui a falha de liquidação e a economia confirmada por preço. |

Os JSON de cada rodada ficam junto de seu `README.md`. `sessao.json` identifica
o dono da rodada para retomada; não contém senha nem access token.

## Registros auxiliares

- [Relatórios da demonstração, simulados](relatos/2026-12-16-simulados/README.md):
  comparação musical, filtro de locais e conclusão de vagas/preços sem exigir
  deslocamento opcional; sem novas compras ou inferências.

- [Incidente f2768499](incidentes/f2768499/diagnostico.json): falha na liquidação
  da bilheteria, diagnóstico sanitizado e janela consultada no explorador;
  nenhuma compra repetida ou reserva liberada. A
  [publicação da proteção](incidentes/f2768499/publicacao-correcao.json)
  confere o pacote e a preservação da tarefa original.

- [Teto livre e Usipa na interface](deploy/teto-livre-usipa-2026-12-16.json):
  atualização das Lambdas, foto e créditos servidos localmente, com testes de
  teto acima de 0,05 e limpeza do aviso ao excluir o chat; sem novas compras.

- [Programação de 20 a 26/12 e Usipa](programacao/2026-12-16/README.md):
  testes, publicação do pacote e validação remota sem compras ou inferências.

- [Clone limpo](clone-limpo/2026-12-15/README.md): instalação isolada, versões, checks e tela de login, sem compras ou deploy.

- [Capturas do frontend e terminal](capturas/2026-12-15/README.md): dez categorias, ofertas remotas HTTP 402 e POST sem token com verificação no DynamoDB.

- [Deploy de conversas e rastreio](deploy/conversas-rastreio.json):
  hashes das Lambdas, cinco rotas de conversas com JWT e frontend atualizado;
  sem inferências ou pagamentos.

- [Deploy de carteira, teto digitável e destinos](deploy/carteira-teto-destinos.json):
  hashes das Lambdas, nova rota protegida por JWT, HTTP 401 sem token e frontend
  atualizado em localhost; sem inferências ou compras.

- [Docker Compose](docker.md): builds, testes nos containers, HTTP 402 das três rotas e proxy autenticado.

- [Cálculos econômicos](economia/calculos.json) e [resumo](economia/resumo.txt):
  simulação local com fontes e hipóteses em [Viabilidade econômica](../analises/viabilidade-economica.md), sem transações Mainnet.
- [Saída da baseline do KPI](kpi/baseline.txt): cálculo local dos quatro casos;
  metodologia e avaliação do agente em [Comparação do KPI](../analises/kpi.md).
- [Prévia local das respostas corrigidas](baterias/previas/correcoes-local.json):
  recomposição dos dados antigos; não é nova execução do Haiku.
- [Verificação do deploy da economia](deploy/economia.json): hashes das Lambdas
  e códigos HTTP, sem executar inferências ou pagamentos.

Falhas históricas e reservas pendentes são preservadas. Mover os arquivos não
altera resultados, transações, estimativas nem a classificação de uma rodada.
