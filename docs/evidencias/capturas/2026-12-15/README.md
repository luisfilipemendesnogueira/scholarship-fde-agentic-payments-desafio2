# Capturas da aplicação e do terminal

Capturas realizadas em 15/12/2026, horário de Brasília. Alguns registros UTC
já correspondem a 16/12. A interface foi acessada em `http://localhost:5173`,
com backend AWS em `us-east-1`. A branch de origem é
`ci/dependabot-protecao-main`, commit `e3c5fdd`.

## Imagens

| Nº | Captura | O que comprova |
|---|---|---|
| 1 | [Terminal local](01-terminal-local.png) | Frontend saudável em localhost, seller local desligado e health remoto HTTP 200. |
| 2 | [Login](02-login.png) | Tela de entrada, sem senha preenchida. |
| 3 | [Teto antes do envio](03-teto-antes-do-envio.png) | Sessão autenticada e teto 0,05 configurado fora do chat. O campo se chama “Teto deste pedido”. |
| 4 | [Compra útil](04-compra-util.png) | Pedido, chegada 14h45, sessão 16h30, ingressos R$128 e gasto 0,05. |
| 5 | [Comprovantes](05-comprovantes.png) | Bilheteria 0,03, mobilidade 0,02, links e identificador da tarefa. |
| 6 | [Teto insuficiente](06-teto-insuficiente.png) | Mesmo pedido com autorização no chat, teto efetivo 0,03, bilheteria confirmada e mobilidade bloqueada antes de assinar. |
| 7 | [Gratuito](07-gratuito.png) | Parque Ipanema, teto 0,05 disponível e gasto zero. |
| 8 | [Agenda suficiente](08-agenda.png) | Horários e preços de referência, sem vagas, gasto 0,01. |
| 9a | [Agenda HTTP 402](09-agenda.png) | Oferta pública remota com `payment-required`. |
| 9b | [Bilheteria HTTP 402](09-bilheteria.png) | Oferta pública remota com `payment-required`. |
| 9c | [Mobilidade HTTP 402](09-mobilidade.png) | Oferta pública remota com `payment-required`. |
| 10 | [POST sem token](10-post-sem-token.png) | HTTP 401, rota com JWT, ausência de item correspondente e observação dos logs. |

São 12 imagens para as 10 categorias, pois as três ofertas têm capturas separadas.
Os PNG de terminal são capturas de janelas reais do Zutty; os da aplicação são
capturas do Chromium/Playwright. As saídas ficam nos arquivos `.txt`, com normalização de espaços no fim
de linha e quebra final pelos hooks; conteúdo e resultados foram preservados.
Nenhuma imagem de resultado foi gerada por IA ou montada com respostas simuladas.

## Origem das respostas

As telas 4 a 8 exibem **execuções históricas reais**, recuperadas da AWS pelo
recurso “Acompanhar pedido existente”. Não houve novas inferências nem compras
para produzir estas imagens. Foram criadas conversas de acompanhamento e
adicionadas referências às tarefas; os registros financeiros foram preservados.
As capturas não representam uma nova rodada completa do agente.

| Cenário | Tarefa | Registro original |
|---|---|---|
| Compra útil e comprovantes | `ab7c1fe5-580b-4ec4-b59a-9b02b4a6a8ec` | [JSON](../../baterias/entrega-final/02-compra.json) |
| Bloqueio | `1e72eaa5-36dd-44db-bf40-aa16bf9ba31b` | [JSON](../../execucao-remota/cenarios/bloqueio-1e72eaa5-36dd-44db-bf40-aa16bf9ba31b.json) |
| Gratuito | `05817eed-9276-485b-bcbd-328141843e98` | [JSON](../../baterias/entrega-final/01-gratuito.json) |
| Agenda | `2ecfd2c9-17f4-4813-ac9e-eb73df336b41` | [JSON](../../baterias/inicial/07-agenda.json) |

O painel “Teto do último pedido” mostra o teto efetivo do registro recuperado.
O campo de entrada abaixo da conversa configura **o próximo pedido**; ele não
altera o teto de uma tarefa histórica. Os dados turísticos são simulados;
consultas não reservam ingressos. As transferências históricas usam Base Sepolia.

## POST sem token

Foi enviada uma única tentativa de criação com marcador UUID exclusivo e sem
`Authorization`. A API retornou HTTP 401. A configuração consultada da rota
`POST /buyer/tarefas` exige JWT. Duas leituras consistentes e paginadas da tabela
`luis-filipe-desafio2-tarefas`, filtradas pelo pedido exclusivo, encontraram zero
itens antes e depois da tentativa.

Na janela registrada, não foram encontrados eventos `START RequestId:` nos
logs da API de tarefas nem do worker. Isso é evidência complementar: logs podem
sofrer atraso de propagação, e ausência de eventos isoladamente não é prova
absoluta. A configuração JWT e a rejeição 401 identificam o bloqueio de acesso
anterior à integração; o DynamoDB confirma a ausência do pedido correspondente.
Não houve assinatura ou envio de pagamento pelo verificador.

- [Registro estruturado](10-post-sem-token.json).
- [Saída original](10-post-sem-token.txt).
- [Fonte do verificador](10-verificador-fonte.txt), armazenada como texto para
  reprodução manual, com perfil AWS autorizado. Não roda automaticamente em checks.

As consultas HTTP 402, a leitura de infraestrutura, DynamoDB e logs foram feitas
nesta sessão. Não houve deploy, commit, push ou PR. Senhas, tokens e assinaturas
não foram gravados nas evidências.

## Verificação de segredos

O Gitleaks classificou quatro IDs públicos de requisição do API Gateway como
chaves genéricas. Eles não autenticam chamadas. A configuração da raiz mantém
todas as regras padrão e acrescenta uma exceção apenas para esses valores
exatos, na regra `generic-api-key` e nos arquivos desta rodada. Os identificadores
e os JSON históricos foram preservados; não foi desativada a análise de evidências.
