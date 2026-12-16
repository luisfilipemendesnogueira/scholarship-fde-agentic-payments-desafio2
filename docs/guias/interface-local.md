# Interface local — Viagens no Vale do Aço

Para usar sem instalação local, abra o [site no Amplify Hosting](amplify.md).

Para executar sem instalar Node no host, use o [guia Docker Compose](docker.md).

React e TypeScript com Vite. A aplicação abre em uma tela de login própria e,
após autenticar, mostra um chat de agente de viagens. Mantém a base visual do
[Cerebro X-Men](https://github.com/luisfilipemendesnogueira/Cerebro_X-Men):
fonte Inter, fundo #161719, amarelo #ffd000 e cartões escuros. Os botões
principais usam cor sólida: amarela no tema escuro e azul no tema claro.
Os estilos de origem estão identificados em `frontend/src/styles/cerebro.css`.
Destinos e informações do projeto ficam como áreas secundárias da navegação.

O seletor de tema oferece modo claro e escuro; a preferência fica no navegador.
O chat persiste suas conversas na AWS. A tela MetaMask também mantém pendências
e histórico financeiro em `localStorage`, sem credenciais, assinaturas ou payloads
de pagamento. Todas as áreas da aplicação, inclusive destinos e MetaMask, exigem login.

As fotografias são das atrações reais. Parque Ipanema e Centro Cultural Usiminas
usam imagens do Wikimedia Commons; Usipa, Fundação Aperam, Tijota, Cachoeira Bela
Vista, Pico do Ana Moura, Parque das Cachoeiras e Serra dos Cocais usam os arquivos
fornecidos pelo responsável pelo projeto. Os créditos e a origem estão em
`/creditos.html` e `frontend/src/data/photos.json`. Para os arquivos fornecidos,
autoria e licença não foram informadas; eles não herdam os créditos das fotos
anteriores. Atrações sem fotografia identificada mostram um espaço neutro com
o nome, sem imagem inventada.
A fonte Inter é servida localmente, com sua licença em `public/`.

A Usipa está no catálogo do seller e na lista editorial de cartões em
`frontend/src/data/catalog.ts`, na categoria Lazer. A nova foto aérea é servida
localmente como `/images/usipa.jpg`. As sete fotos fornecidas foram preparadas
como JPEG para web, com dimensões máximas de 1600 × 1200 e menos de 480 KiB por
arquivo, sem alterar os originais em Downloads. A foto da Serra dos Cocais
também é usada no fundo da página. A programação continua fictícia.
Ao incluir destinos, atualize também essa lista do frontend; publicar apenas o
seller não cria um cartão. No frontend de produção em Docker, reconstrua com
`docker compose up -d --build frontend` para disponibilizar a alteração na tela.

## Abrir no computador

Na raiz do repositório:

```bash
source "$HOME/.nvm/nvm.sh"
nvm use
npm --prefix frontend ci
npm --prefix frontend run dev
```

Abrir **http://localhost:5173**. Não precisa de Docker, Chromium, perfil AWS no
navegador nem servidor seller local. O backend já publicado continua sendo usado.
O Vite encaminha `/api` para a API buyer; o Cognito é acessado por HTTPS.

Não é necessário criar `.env`: o ambiente de demonstração é o padrão.
Para outro ambiente, copiar `frontend/.env.example` para `frontend/.env.local`
e substituir os valores fictícios pelos identificadores públicos e pela URL
do ambiente desejado. Nunca colocar credenciais AWS,
chaves privadas ou senhas em variáveis `VITE_`, pois são públicas no build.

## Computador e celular

No desktop, o chat fica entre a navegação e o painel de orçamento. No celular,
a conversa ocupa a tela, com menu e orçamento recolhíveis. A tela de login,
o campo de mensagem e o carrossel também se adaptam à largura disponível.
A preferência por movimento reduzido é respeitada. Para conferir no próprio PC,
usar a simulação de dispositivo nas ferramentas do seu navegador.

Para abrir em um celular na mesma rede, encerrar o servidor local e executar:

```bash
cd frontend
npm exec vite -- --host 0.0.0.0 --port 5173 --strictPort
```

No celular, acessar `http://IP_DO_COMPUTADOR:5173`, usando o endereço da rede
local do computador. `localhost` no celular aponta para o próprio celular.
O proxy evita exigir mudanças no CORS da AWS para cada IP de teste.
Em WSL, a rede e o firewall do Windows podem exigir configuração adicional
para aceitar conexões de outros dispositivos; localhost no PC não depende disso.

## Fluxo

1. Entrar com o e-mail convidado e a senha atual ou temporária do Cognito.
   No primeiro acesso, a tela solicita uma nova senha conforme a política do pool.
2. Escrever uma mensagem ou escolher um dos exemplos do chat.
3. Definir o teto do novo pedido em USDC de teste, usando vírgula
   ou ponto e até seis casas decimais, por exemplo `1,025001`.
   O orçamento para ingressos em reais deve estar na mensagem.
4. Clicar em “Enviar” ou usar Enter; Shift + Enter insere uma nova linha.
   O envio inclui `pedido` e `teto` como texto e os identificadores e campos de
   contexto da conversa descritos no [guia remoto](execucao-remota.md#conversas-persistentes).
5. A resposta aparece na conversa. A tarefa é acompanhada por GET a cada três
   segundos, sem simular transmissão de tokens ou passos internos do modelo.
6. Continuar a conversa ou iniciar uma nova. Cada resposta mantém seus gastos,
   comprovantes e opção de baixar o JSON daquele pedido.

**Cada envio cria um pedido com teto próprio.** O campo `pedido` inclui contexto
textual das últimas quatro respostas concluídas, limitado a 8.000 caracteres,
sem cortar a mensagem atual. A interface mostra o gasto de cada pedido e a soma
confirmada da conversa. Um novo envio não altera o teto de um pedido anterior.
Não existe um teto agregado da conversa imposto pelo backend; a autorização
financeira do backend continua sendo por tarefa. O contexto textual também não
substitui o cache de consultas ou garante atualidade de vagas e preços.

Os chats e o histórico ficam salvos na conta, na AWS. As abas aparecem abaixo
de “Sobre o projeto”; cada uma tem a própria lixeira à direita. “Nova conversa”
cria um chat vazio e não dispara o agente nem uma compra. Ao reabrir um chat,
o contexto usa somente as mensagens desse histórico, e as tarefas são consultadas
pelos identificadores existentes, sem repetir POST de compra.

Apagar um chat remove seus metadados e mensagens do histórico disponível na
interface. Não cancela tarefas em execução, não movimenta fundos e não apaga
reservas ou comprovantes do registro financeiro das tarefas. Esses registros
continuam vinculados ao dono para revisão operacional. Em uma exclusão que
falhou, a lixeira permite tentar concluir a limpeza; novos pedidos não podem
ser associados ao chat marcado para exclusão.

Ao excluir o chat aberto, o painel limpa o último pedido e seu aviso de reserva;
o identificador de retomada também é removido da sessão local. O teste de exclusão
cobre conversas com reserva pendente. Isso não libera nem apaga o registro financeiro
no servidor: uma autorização enviada pode liquidar mesmo após excluir o chat.
O aviso se refere ao pedido exibido, não a uma reserva de ingressos. Para recuperar
uma tarefa sem chat, use seu identificador em “Acompanhar pedido”; se não o tiver,
o operador precisa localizar o registro no DynamoDB e conferir a liquidação,
sem reenviar a compra. Não há liberação automática de pagamentos incertos.

Login e expiração da sessão não apagam os chats. O último chat aberto fica
identificado no `sessionStorage`, separado por usuário; o conteúdo fica no
servidor. Um marcador de envio sem confirmação também fica nessa sessão local:
reabrir o chat recupera a tarefa registrada sem repetir a compra. Se o envio
ainda não puder ser confirmado, novos envios naquele chat continuam bloqueados.
Após o login, navegar nos destinos não envia mensagens; ao escolher uma atração, o texto é
preenchido no chat e o teto sugerido é zero.

O carrossel de destinos pode ser arrastado horizontalmente com o mouse. No
celular, deslize com o dedo; a rolagem vertical continua disponível. Indicadores
e botões de navegação acompanham a página, e as setas do teclado também funcionam
quando o carrossel está em foco. Arrastar não aciona “Consultar no catálogo”.

## Saldo da carteira e teto digitado

O painel mostra o saldo de **USDC de teste na Base Sepolia** da carteira
compartilhada do comprador, com seis casas decimais, horário da consulta e link
para o endereço público. Não é uma carteira individual de cada convidado nem
uma estimativa em reais ou dólares. ETH e outros ativos não entram nesse saldo.

O saldo é consultado após o login, quando uma tarefa acompanhada termina e
automaticamente a cada 30 segundos enquanto a aba está visível. Ao voltar
para a janela, ele também pode ser atualizado, respeitando um intervalo mínimo
de 15 segundos entre atualizações automáticas. O botão “Atualizar saldo da carteira”
permite consultar novamente. Não há compras, assinaturas ou inferências nessa atualização.
Falha na consulta mostra indisponibilidade, sem transformar erro em saldo zero;
se houver uma consulta anterior, ela fica identificada como último saldo.

A consulta usa a rota autenticada `GET /buyer/carteira`, que lê o saldo pelo RPC
da rede. Não assina, movimenta fundos, cria tarefa ou executa o modelo. Requisições
da API/Lambda podem gerar custo AWS; a consulta não é uma compra x402.
O saldo mostrado pode mudar com outras tarefas da carteira compartilhada e não
garante fundos para uma compra futura.

O campo aceita valores acima de 0,05 USDC: você escolhe o teto por pedido.
Valores negativos, com mais de seis casas ou em notação científica impedem o envio. A vírgula
é convertida em ponto antes do JSON; o backend continua validando o limite.
Apagar o campo não significa autorizar teto zero: é necessário digitar `0`.

Saldo da carteira, teto por tarefa, gasto da conversa e disponível após reservas
são informações distintas. Aumentar o saldo não altera o teto de um pedido em
andamento; editar o campo só configura o próximo pedido. O painel do pedido
anterior continua mostrando o teto confirmado pelo servidor.

A [validação desta atualização](../evidencias/deploy/teto-livre-usipa-2026-12-16.json)
registra o backend publicado e a interface servida localmente, sem novas compras
ou inferências.

O único limite superior de representação é 9.007.199.254,740991 USDC
(2^53 − 1 unidades), para manter inteiros exatos no JSON e no JavaScript.
Frontend e backend rejeitam valores acima disso, sem arredondar. O valor padrão
continua 0,05; não é um limite de gasto obrigatório.

Para a nova consulta de saldo funcionar na AWS, é necessário regenerar o pacote
e fazer deploy manual da stack de execução, que adiciona a rota e sua permissão
de invocação. A API não recebe permissões novas de KMS, inferência ou assinatura.
Depois reconstrua a interface (`docker compose up -d --build frontend`).
A [verificação desta publicação](../evidencias/deploy/carteira-teto-destinos.json)
registra os hashes publicados, a proteção JWT e o build servido localmente.
Não inclui login Cognito real nem conferência visual do gesto em um navegador.

Senhas, sessão de desafio e access token ficam apenas na memória da aba.
Não há refresh token persistido. Ao atualizar ou expirar a sessão, entrar
novamente. A API confirma a identidade em `/buyer/sessao` antes de liberar o fluxo.
Sair limpa a sessão local e solicita `GlobalSignOut`; se a rede falhar nessa
solicitação, o token remoto ainda fica sujeito à própria expiração.

O último identificador de tarefa fica no `sessionStorage`, separado por usuário.
Depois de entrar novamente, ele permite consultar o resultado sem criar outra
tarefa; a interface pode associar esse pedido a um chat para recuperar o histórico
da versão anterior. “Opções do agente”, no cabeçalho do chat, abre uma janela
que aceita um identificador existente em “Acompanhar pedido” e informa
os quatro meios de transporte disponíveis. O usuário deve pedir o transporte
no texto; o modelo não recebe opções para alterar configuração de pagamento.

## Falhas e custos

- Um clique repetido não cria outra tarefa enquanto o envio está em andamento.
- Durante uma tarefa pendente, pedido e teto ficam bloqueados.
- HTTP 503 com identificador é seguido por GET dessa tarefa, sem repetir POST.
- Falha de rede no envio pode ter criado uma tarefa. A tela bloqueia novo envio
  e orienta verificar o estado antes de tentar de novo. Não há chave de
  idempotência global de criação no backend. O identificador de envio ajuda a
  localizar a mensagem, mas o frontend não promete deduplicação global de POST.
- Sessão expirada exige login e retoma a consulta pelo mesmo identificador.
- Reserva pendente do agente é destacada. O chat não libera nem reconcilia essas
  reservas; usa o estado financeiro confirmado pelo backend. A conferência da
  página MetaMask trata somente autorizações da carteira do visitante.
- Depois de aproximadamente 11 minutos de acompanhamento, é necessário clicar
  para consultar a mesma tarefa novamente; isso não cancela a execução na AWS.
- Resposta Markdown não executa HTML nem carrega imagens externas do modelo.
- Os destinos visíveis são um espelho editorial do catálogo inicial. Vagas,
  horários, preços e trajetos dependem das consultas do agente e são simulados.

Rodar a interface, build e testes simulados não usa AWS. Enviar pedidos reais
gera custo Bedrock e outros serviços AWS, mesmo quando o teto USDC é zero.
As consultas x402 pagas também consomem os USDC de teste autorizados pelo teto.
Nenhum recurso novo é publicado na AWS por esta implementação da interface.

## Verificações

```bash
npm --prefix frontend run check
npm --prefix frontend test
npm --prefix frontend run build
```

Os testes usam Vitest, jsdom, Testing Library e HTTP simulado: não abrem navegador,
não pedem senha real e não chamam AWS. Cobrem login, troca de senha temporária,
teto zero, bloqueio, comprovantes, retomada, erros, contexto entre mensagens,
total da conversa, Enter/Shift+Enter, prevenção de envio repetido, teto digitado,
saldo da carteira e eventos de arrasto. O gesto nativo de toque e a aparência
devem ser conferidos em um navegador real pelo usuário; jsdom não emula física de rolagem.
A CI executa esses checks com `npm ci` e lockfile versionado.

## Rastreio e apresentação

Cada resposta inclui um rastreio do pedido baseado em consultas confirmadas,
comprovantes, bloqueios e reservas fornecidos pelo backend. Uma reserva pendente
nunca aparece como pagamento confirmado. O rastreio não inventa chamadas de
catálogo, ordem temporal ou etapas internas do modelo; é um resumo dos registros
disponíveis, não transmissão de ferramentas em tempo real.

Preços em reais, horários e valores em USDC no texto são destacados em negrito
sem alterar os dados ou executar HTML do modelo. O painel direito resume carteira,
orçamento e total do chat, com layout compacto e sem rolagem própria. Os detalhes
ficam na resposta e as opções avançadas em uma janela. “Sobre o projeto” centraliza
texto, imagem e botão. A conferência visual nas alturas de tela e dispositivos
da apresentação continua necessária; jsdom não mede geometria ou gestos reais.

A interface foi testada manualmente pelo usuário com login e pedidos reais;
os resultados de testes automatizados estão na [validação Docker](../evidencias/docker.md).
Esses testes usam jsdom e não comprovam aparência ou interação em todos os
dispositivos. A conferência final em computador e celular e as capturas para
apresentação continuam separadas. O backend tem [evidências reais na AWS](../evidencias/baterias/entrega-final/README.md).

## Ajustes de orçamento no buyer

As ferramentas fornecem teto, gasto, reserva e disponível em unidades inteiras
e também como strings USDC com seis casas decimais, calculadas por `Decimal`.
O controle financeiro e os registros de bloqueio continuam em unidades inteiras.
O prompt orienta usar esses valores prontos e os tempos fornecidos pela
mobilidade, permitindo calcular antecedência, viabilidade e custo do grupo.
O [registro de deploy](../evidencias/deploy/economia.json) documenta uma versão
publicada e as [rodadas remotas](../evidencias/README.md) registram os resultados
observados. Após novas mudanças no buyer, regenerar o pacote e publicar para
que elas valham na AWS; os testes antigos não validam automaticamente outro código.
