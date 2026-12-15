# Validação do ambiente Docker Compose

Verificação local em 15/12/2026, com Docker 29.9.3 e Compose 5.7.1.
As imagens foram construídas a partir dos lockfiles do projeto.

## Resultados

| Verificação | Resultado |
|---|---|
| Compose padrão, desenvolvimento e overrides AWS/CLI local | Configuração válida. |
| Frontend Nginx | HTTP 200 em `/` e `/healthz`; container saudável em localhost:5173. |
| Frontend Vite | HTTP 200 em `/` no teste temporário em localhost:5174. |
| Proxy nos dois modos | `/api/buyer/sessao` sem token retornou HTTP 401. |
| Seller | `/health` e catálogo retornaram 200; container saudável em localhost:8000. |
| Agenda sem pagamento | HTTP 402, x402 v2, Base Sepolia, 10.000 unidades. |
| Bilheteria sem pagamento | HTTP 402, x402 v2, Base Sepolia, 30.000 unidades. |
| Mobilidade sem pagamento | HTTP 402, x402 v2, Base Sepolia, 20.000 unidades. |
| Buyer CLI com rede do seller | URL loopback validada; GET `/health` respondeu `{"status":"ok"}`. |
| Pytest dentro de `tools` | 311 testes aprovados. |
| Ruff dentro de `tools` | Aprovado. |
| Mypy dentro de `tools` | Aprovado em 99 arquivos. |
| Frontend dentro do container de desenvolvimento | Checagem aprovada; 24 testes aprovados; build concluído. |
| Empacotamento Lambda dentro de `tools` | Imports isolados aprovados; ZIP 54,9 MiB, descompactado 152,8 MiB. |
| CDK synth dentro de `tools` | Quatro stacks sintetizadas sem lookup ou deploy; avisos conhecidos de MFA e referências entre stacks. |

O teste de frontend continua usando jsdom, sem Chromium. Foram mantidos os
avisos conhecidos de event loop do Mangum e diretivas `use client` do Lucide.
O Vitest também avisou que não podia criar seu cache opcional em `node_modules`;
continuou sem cache e os 24 testes passaram.

## Limites

Não houve login real Cognito, nova tarefa do agente, inferência, pagamento ou
deploy AWS nesta validação. O teste de proxy sem token acessou a API AWS,
que pode registrar requisição e custo de API/logs, sem executar o buyer.

A montagem opcional de credenciais e o deploy autenticado estão documentados,
mas não foram executados para esta mudança. O teste do buyer local validou a
conectividade com o seller, não uma nova compra ou execução do modelo.

O build estático e o seller foram deixados ativos nas portas 5173 e 8000.
O container temporário de desenvolvimento foi removido após o teste.
As evidências de compras e bloqueios do desafio permanecem nas suas rodadas
originais; esta validação não as substitui.

## Reprodução

Consultar o [guia Docker Compose](../guias/docker.md) para construir, iniciar,
testar e executar manualmente ferramentas e comandos AWS.
