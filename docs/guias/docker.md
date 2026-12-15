# Executar com Docker Compose

O Compose fornece a interface, o seller e um ambiente Python/Node para comandos
do buyer, validações e CDK. Não exige instalar Python, uv ou Node no computador.
Requer Docker com Compose **2 ou superior**, incluindo Compose 5.
Em WSL, habilite a integração do Docker Desktop.

## Abrir a aplicação

Na raiz de um clone do repositório:

```bash
docker compose up -d --build
docker compose ps
```

- Interface: **http://localhost:5173**.
- Seller local: **http://localhost:8000/docs**.
- Saúde do seller: **http://localhost:8000/health**.

Não precisa criar `.env`. O arquivo [.env.example](../../.env.example) contém
as opções com valores fictícios: para outro ambiente, copie para `.env` e
substitua os exemplos pelos identificadores reais. Para mudar somente uma porta
na demo, use uma variável no comando, sem copiar os exemplos fictícios.
Se uma porta já estiver ocupada, encerre
seu servidor anterior ou use, por exemplo, `FRONTEND_PORT=5174 docker compose up -d`.

A interface é um build React servido pelo Nginx, com `/api` encaminhado por
HTTPS ao **buyer já publicado na AWS**. O token continua sendo validado pela
API; o proxy não cria contexto autenticado nem registra o cabeçalho Authorization.
O login Cognito acontece no navegador. Não há senha padrão.

O seller local é independente: abrir o chat continua usando o worker e o seller
da AWS. Não há conexão automática entre o chat remoto e o seller do computador.
Cognito, Bedrock, KMS, API Gateway, SQS e DynamoDB continuam sendo serviços AWS;
não são substituídos por emuladores ou serviços sem autenticação.

Subir o Compose não dispara tarefas do agente ou pagamentos. O healthcheck
do seller acessa apenas `/health`; o middleware pode consultar o facilitador
externo ao inicializar. Enviar pedidos pelo chat usa AWS e pode gerar custos,
inclusive com teto zero. As compras continuam em USDC de teste na Base Sepolia.

Para logs e parada:

```bash
docker compose logs --tail 50 frontend seller
docker compose down
```

As imagens não incluem credenciais, `.env`, `.aws`, `.git`, caches ou a `.venv`
da máquina. As dependências Python e JavaScript vêm dos respectivos lockfiles.
As imagens base usam tags de versão; não são fixadas por digest.

## Desenvolvimento da interface

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Usa Vite na mesma porta 5173, com atualização das alterações em `frontend/src`
e `frontend/public`, montadas somente para leitura. Alterar dependências,
configuração do Vite ou Dockerfile exige reconstruir a imagem.
Para voltar ao build estático, execute `docker compose up -d --build`.

Para testar no celular da mesma rede:

```bash
FRONTEND_BIND=0.0.0.0 docker compose up -d --build
```

Abra `http://IP_DO_COMPUTADOR:5173`. A conexão com o buyer passa pelo proxy,
sem precisar acrescentar o IP ao CORS. Firewall e rede do WSL precisam permitir
o acesso; a publicação padrão fica restrita a `127.0.0.1`.

## Comandos Python e testes

O serviço `tools` é opcional e não inicia em segundo plano. Ele monta o
repositório para ler fontes atuais e salvar evidências e pacotes no host.
Usa o ambiente Python instalado em `/opt/venv`, separado da `.venv` local.
Os exemplos pressupõem UID/GID 1000; configure `LOCAL_UID` e `LOCAL_GID` conforme
`id -u` e `id -g` se sua conta tiver outros números.

```bash
docker compose build tools
docker compose run --rm tools
docker compose run --rm tools ruff check .
docker compose run --rm tools mypy
docker compose run --rm tools python scripts/avaliar_baseline.py
docker compose run --rm tools python scripts/calcular_viabilidade.py --salvar
```

O comando sem argumento roda a suíte pytest simulada, sem chamar AWS.
Para check, testes e build da interface:

```bash
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps frontend npm run check
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps frontend npm test
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps frontend npm run build
```

Os artefatos desse build de frontend ficam no container temporário. O build
estático usado para servir a aplicação é produzido pelo Dockerfile.

## Comandos que acessam AWS

Somente o override `compose.aws.yaml` disponibiliza os perfis locais ao serviço
`tools`, montando `~/.aws` **somente para leitura**. Esse diretório não entra
nas imagens. Autentique-se antes pelo SSO/CLI no host; renove o login no host
quando expirar. Perfis que dependem de programas externos via `credential_process`
exigem que esses programas também existam no container.

```bash
docker compose -f compose.yaml -f compose.aws.yaml run --rm tools \
  python scripts/validar_bateria.py \
  --executar --email SEU_EMAIL_CONVIDADO --orcamento-usd 1 \
  --pasta docs/evidencias/baterias/docker --cenario 01-gratuito
```

A senha Cognito é solicitada no terminal, sem ser gravada. Esse comando real
cria tarefa e gera custo AWS; não é executado ao subir o Compose.

### Buyer CLI e seller, ambos locais

O comando abaixo executa o agente CLI no container, com o seller também no
Compose. O override compartilha a rede do seller, permitindo usar loopback sem
relaxar a validação de HTTPS para sellers remotos. Bedrock, KMS, RPC e facilitador
continuam externos; o orçamento da CLI é em memória.

```bash
docker compose up -d seller
docker compose -f compose.yaml -f compose.aws.yaml -f compose.local-buyer.yaml run --rm tools \
  python -m buyer.executar --teto 0 \
  --pedido "Liste as atrações de natureza em Ipatinga usando somente o catálogo gratuito."
```

O perfil de inferência esperado pelo CLI é `luisfilipe`; compras usam o perfil
`desafio2-pagamento`, conforme a configuração existente. Teto zero evita compras,
mas ainda gera inferência paga. A API de tarefas autenticada e o processamento
SQS usados pelo chat permanecem na AWS; o comando CLI não os substitui.

## Empacotamento e deploy manual

O container de ferramentas inclui CDK e Node. Gere o ZIP e o synth sem instalar
essas ferramentas no host:

```bash
docker compose run --rm tools python scripts/empacotar_lambda.py
docker compose run --rm tools cdk synth --no-lookups
```

`build/lambda` e `cdk.out` ficam no repositório montado. O empacotamento baixa
wheels do lock e verifica os imports isolados das entradas Lambda.
Após revisar o diff, o deploy pode ser feito manualmente pelo mesmo ambiente:

```bash
docker compose -f compose.yaml -f compose.aws.yaml run --rm tools cdk diff --profile luisfilipe
docker compose -f compose.yaml -f compose.aws.yaml run --rm tools \
  cdk deploy luis-filipe-mendes-nogueira-desafio2-execucao \
  --profile luisfilipe --outputs-file cdk.out/execucao-outputs.json
```

O Compose não publica nem altera recursos AWS automaticamente e não adiciona
deploy por CI. A infraestrutura de produção continua sendo Lambda/CDK; não
é necessário migrá-la para ECS para usar Docker no desenvolvimento local.

Referências: [uv em Docker](https://docs.astral.sh/uv/guides/integration/docker/)
e [Nginx sem root](https://github.com/nginx/docker-nginx-unprivileged).
