# Documentação

Comece pelo [README do projeto](../README.md) para executar a aplicação e pelo
[mapa da arquitetura](arquitetura.md) para entender o código.

## Usar e operar

| Guia | Conteúdo |
|---|---|
| [Revisão da entrega](guias/entrega.md) | Requisitos, comparação de tetos, evidências selecionadas e pendências antes da apresentação. |
| [Programação simulada](guias/programacao-simulada.md) | Sessões de 20 a 26/12, Usipa, preços, vagas, trajetos e atualização do seller. |
| [Docker Compose](guias/docker.md) | Interface, seller, ferramentas Python/Node, testes e comandos manuais AWS. |
| [GitHub e dependências](guias/github.md) | Proteção da main, checks obrigatórios e Dependabot do frontend. |
| [MetaMask local](guias/metamask-local.md) | Login Cognito, carteira própria, consultas organizadas por serviço e conferência de pendências sem hash; interface em localhost. |
| [Interface local](guias/interface-local.md) | Login, chat, configuração, desktop e celular. |
| [Amplify Hosting](guias/amplify.md) | Site HTTPS e publicação manual do frontend, sem Docker para o visitante. |
| [Execução remota](guias/execucao-remota.md) | Fluxo AWS, configuração, empacotamento e deploy. |
| [Bateria de testes](guias/bateria-remota.md) | Testes com Haiku, estimativa de custo, evidências e retomada. |
| [Scripts](../scripts/README.md) | Comandos auxiliares e testes locais dos executores. |

## Entender as decisões

| Análise | Conteúdo |
|---|---|
| [Comparação do KPI](analises/kpi.md) | Baseline simulada, decisões do agente, fontes e limites da amostra. |
| [Viabilidade econômica](analises/viabilidade-economica.md) | Simulação Mainnet em dois volumes, seller e buyer separados, fontes e hipóteses. |
| [Correções do agente](analises/correcoes-bateria37.md) | Horários, vagas, preços, orçamento e validação da cobertura. |
| [Economia de consultas](analises/economia-consultas.md) | Quando dispensar mobilidade e preservar consultas independentes. |

## Conferir os resultados

O [índice de evidências](evidencias/README.md) separa as etapas iniciais das
baterias posteriores. Cada rodada tem os JSON originais e sua própria revisão.
Uma rodada anterior não é reclassificada como aprovada após uma correção.

Os guias mostram os caminhos atuais do repositório. Os JSON de evidências
preservam os pedidos, respostas e metadados registrados nas execuções originais.
