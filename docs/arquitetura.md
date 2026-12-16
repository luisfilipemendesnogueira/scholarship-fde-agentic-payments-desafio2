# Mapa do projeto

## Fluxo da aplicação

1. A interface no Amplify Hosting ou local autentica no Cognito e envia pedido e teto à API buyer.
2. A API registra a tarefa no DynamoDB e a encaminha para a fila SQS.
3. O worker executa o agente, que escolhe catálogos gratuitos ou consultas pagas.
4. O backend controla orçamento e assinatura KMS; o seller atende ao protocolo x402.
5. O resultado inclui resposta, gastos confirmados, reservas e comprovantes.

Os dados turísticos são simulados. As transferências usam USDC de teste na Base
Sepolia. Teto zero desativa compras, mas não elimina o uso do modelo na AWS.

## Backend comprador: `buyer/`

| Local | Responsabilidade |
|---|---|
| `agente/loop.py` | Criação do agente Strands e limites de execução. |
| `agente/execucao.py` | Integração entre modelo, ferramentas e pagamento no worker. |
| `agente/ferramentas.py` | Catálogos, compras, cache e economia de consultas. |
| `agente/modelo.py`, `agente/prompt.py` | Modelo Bedrock e instruções. |
| `agente/horarios.py`, `agente/planejamento.py`, `agente/comparacao_agenda.py`, `agente/escopo.py`, `agente/relato.py` | Cálculos e composição de respostas a partir dos dados confirmados. |
| `pagamentos/` | Carteira pública, assinatura KMS, cliente x402, serviços e diagnóstico. |
| `pagamentos/saldo.py` | Leitura pública do saldo USDC da carteira compartilhada, disponibilizada pela rota autenticada `/buyer/carteira`, sem assinatura. |
| `orcamento/` | Contrato do orçamento, implementação em memória e implementação DynamoDB. |
| `tarefas/` | Repositório de tarefas e API autenticada. |
| `tarefas/conversas.py` | Histórico por conta, referências às tarefas e exclusão de chats sem apagar os registros financeiros. |
| `acesso/` | Validação do contexto autenticado da sessão. |
| `configuracao.py` | Configuração compartilhada da URL do seller. |
| `tests/` | Testes agrupados pelas mesmas responsabilidades. |

As entradas permanecem na raiz do buyer para conservar os comandos e handlers:

- `python -m buyer.executar`: CLI do agente.
- `python -m buyer.primeira_compra`: CLI da primeira compra x402.
- `buyer.lambda_tarefas.handler`: entrada Lambda da API de tarefas.
- `buyer.worker.handler`: entrada Lambda do consumidor SQS.
- `acesso/handler.py`: sessão; o CDK empacota essa pasta separadamente e usa
  `handler.handler` como entrada Lambda.

Para começar a leitura, siga `executar.py` ou `worker.py`, depois
`agente/execucao.py`, `agente/ferramentas.py` e `pagamentos/compra.py`.

## Backend vendedor: `seller/`

- `app.py`: rotas FastAPI.
- `lambda_handler.py`: adaptação da aplicação para Lambda.
- `catalogos/`: atrações e ofertas públicas, incluindo cobertura.
- `catalogos/programacao.py`: fonte compartilhada de sessões fictícias por data;
  não usa DynamoDB. Agenda publica preços de referência; bilheteria publica
  preços finais e vagas. Datas sem cadastro retornam sessões vazias.
- `servicos/`: agenda, bilheteria e mobilidade simuladas.
- `pagamentos.py`: middleware x402 e configuração do facilitador.
- `tests/`: testes da API, do pagamento e dos serviços.

O comando `uvicorn seller.app:app` e a entrada `seller.lambda_handler.handler`
permanecem os mesmos.

## Interface: `frontend/src/`

- `main.tsx`: inicialização do React e carregamento dos estilos.
- `App.tsx`: coordenação do chat, navegação e sessão.
- `components/`: componentes do chat e dos destinos; `HumanQueryResult.tsx`
  organiza as consultas MetaMask por serviço, com comprovante e JSON recolhidos.
- `pages/`: login, primeiro acesso e `CarteiraPage.tsx`, a página MetaMask
  protegida pela sessão Cognito.
- `services/`: comunicação com a API e autenticação Cognito. `metamask.ts`
  conecta a carteira; `humanPayment.ts` valida e assina pagamentos x402 e confere
  pendências na rede, preservando os metadados financeiros no navegador.
- `utils/`: contexto e totais da conversa.
- `data/`: sugestões, catálogo editorial e referências das fotos.
  `simulatedSchedule.ts` mantém os atalhos locais das datas simuladas da MetaMask;
  não substitui o catálogo do seller nem confirma vagas.
- `styles/`: estilos de origem, estilos gerais e adaptações do chat.

Os testes da interface continuam em `frontend/tests/`; os arquivos públicos
continuam em `frontend/public/`.

O chat usa a carteira KMS e os registros de tarefas na AWS. A página MetaMask
usa a carteira do visitante e guarda pendências e histórico financeiro localmente,
sem assinatura ou payload em `localStorage`. Os fluxos compartilham o seller;
a conferência de uma pendência MetaMask não reconcilia uma reserva do agente.

## Infraestrutura e operação

- Amplify Hosting: interface estática, publicação manual e proxies HTTPS das APIs;
  veja o [guia de publicação](guias/amplify.md).
- `infra/app.py`: composição das stacks e verificações CDK Nag.
- `infra/stacks/`: acesso, carteiras, tarefas e execução.
- `infra/policies/`: políticas usadas no deploy.
- `infra/pacote.py`: conferência do pacote Lambda antes da síntese.
- `scripts/`: empacotamento e validação remota; os comandos mantêm seus nomes.
- `scripts/tests/`: testes locais do executor da bateria, fora dos testes CDK.

A reorganização de módulos não modifica as regras de negócio nem os
identificadores dos constructs CDK. O pacote Lambda deve ser regenerado após
mudar caminhos de arquivos Python; não se deve publicar um ZIP anterior.

## Documentação e evidências

`docs/guias/` reúne instruções de uso e operação. `docs/analises/` reúne decisões
e correções. `docs/evidencias/` guarda registros por etapa e por rodada, com
índices de leitura. A [documentação principal](README.md) conecta esses materiais.
