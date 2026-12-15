# Instruções para agentes de código

## Projeto e leitura inicial

Esta é a demonstração individual de Agentic Payments, trilha Viagens.
Leia [README.md](README.md), [arquitetura](docs/arquitetura.md) e o guia da área
que será alterada. A interface local usa Cognito e o backend AWS; Docker Compose
também oferece seller local e ferramentas. Não confunda o seller local com o
seller usado pelo worker remoto.

- `buyer/`: agente, ferramentas, pagamentos, orçamento e tarefas autenticadas.
- `seller/`: API FastAPI, catálogos públicos e três serviços pagos.
- `frontend/`: React/TypeScript; testes em jsdom, sem exigir Chromium.
- `infra/`: CDK, políticas de deploy e testes da infraestrutura.
- `scripts/`: empacotamento, verificações e cálculos reproduzíveis.
- `docs/`: guias, análises e evidências por rodada.

## Regras funcionais e financeiras

- A demo usa x402 v2, esquema `exact`, Base Sepolia e USDC de teste.
  Mainnet aparece apenas na simulação econômica documentada.
- O backend controla o teto de cada tarefa. Zero desativa compras; chat e
  argumentos do modelo não podem aumentar o teto ou alterar a configuração de pagamento.
- Antes de assinar, validar rede, ativo, destinatário, preço e saldo disponível,
  descontando gastos confirmados e reservas pendentes. Preservar valores em
  unidades inteiras e usar Decimal para conversões monetárias.
- Reservar antes da assinatura; confirmar gasto somente após verificar a
  transferência esperada. Não repetir automaticamente pagamentos incertos nem
  liberar reservas sem reconciliação. Uma falha de transporte não prova que a
  transação ou criação de tarefa não ocorreu.
- Manter Cognito por convite, validação de access token nas rotas do buyer e
  isolamento das tarefas por usuário. Seller e ofertas são públicos; dados
  pagos exigem pagamento válido, sem login Cognito.
- Programação, preços, vagas e trajetos são simulados. Consulta não reserva
  ingresso. Orçamento de ingressos em BRL, teto x402 e custos AWS são separados.

## Segurança e evidências

Nunca gravar senhas, tokens, credenciais AWS, chaves privadas ou assinaturas
de pagamento em Git, prompts, imagens Docker, evidências ou logs. Usar KMS e
roles existentes; configuração `VITE_` é pública. Os arquivos `.env.example`
contêm valores fictícios; a configuração padrão da demo está no código/Compose.

JSON de execuções são evidências históricas: preservar pedidos, respostas,
identificadores, falhas e reservas. Novas rodadas usam diretórios próprios.
Não reclassificar uma falha antiga como sucesso após corrigir o código.
Atualizar os guias operacionais quando mudar comportamento ou comandos.

## Implementação e verificações

Use os lockfiles. Gerencie Python com uv e JavaScript com npm; use a versão
Node de `.nvmrc`. Não editar `uv.lock`, `package-lock.json` ou `requirements.txt`
manualmente. Após alterar dependências Python, executar o export documentado
no README. Preservar as entradas CLI/Lambda documentadas ou atualizar referências
e testes quando uma mudança de caminho for necessária.

Execute os checks adequados ao escopo. Para alterações de código Python:

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -q
```

Para frontend, com o Node da `.nvmrc`:

```bash
npm --prefix frontend run check
npm --prefix frontend test
npm --prefix frontend run build
```

Para documentação, conferir links locais e executar os hooks nos arquivos
alterados; não criar testes que apenas reproduzam texto do documento.
O [guia Docker](docs/guias/docker.md) traz comandos equivalentes nos containers.
Ao mudar código empacotado ou infraestrutura, regenerar o pacote Lambda e
executar `cdk synth --no-lookups` antes de propor deploy.

## Publicação e colaboração

Deploy AWS é **manual**, por CLI/IaC; workflows apenas verificam, testam e
constroem. Não adicionar deploy por CI/CD. O Compose não deve fazer deploy,
compras ou inferências ao iniciar.

Execute tarefas de custo real ou alterações externas dentro do escopo autorizado
pelo usuário; não incluir esses passos silenciosamente em checks locais.
Neste projeto, commit, push e PR ficam com o usuário, salvo instrução explícita
em contrário. Preserve alterações existentes e informe o que mudou, as
verificações feitas e qualquer limitação ainda aberta.
