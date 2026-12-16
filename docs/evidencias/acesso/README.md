# Acesso remoto por convite

Validação realizada em 13/12/2026.

## Infraestrutura

- Cognito Lite com cadastro público desabilitado.
- Cliente sem segredo.
- API Gateway HTTP API com autorizador JWT.
- Lambda de sessão sem permissões de pagamento ou inferência.
- Logs de acesso sem inclusão do cabeçalho de autorização.

## Resultados observados

- Requisição sem token: HTTP 401 Unauthorized.
- Convite recebido por e-mail.
- Primeiro login exigiu a troca da senha temporária.
- Consulta autenticada retornou `autenticado: true` e o identificador do usuário.
- Texto do convite atualizado com o nome do repositório.

Senhas e tokens não foram incluídos nesta evidência.

## Validação local

- Pre-commit aprovado.
- 127 testes aprovados.
- CDK synth concluído.
- Aviso AwsSolutions-COG2 mantido: MFA não obrigatório nesta demonstração.

## Escopo desta etapa em 13/12/2026

O acesso remoto cobre a sessão autenticada.
O agente e as compras continuam em execução local.

Esse era o escopo na conclusão desta etapa. O fluxo posterior com agente e
pagamentos na AWS está nas [evidências remotas](../execucao-remota/README.md);
o estado atual está no [README do projeto](../../../README.md).

## Verificação posterior do mesmo pedido

[POST sem token e repetição autenticada](sequencia-35816ec8-ead6-4433-99ae-3a0f879fb644/README.md):
HTTP 401 sem item criado, conta convidada autenticada, tarefa em execução
e conclusão com teto e gasto zero. Essa rodada complementa o registro inicial.
