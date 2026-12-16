# Amplify Hosting

A interface é publicada por CLI no AWS Amplify Hosting, em `us-east-1`, no app
`dtj725jfv72oz`, branch `main`. Não há conexão com Git nem deploy automático.

URL: **https://main.dtj725jfv72oz.amplifyapp.com**.
Para usar, basta abrir o endereço e entrar com a conta convidada no Cognito.
Docker Compose e Node são necessários apenas para os respectivos fluxos locais.
O backend, o seller e a carteira KMS continuam na AWS; o login por convite e
a validação do access token nas rotas do buyer continuam obrigatórios.

## Publicar uma atualização

Com AWS CLI autenticada no perfil `luisfilipe`, Python 3 e o Node de `.nvmrc`:

```bash
source "$HOME/.nvm/nvm.sh"
nvm use
bash scripts/publicar_frontend.sh
```

O script instala pelo lockfile, executa os checks e os testes do frontend,
gera o build com `VITE_BUYER_API_URL=/api`, compacta o conteúdo de `frontend/dist`
na raiz do ZIP e inicia uma publicação manual. Use o comando impresso ao final
para acompanhar o job até `SUCCEED`. Uma publicação iniciada não é comprovação
de conclusão; em caso de falha, confira o job antes de criar outra.

`AMPLIFY_APP_ID`, `AMPLIFY_BRANCH`, `AWS_PROFILE` e `AWS_REGION` permitem selecionar
outro app previamente configurado. O script não cria o app nem altera suas regras.
As URLs temporárias de upload ficam em um diretório temporário privado, removido
ao sair; não devem ser copiadas para evidências ou logs.

## Configuração do app

App `WEB`, branch de produção `main`, ambos com build automático desabilitado.
As regras de rewrite HTTP 200, nesta ordem, são:

| Origem | Destino |
|---|---|
| `/api/<*>` | `https://c92i8asi3a.execute-api.us-east-1.amazonaws.com/<*>` |
| `/seller/<*>` | `https://iesmv4v8hj.execute-api.us-east-1.amazonaws.com/<*>` |

O proxy HTTPS mantém as chamadas no domínio da interface, como no Vite/Nginx
local. Não é necessário abrir o CORS do buyer para outras origens. O build inclui
`index.html`, `carteira.html`, créditos, fotos e fontes. Não configurar um fallback
que transforme respostas das APIs em HTML. Os identificadores Cognito e URLs
de APIs são configuração pública; nenhuma credencial AWS faz parte do build.

Consulte a documentação AWS de [publicação manual](https://docs.aws.amazon.com/amplify/hosting/userguide/manual-deploys.html)
e de [reverse proxy](https://docs.aws.amazon.com/amplify/hosting/userguide/redirect-rewrite-examples.html).
A hospedagem e o uso do backend podem gerar custos AWS. Publicar o frontend
não inicia compras x402 nem inferências; enviar pedidos reais pode fazê-lo.

Após publicar, conferir a página inicial, `/carteira.html`, os assets, o catálogo
gratuito em `/seller/catalogo/ofertas` e HTTP 401 em `/api/buyer/sessao` sem token.
Login e consultas reais devem ser conferidos com a conta convidada; nunca registrar
senhas, tokens ou assinaturas no repositório.
