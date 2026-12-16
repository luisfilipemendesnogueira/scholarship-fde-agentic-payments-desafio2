# Capturas — pagamento humano com MetaMask

A página roda em localhost e usa o seller AWS, com x402 v2 e USDC de teste
na Base Sepolia. Não houve deploy nesta etapa.

| Imagem | Origem e conteúdo |
|---|---|
| [01 — Login obrigatório](01-login-obrigatorio.png) | Capturada no Chromium pela automação: acesso direto a `/carteira.html` exige login Cognito. |
| [02 — Tela após login](02-metamask-apos-login.png) | Capturada no Chromium: interface autenticada; a extensão não estava disponível nessa sessão de captura. |
| [03 — Cotação sem pagamento](03-oferta-agenda-sem-pagamento.png) | Capturada no Chromium: agenda a 0,01 USDC de teste, sem assinatura ou pagamento pela automação. A parte inferior do painel fica fora da viewport. |
| [04 — Agenda confirmada com MetaMask](04-agenda-metamask-confirmada.png) | Captura enviada pelo usuário após realizar a consulta: carteira conectada, saldo 19,99, gasto 0,01 USDC de teste, link do comprovante e sessões entregues. |

## Consulta confirmada pelo usuário

A imagem 04 mostra “Consulta confirmada”, gasto de **0,01 USDC de teste**
e dados de **agenda**, incluindo horários 14h30/16h30 e preço de referência
R$30. O seletor do formulário está em **Bilheteria · 0,03 USDC**, mas o resultado
visível é da consulta anterior de agenda. Portanto, esta imagem não é evidência
de compra de bilheteria.

A imagem foi copiada sem edição do arquivo enviado pelo usuário, com nome
padronizado. O navegador dessa captura não foi identificado. O hash exibido
não foi transcrito a partir dos pixels nem verificado novamente na blockchain
nesta organização dos arquivos. A aprovação foi feita pelo usuário, não pela
automação. A captura não mostra senha, chave privada ou assinatura de pagamento.

## Registros da captura automatizada

- [URL e horário](captura.json).
- [Texto da tela de cotação](tela-consulta.txt).
- [Hashes das imagens](manifesto.json).

As imagens 01–03 foram feitas antes da captura enviada pelo usuário; a ausência
da extensão naquelas telas não foi alterada para representar uma conexão.
O fluxo e os limites estão no [guia MetaMask](../../../guias/metamask-local.md).
A hospedagem da página na AWS continua fora desta implementação local.
