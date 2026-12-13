# Preparação local da execução remota — extra 2

Validação local em 13/12/2026. Estes resultados não são evidência de deploy,
inferência real ou pagamento real do fluxo remoto.

Registro histórico do extra 2. A publicação posterior está documentada nas
[evidências reais do extra 3](execucao-remota.md).

## Resultados

- 239 testes aprovados na suíte completa.
- Mypy aprovado em 69 arquivos.
- Pacote Linux x86_64/Python 3.13 com aproximadamente 152,8 MiB descompactado
  e 54,9 MiB em ZIP, abaixo do limite de 250 MiB descompactados da Lambda.
- As três entradas importaram em Python isolado, sem dependências de desenvolvimento.
- As quatro stacks sintetizaram, com as exceções pontuais descritas no guia.
- O aviso de MFA do Cognito permanece visível. Há também aviso do CDK sobre
  a configuração padrão de referências fortes entre stacks.

## Cenários locais

- Seller via evento API Gateway: catálogos 200, rotas sem configuração 503 e
  três recursos pagos com anúncio 402 sem entrega dos dados protegidos.
- API autenticada: teto zero, rejeição de teto superior a 0,05, isolamento entre
  usuários e retorno 503 preservando a tarefa quando o envio à fila falha.
- Integração emulada API → SQS → worker → DynamoDB → consulta de resultado.
- Modelo Strands programado com transporte HTTP simulado: compras respeitam
  teto zero, 0,03 e 0,05; o backend informa gastos e bloqueios.
- Mensagem duplicada não repete agente ou compra. Lote com mensagem inválida
  não impede o processamento de outra mensagem válida.
- Reserva permanece comprometida após erro do agente; exceções internas não
  aparecem no resultado. Execução expirada é encaminhada para revisão.
- Comprovantes são persistidos antes da confirmação do orçamento e não se
  duplicam quando o mesmo comprovante é registrado novamente.
- Roles distintas para API, seller e worker; somente a role de pagamento
  possui permissão de assinatura na chave buyer.
- Pacotes antigos ou alterados bloqueiam a síntese até reconstrução.

## Reproduzir sem recursos AWS

```bash
uv sync --locked --dev
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -q
uv run --locked python scripts/empacotar_lambda.py
source "$HOME/.nvm/nvm.sh"
nvm use
cdk synth --no-lookups
```

O build baixa wheels quando necessário. Os testes usam Moto, Stubber,
modelo programado e transporte HTTP simulado; não chamam Bedrock/KMS reais.

## Pendente para o extra 3

Deploy manual, validação com Cognito real, teste de IAM/STS/KMS efetivo e
cenários reais com Haiku e pagamentos Base Sepolia. A interface segue pendente.
