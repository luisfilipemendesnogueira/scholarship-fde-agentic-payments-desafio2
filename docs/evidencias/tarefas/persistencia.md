# Persistência de tarefas e orçamento

## Implementação

- Tarefas identificadas por usuário e tarefa.
- Teto, reservas e gastos confirmados armazenados no DynamoDB.
- Escritas condicionais por versão impedem alterações concorrentes
  de ultrapassar o teto.
- Confirmações repetidas não duplicam gastos.
- Falhas com resultado incerto preservam os valores comprometidos.
- Estado inconsistente bloqueia a assinatura.

## Validação local

- 165 testes aprovados.
- Mypy aprovado em 52 arquivos.
- Ruff aprovado.
- CDK synth concluído.
- Testes do DynamoDB executados com Stubber e Moto, sem chamadas à AWS.
- Cenários incluem concorrência intercalada, recuperação por outra
  instância, teto zero, confirmação repetida e perda de resposta.

## Infraestrutura preparada

Tabela com cobrança por uso, recuperação para um ponto no tempo
e retenção dos dados ao excluir a stack.

## Limitações atuais

A tabela ainda não foi publicada na AWS.
O CLI continua usando orçamento em memória.
A implementação persistente será conectada ao worker remoto.
A reconciliação automática de pagamentos incertos ainda não foi implementada.
