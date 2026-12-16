# Execução remota: preparação e operação

## Estado da entrega

Infraestrutura publicada com autenticação Cognito, Haiku no Bedrock e pagamentos
em Base Sepolia. Há [cenários reais de 14/12/2026](../evidencias/baterias/entrega-final/README.md)
e [evidências anteriores, incluindo incidentes](../evidencias/execucao-remota/README.md).
A interface de login e chat está implementada, roda localmente por
[Docker Compose](docker.md) ou [Vite](interface-local.md) e usa o buyer publicado
na AWS. A interface também está publicada no [Amplify Hosting](amplify.md).
O seller local do Compose
não substitui o seller remoto usado pelo worker.

## Programação do seller

A [programação simulada](programacao-simulada.md) fica no pacote Python do seller,
em `seller/catalogos/programacao.py`, não em uma tabela de eventos no DynamoDB.
Inclui 20 a 26/12/2026 e preserva o cenário de 14/12. A publicação segue o deploy
manual abaixo; reiniciar o seller local não atualiza o usado pelo worker AWS.

## Fluxo

1. O frontend autentica no Cognito e envia o access token ao API Gateway.
2. `POST /buyer/tarefas` recebe `pedido` e `teto`, armazena a tarefa e envia
   somente `usuario_id` e `tarefa_id` ao SQS. Retorna HTTP 202.
3. O worker assume a tarefa uma vez e executa Strands/Haiku com orçamento DynamoDB.
4. O agente consulta o seller remoto. Compras exigem reserva antes da assinatura.
5. O worker assume a role de pagamento por STS somente quando precisa comprar.
   A key policy continua permitindo `kms:Sign` somente à role de pagamento.
6. Após verificar a transferência na blockchain, o comprovante é persistido
   antes da confirmação do orçamento. Resultado e gastos podem ser consultados
   por `GET /buyer/tarefas/{tarefa_id}`, somente pelo dono.

Corpo de criação (teto como texto, até seis casas decimais):

```json
{"pedido": "Quais atrações de natureza estão cadastradas?", "teto": "0.05"}
```

O backend aceita o teto escolhido pelo usuário, sem o antigo limite de 0,05 USDC.
Aceita texto decimal não negativo com até seis casas, convertido com Decimal
em unidades inteiras. O limite técnico de representação é 2^53 − 1 unidades
(9.007.199.254,740991 USDC), compatível com inteiros exatos no frontend.
Zero desabilita compras; não desabilita o modelo nem elimina o custo Bedrock.
O chat não altera teto, usuário, role, chave, fila ou URL do seller.

## Escopo e autorização das consultas

O pedido direto de consulta, com teto disponível, autoriza a compra necessária:
o agente não deve pedir uma segunda confirmação apenas por ser uma rota paga.
Se faltar um parâmetro essencial, deve pedir esclarecimento; teto e reservas
continuam sendo validados pelo backend. Essa regra no prompt é coberta por revisão
e simulação, mas não garante que o modelo sempre escolha as ferramentas esperadas.

O relatório filtra os locais mencionados no pedido atual com base nos identificadores
das sessões recebidas. Preserva as sessões completas na evidência de consultas;
o filtro só altera o texto apresentado. Para vagas e preços, conclui sobre essas
restrições sem exigir deslocamento. Só exige chegada quando o pedido depender de
trajeto/chegada ou houver consulta de mobilidade. Sem trajeto necessário, não
confirma chegada. Não exige um orçamento de ingressos quando o pedido quer apenas
saber os preços, nem quando a atividade gratuita já custa zero.

## Relato de comparação de agendas

As consultas de agenda confirmadas podem ser resumidas por uma comparação de
música, quando o pedido atual disser ouvir/escutar música e trouxer um único
limite de referência por pessoa ou ingresso. O backend agrupa as sessões,
compara valores com Decimal e destaca as opções que cabem. Não usa a narrativa
anterior do modelo para confirmar preços, vagas ou horários; mantém os gastos
e comprovantes originais. Outros pedidos continuam com o relatório geral.

A alteração exige regenerar o pacote e publicar manualmente a stack de execução.
Respostas já persistidas não são reescritas. Os testes são locais, com dados
simulados; não são nova evidência de compras ou inferências reais.

## Respostas ao viajante

As respostas são organizadas por tipo de consulta, usando somente os resultados
confirmados e os cálculos do backend:

- Sessão: "Recomendo a sessão das [hora] de [atividade], no [local], em [data]."
  Depois informa vagas para o grupo, preço por pessoa e total em reais, orçamento,
  chegada e o motivo de descartar uma alternativa relevante. Havendo mais de uma
  opção viável, a primeira por horário aparece como recomendação e as demais
  como alternativas. Não repete um relatório completo do trajeto já usado na decisão.
- Trajeto: duração em minutos ou horas, locais, saída e chegada com data explícita
  no fuso local. Termina com "Estimativa simulada."
- Programação: "Para [data], encontrei estas opções", com lista de horários,
  atividades e preços e a distinção de preços de referência.
- Comparação: destaca a opção que atende ao pedido, seu preço e o limite, seguida
  da diferença principal em relação à alternativa. Não confirma vagas nem preço final.
- Nenhuma opção: "Nenhuma das sessões consultadas atende ao pedido", seguida
  dos impedimentos e da conclusão de não recomendar essas opções.
- Consulta incompleta: "Ainda não consigo [conclusão], porque não foi possível
  confirmar [informação]", seguida do que foi confirmado e do que falta verificar.
  Pagamento incerto usa "A consulta está em revisão. Confira o painel antes de
  tentar novamente", sem códigos nem valores financeiros na narrativa.
- Esclarecimento: "Para verificar [objetivo], preciso saber: [pergunta direta]."
  A presença de orçamento de ingressos no pedido não substitui essa pergunta
  por um relatório financeiro.

Datas são exibidas como `20/12/2026` e horários como `16h30`, com destaques em
Markdown para decisão, locais e valores. Não há timestamps ISO ou identificadores
internos. Gastos em USDC, reservas financeiras, comprovantes e orçamento continuam
nos campos estruturados usados pelo painel; não são repetidos na narrativa.
Pagamentos pendentes mantêm uma orientação breve para revisão antes de repetir
a compra. A formatação não muda consultas, assinatura, liquidação ou orçamento.
Respostas históricas permanecem como foram registradas. Para aplicar o novo
formato a pedidos novos, empacotar, sintetizar e publicar a stack de execução.

## Consulta de saldo

`GET /buyer/carteira` usa o mesmo autorizador JWT e a Lambda da API de tarefas.
Depois de validar as claims do access token, consulta o saldo ERC-20 do USDC
na carteira compartilhada do comprador pelo RPC fixo `https://sepolia.base.org`.
Primeiro confere `eth_chainId` e depois executa `eth_call` com `balanceOf`.
Não aceita URL, rede, ativo ou endereço fornecido pelo cliente.

Retorna endereço público, rede, ativo, decimais, `saldo_unidades` como texto,
horário da consulta e indicação de carteira compartilhada, com `Cache-Control:
no-store`. Falhas retornam 503 sem detalhes internos e sem saldo fictício.
Essa rota não prepara clientes DynamoDB/SQS nem solicita STS, KMS ou Bedrock;
as permissões IAM da API permanecem as mesmas. Não há assinatura nem transação.

A rota exige novo empacotamento e deploy manual da stack `execucao`. A síntese
publica o output `CarteiraUrl`; o build do frontend deve ser atualizado também.
As evidências de rodadas anteriores não validam automaticamente essa rota nova.

## Conversas persistentes

As rotas `GET/POST /buyer/conversas`, `GET/DELETE /buyer/conversas/{conversa_id}`
e `POST /buyer/conversas/{conversa_id}/mensagens` usam o mesmo autorizador JWT,
escopo e Lambda da API de tarefas. Não criam inferências nem pagamentos.
O dono vem das claims validadas, nunca do corpo da requisição.

Metadados `CHAT#...` e referências `MENSAGEM#...` são armazenados na tabela
existente, na partição do usuário. Históricos são lidos em páginas de até 20
referências, com resultados hidratados das tarefas originais. O cliente não
envia respostas ou gastos para substituir dados financeiros no servidor.

O POST de tarefa mantém compatibilidade com `pedido` e `teto`. O frontend novo
também envia `conversa_id`, `pergunta` e `requisicao_id`. Uma transação DynamoDB
associa a mensagem, atualiza o chat e cria a tarefa antes do envio SQS. A criação
falha se o chat não pertence ao usuário ou está em exclusão. O identificador de
envio permite reconhecer uma tarefa no histórico se a resposta HTTP se perder;
isso não adiciona reenvio automático nem promete idempotência global de POST.

A exclusão marca primeiro o chat para impedir novos vínculos, remove as
referências e por último os metadados. Falhas permitem tentar concluir a exclusão.
Tarefas e registros financeiros são preservados, inclusive se o worker ainda
estiver executando; a exclusão do chat não é cancelamento de uma transação.

A role da API recebe Query, UpdateItem e DeleteItem somente na tabela do
projeto, além de GetItem e PutItem já existentes. Não recebe KMS, STS ou Bedrock.
As transações usam as permissões das operações subjacentes, conforme a
[documentação DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis-iam.html).
O CORS passa a permitir DELETE para clientes que acessam a API diretamente.
Essas alterações exigem novo pacote, synth e deploy manual antes de publicar
o frontend novo. Uma consulta automática de saldo a cada 30 segundos também
gera leituras RPC e chamadas API/Lambda enquanto a página estiver visível.

## Configuração das Lambdas

| Entrada | Variáveis definidas pelo CDK |
|---|---|
| `seller.lambda_handler.handler` | `SELLER_ADDRESS` |
| `buyer.lambda_tarefas.handler` | `TABELA_TAREFAS_NOME`, `FILA_TAREFAS_URL`, `COGNITO_CLIENT_ID`, `COGNITO_ISSUER` |
| `buyer.worker.handler` | `TABELA_TAREFAS_NOME`, `FILA_TAREFAS_ARN`, `SELLER_URL`, `PAGAMENTO_ROLE_ARN`, `CHAVE_BUYER_ARN` |

São usados tokens temporários da role de execução, sem perfis locais ou chaves
de acesso gravadas em arquivos. O CLI local continua usando os perfis existentes.
As origens do frontend autorizadas são `http://localhost:5173` e
`http://127.0.0.1:5173`. Um navegador que acesse a API diretamente a partir de
outra origem exige ajustar CORS; usando o proxy `/api` do Vite ou Nginx, o
navegador mantém a mesma origem, inclusive no acesso pelo celular.

## Falhas e mensagens repetidas

- A escrita condicional `pendente → em_execucao` impede repetir a execução.
- O worker tem uma execução concorrente, lote de uma mensagem e timeout de 600 s.
- A fila usa visibilidade de 3.600 s e DLQ após três recebimentos.
- Falhas parciais identificam somente mensagens que devem voltar à fila.
- Falha após assinatura ou transferência não libera a reserva automaticamente.
- Reserva pendente impede classificar uma nova execução como concluída.
- Recusas de pagamento registram serviço, HTTP, fase e código de erro validado,
  sem cabeçalhos de pagamento ou assinaturas nos logs.
- Após bloqueio por teto, o backend compõe a resposta financeira usando somente
  orçamento e consultas confirmadas. Saldo da carteira e autorização pelo chat
  não alteram o teto da tarefa. Consultar vagas não reserva ingressos.
- Uma tarefa assumida não é reiniciada automaticamente. Após 660 s, a consulta
  informa `revisao_necessaria`; a reentrega também pode persistir esse estado.
- Erros internos não são devolvidos ao usuário ou armazenados como mensagens de
  exceção. Gastos, reservas e comprovantes continuam consultáveis.
- Falha no envio SQS retorna 503 com o identificador da tarefa já criada.
  A entrega pode ter ocorrido: consultar esse identificador antes de repetir.

Uma falha HTTP de pagamento registra HTTP, fase e código sanitizados nos logs
do worker. A narrativa atual informa apenas que a consulta está em revisão e
orienta conferir o painel antes de tentar novamente. Falhas de transporte não
imprimem cabeçalhos nem detalhes do provedor. Se houver reserva pendente, o backend bloqueia novas compras na mesma
tarefa antes de criar outro assinador, mesmo com teto alto. Consultas já
confirmadas podem ser reutilizadas sem cobrança. Isso não é liberação da reserva
nem bloqueio global de outras tarefas; não repita a compra incerta em novo pedido.

Exemplo: [incidente f2768499](../evidencias/incidentes/f2768499/diagnostico.json),
recusado na liquidação da bilheteria com `invalid_exact_evm_transaction_failed`.
A consulta ao explorador não encontrou transferência na janela examinada; o
registro não contém nonce/validade para uma reconciliação conclusiva. O relato
[externo sobre o facilitador público](https://github.com/x402-foundation/x402/issues/3231)
tem código igual, mas não comprova a causa desta execução. A reserva permanece.

Não há reconciliação automática de pagamentos incertos, retomada do agente ou
republicação automática de tarefas sem mensagem. É necessária revisão operacional.

### Facilitador de pagamentos

O seller usa `https://facilitator.payai.network`, mantendo x402 v2, esquema
`exact`, Base Sepolia e o mesmo contrato USDC e destinatário. A configuração fica
em `seller/pagamentos.py`; não vem do chat nem do frontend. Não há troca automática
de facilitador nem reenvio após uma falha de liquidação.

Em 16/12/2026, uma compra de mobilidade pelo CLI reproduziu a falha do facilitador
anterior (`https://x402.org/facilitator`), embora a simulação `eth_call` do USDC
aceitasse a autorização. Uma consulta distinta de agenda, com seller local e
PayAI, retornou HTTP 200 e teve a transferência confirmada pelo recibo. Veja os
[registros e limites do diagnóstico](../evidencias/incidentes/ac0cc4ca/README.md).
Isso não determina a causa interna da falha do facilitador anterior nem reconcilia
as reservas antigas.

Para aplicar a troca ao seller AWS, regenerar o pacote, executar o synth e fazer
o deploy manual da stack de execução. Reiniciar o Compose não atualiza o seller
remoto. Resultados já persistidos continuam sendo evidências históricas.

## Empacotamento e CI

```bash
uv run --locked python scripts/empacotar_lambda.py
source "$HOME/.nvm/nvm.sh"
nvm use
cdk synth --no-lookups
```

O ZIP usa wheels Linux x86_64 compatíveis com Amazon Linux 2023 e CPython 3.13,
com hashes exportados do lock. Não inclui ferramentas de desenvolvimento,
testes, credenciais ou arquivos `.env`. Os imports das três entradas são
testados em Python isolado. Um manifesto verifica fontes, lock e hash do ZIP.
Não é necessário Docker. A CI gera o ZIP e sintetiza; não realiza deploy.

Exceções CDK Nag pontuais:

- L1 nas três novas Lambdas: runtime Python 3.13 suportado, igual ao ABI dos wheels
  e à versão dos testes. A Lambda de sessão existente continua Python 3.15.
- APIG4 na rota do seller: acesso público é parte do contrato x402; os recursos
  pagos exigem o middleware x402. As rotas buyer continuam com JWT e escopo.
- COG8 do Cognito Lite já estava justificado pelo orçamento da demonstração.
  O aviso COG2 (MFA não obrigatório) permanece visível.

## Deploy manual

O deploy inicial foi executado no extra 3. Os passos abaixo documentam a
operação; revisar o diff e os custos antes de uma nova publicação.

1. Criar a política `infra/policies/cloudformation-execucao.json` como política
   gerenciada `luis-filipe-desafio2-cloudformation-execucao`.
2. Atualizar o bootstrap mantendo as três políticas juntas:

```bash
cdk bootstrap aws://631570928305/us-east-1 \
  --qualifier luisfn001 \
  --toolkit-stack-name luis-filipe-desafio2-CDKToolkit \
  --cloudformation-execution-policies "arn:aws:iam::631570928305:policy/luis-filipe-desafio2-cloudformation-carteira,arn:aws:iam::631570928305:policy/luis-filipe-desafio2-cloudformation-acesso,arn:aws:iam::631570928305:policy/luis-filipe-desafio2-cloudformation-execucao" \
  --no-bootstrap-customer-key \
  --no-previous-parameters \
  --profile luisfilipe
```

3. Gerar o pacote, sintetizar e revisar `cdk diff --profile luisfilipe`.
   Os recursos de tarefas/execução, CORS e confiança restrita no worker já foram
   publicados. Uma atualização deve mostrar somente as mudanças pretendidas;
   não aceitar substituição inesperada das carteiras ou do pool Cognito.
4. Publicar manualmente a stack de execução e suas dependências:

```bash
cdk deploy luis-filipe-mendes-nogueira-desafio2-execucao \
  --profile luisfilipe \
  --outputs-file cdk.out/execucao-outputs.json
```

5. Validar seller gratuito/402, acesso sem token/401, login e tarefa gratuita.
   Somente depois executar cenários de compra e bloqueio. Não reenviar uma
   tarefa de resultado incerto antes de examinar seu estado e comprovantes.

A política de deploy é limitada aos nomes dos recursos do projeto sempre que
possível. APIs e mapeamentos possuem IDs gerados; suas permissões são limitadas
à conta/região ou aos caminhos do API Gateway. Não utiliza AdministratorAccess.

## Validação autenticada

```bash
uv run --locked python scripts/validar_remoto.py \
  --email SEU_EMAIL_CONVIDADO --cenario gratuito zero compra bloqueio
```

A senha é solicitada sem aparecer no terminal; senha e token ficam em memória.
O script cria uma tarefa por cenário, consulta seu estado e salva somente a
evidência pública em `docs/evidencias/execucao-remota/cenarios/`. Verifica status e orçamento;
a resposta também precisa de revisão humana. Não reenviar tarefas incertas.
Para consultar uma tarefa existente, usar `--consultar UUID` em vez de cenário.
Cada cenário curto foi estimado em até US$0,10 AWS, sem garantia de teto de fatura;
esses cenários usam teto de até 0,05 USDC de teste por tarefa.
Outros pedidos podem ter teto maior, definido pelo usuário antes do envio.

## Custos

Código, testes simulados, build e synth locais: **US$0 em serviços AWS**.
Os recursos publicados cobram por chamadas/execução, armazenamento, backup e logs.
Não há NAT Gateway, máquina ligada continuamente, capacidade provisionada,
CloudFront ou nova chave KMS criada por esta stack. SQS também faz consultas
quando ocioso; não presumir custo zero apenas porque não há pedidos.

O teto USDC controla compras x402, não a fatura AWS. Os limites de turnos/tokens
do agente e a concorrência de um worker reduzem consumo, mas não constituem
um teto financeiro de US$20. O consumo de outros projetos da conta é separado.
Estimar pelo número de tarefas e tokens efetivamente esperados; a fatura AWS
dos testes não foi medida nesta validação.

Fontes: [Lambda](https://aws.amazon.com/lambda/pricing/),
[SQS](https://aws.amazon.com/sqs/pricing/),
[DynamoDB](https://aws.amazon.com/dynamodb/pricing/),
[Bedrock](https://aws.amazon.com/bedrock/pricing/),
[CloudWatch](https://aws.amazon.com/cloudwatch/pricing/).
