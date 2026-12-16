# Mesmo pedido: sem token e autenticado

Teste real na AWS em 15/12/2026, horário de Brasília (16/12 em UTC),
com conta Cognito convidada e confirmada. Não houve deploy.

## Sequência observada

1. O pedido exclusivo ainda não existia: zero itens em leitura consistente do DynamoDB.
2. `POST /buyer/tarefas` sem `Authorization`: **HTTP 401**.
3. Nova leitura consistente e paginada: **zero itens** com esse pedido.
4. Login Cognito e `GET /buyer/sessao`: **HTTP 200**, usuário correspondente
   à conta confirmada consultada pelo operador.
5. Repetição do **mesmo corpo JSON**, com access token somente em memória:
   tarefa criada e identificador recebido.
6. Consultas GET registraram **`pendente`/`em_execucao`** conforme o registro;
   o [snapshot em execução](em-execucao.json) comprova o processamento.
7. Tarefa concluída: resposta **Parque Ipanema**, gasto e reserva zero.
   A consulta final encontrou um item para o pedido, criado após autenticação.

Tarefa: `ea5df194-36ca-4f06-9915-3c4325e6dee3`.

O [registro completo](registro.json) preserva pedido, teto, horários, códigos
HTTP, estados observados e resposta final. O teto foi definido em **zero** no
corpo de criação, fora do chat. Foi enviada uma única tarefa autenticada, sem
retry de POST. O teste gera custo de inferência AWS, mesmo sem compras.

## Reprodução e limites

A [fonte do verificador](verificador-fonte.txt) é armazenada como texto para
execução manual pelo operador. Requer perfil AWS autorizado para consultar a
conta convidada e a tabela; o login pede a senha com `getpass`. Não imprimir
ou salvar o token. Uma nova execução cria outra tarefa e tem custo AWS.

A ausência do pedido após o 401 comprova que ele não foi persistido naquele
momento. A autenticação JWT no API Gateway bloqueia a integração sem token;
a [verificação anterior](../../capturas/2026-12-15/10-post-sem-token.json)
complementa a evidência com configuração JWT e observação dos logs. Não há
rastreio blockchain por tentativa não autenticada. Neste teste, o teto zero,
a ausência de comprovantes e os gastos/reservas zerados também impedem
apresentá-lo como uma compra paga.

Senhas e tokens permaneceram somente em memória e não integram as evidências.
