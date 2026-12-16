# Pagamento humano em localhost

Esta página permite comprar uma consulta usando **sua própria MetaMask**,
após entrar com sua conta convidada no Cognito. O login protege a navegação
da aplicação; cada pagamento continua exigindo sua aprovação na MetaMask.
O agente com KMS permanece no fluxo do chat. Ambos compram
nas mesmas rotas x402 v2 do seller remoto, em **Base Sepolia**, com USDC de teste.
A página é local e não usa CloudFront nem adiciona recursos AWS.

## Abrir

```bash
docker compose up -d --build frontend
```

Abra **http://localhost:5173/carteira.html** no navegador do computador com a
extensão MetaMask instalada. O acesso direto mostra a tela de login. Depois de entrar, o botão
**Consultar com minha MetaMask** na navegação usa a mesma sessão do chat,
sem abrir outra aba ou pedir a senha novamente. A sessão fica somente em
memória; recarregar exige novo login. Sair ou expirar a sessão fecha o acesso
à tela; se expirar durante uma assinatura, o pedido pago não é enviado.
 Para desenvolvimento: `npm --prefix frontend run dev` ou o serviço
`frontend-dev` do Compose, em `http://localhost:5174/carteira.html`.

Vite e Nginx encaminham `/seller` para a API HTTPS existente na AWS. O proxy
não encaminha credenciais Cognito ao seller. As rotas x402 do seller continuam
públicas para outros clientes, conforme o enunciado; o login é uma proteção
da interface, não uma exigência nova no protocolo de pagamento. Não precisa de perfil AWS no browser.
Os exemplos `.env` continuam com valores fictícios; a demo usa os padrões do código.

## Fazer uma compra

1. Conecte a MetaMask. O botão pede permissão de conta; ao reconectar, confirme
   novamente a conta que será usada para assinar. A página solicita acesso ao endereço público e oferece
   selecionar/adicionar **Base Sepolia** (chain ID 84532).
2. Solicite **USDC / Base Sepolia** no [faucet da Circle](https://faucet.circle.com/),
   informando o endereço da sua MetaMask, não a carteira KMS do agente.
   Para exibir o saldo também na extensão, use **Mostrar USDC de teste na MetaMask**
   e aceite a inclusão do token. Isso não movimenta fundos.
3. Escolha agenda (0,01), bilheteria (0,03) ou mobilidade (0,02 USDC de teste)
   e informe os parâmetros. Os horários de saída são de Brasília.
4. Clique em **Conferir preço · sem pagamento**. É somente um GET sem assinatura:
   recebe HTTP 402, valida a oferta e mostra preço e destinatário.
5. Confira os dados e clique em **Aprovar pagamento na MetaMask**. A extensão
   pede uma autorização EIP-712 para o valor exato. Você decide aprovar ou cancelar.
6. Após a liquidação, a página verifica o recibo on-chain e mostra o recurso,
   o gasto e o comprovante no explorador.

O catálogo público mostra cobertura e atualização. A mobilidade cobre os pares
publicados e seus inversos, com carro, ônibus, bicicleta ou caminhada; mesma
atração não deve gerar compra de trajeto. Consultas não reservam ingressos.

A carteira desta tela e seu saldo são independentes do teto por tarefa do agente.
Cada aprovação humana autoriza somente o preço exato mostrado. A página não
inicia inferências no Bedrock; consultas reais ainda usam API/Lambda na AWS.

## Pagamento sem confirmação

A aprovação faz **um único envio pago**, sem retry automático. Rede, USDC,
destinatário, preço, conta e saldo são verificados antes de assinar. A cotação
expira após dois minutos. Mudança de conta/rede invalida a conexão e a cotação.

Um marcador pendente guarda somente conta, serviço, valor, nonce e data em
`localStorage`. Não armazena assinatura ou payload. Web Locks impede duas
compras simultâneas da mesma conta em abas desta origem. Isso não impede uma
compra separada em outro navegador ou origem/porta.

Se o envio ficar incerto, a pendência é mantida mesmo após recarregar a página.
Não repita a compra e não apague os dados do site. Consulte o histórico da
carteira e informe o hash no painel de reconciliação. Só um recibo com `Transfer`
para o seller no valor exato e `AuthorizationUsed` para o mesmo nonce confirma
essa autorização. Reconciliar não envia pagamento nem recupera automaticamente
o recurso perdido; solicite revisão ao operador quando necessário. Não há botão
para liberar um pagamento incerto sem conferir sua liquidação.

Os erros anteriores ao envio distinguem recusa, solicitação já aberta, conta
não autorizada e assinatura não suportada. Falhas desconhecidas mostram apenas
a etapa, sem imprimir mensagens completas da carteira ou assinaturas.

Se a assinatura for cancelada antes do envio, não há pedido pago e o marcador
local é removido. Nenhuma chave privada ou frase de recuperação é solicitada.

## Validação e limite da entrega

Os testes do frontend usam jsdom, RPC simulado e uma conta efêmera para conferir
a assinatura. Cobrem ofertas adulteradas, rede/saldo incorretos, cancelamento,
falha de transporte, bloqueio de repetição, recibo e reconciliação. Não executam
pagamentos reais. O usuário já registrou uma compra de agenda na extensão,
com gasto e dado recebido, conforme a evidência manual abaixo. A captura não
comprova todos os cenários da extensão, como cancelamento e reconciliação;
esses comportamentos têm cobertura automatizada com simulações.

Esta implementação em localhost **não conclui a parte de hospedagem AWS do
opcional** do enunciado. Não houve deploy nesta tarefa. A rede de pagamento
continua sendo Base Sepolia; não é necessário executar uma blockchain local.

Referências: [x402 para buyers](https://docs.x402.org/getting-started/quickstart-for-buyers)
e [MetaMask — conexão no navegador](https://docs.metamask.com/metamask-connect/supported-platforms/).

## Evidência manual

O usuário registrou uma [consulta de agenda confirmada com MetaMask](../evidencias/metamask-local/capturas-2026-12-16/04-agenda-metamask-confirmada.png),
com gasto de 0,01 USDC de teste e dado recebido. O [índice das capturas](../evidencias/metamask-local/capturas-2026-12-16/README.md)
explica a diferença entre o seletor atual de bilheteria e o resultado anterior
de agenda, além da origem de cada imagem.
