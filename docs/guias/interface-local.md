# Interface local — Viagens no Vale do Aço

Para executar sem instalar Node no host, use o [guia Docker Compose](docker.md).

React e TypeScript com Vite. A aplicação abre em uma tela de login própria e,
após autenticar, mostra um chat de agente de viagens. Mantém a base visual do
[Cerebro X-Men](https://github.com/luisfilipemendesnogueira/Cerebro_X-Men):
fonte Inter, fundo #161719, amarelo #ffd000 e cartões escuros. Os botões
principais usam cor sólida: amarela no tema escuro e azul no tema claro.
Os estilos de origem estão identificados em `frontend/src/styles/cerebro.css`.
Destinos e informações do projeto ficam como áreas secundárias da navegação.

O seletor de tema oferece modo claro e escuro; a preferência fica no navegador.
Somente essa preferência é persistida no `localStorage`, sem credenciais. Todas
as áreas da aplicação, inclusive destinos, exigem login.

As fotografias são das atrações reais, obtidas do Wikimedia Commons; os créditos,
licenças e enquadramentos estão disponíveis em `/creditos.html`. Atrações sem
fotografia identificada mostram um espaço neutro com o nome, sem imagem inventada.
A fonte Inter é servida localmente, com sua licença em `public/`.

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
3. Selecionar o teto do novo pedido entre zero e 0,05 USDC de teste.
   O orçamento para ingressos em reais deve estar na mensagem.
4. Clicar em “Enviar” ou usar Enter; Shift + Enter insere uma nova linha.
   É enviado somente `pedido` e `teto` como texto.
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

O histórico visual completo fica apenas em memória. Depois de atualizar a página,
é possível acompanhar o último pedido pelo identificador salvo, mas não recuperar
toda a conversa. “Nova conversa” limpa o contexto local e não dispara compras.
Após o login, navegar nos destinos não envia mensagens; ao escolher uma atração, o texto é
preenchido no chat e o teto sugerido é zero.

Senhas, sessão de desafio e access token ficam apenas na memória da aba.
Não há refresh token persistido. Ao atualizar ou expirar a sessão, entrar
novamente. A API confirma a identidade em `/buyer/sessao` antes de liberar o fluxo.
Sair limpa a sessão local e solicita `GlobalSignOut`; se a rede falhar nessa
solicitação, o token remoto ainda fica sujeito à própria expiração.

O último identificador de tarefa fica no `sessionStorage`, separado por usuário.
Depois de entrar novamente, ele permite consultar o resultado sem criar outra
tarefa. “Opções do agente” também aceita um identificador existente em “Acompanhar pedido” e informa
os quatro meios de transporte disponíveis. O usuário deve pedir o transporte
no texto; o modelo não recebe opções para alterar configuração de pagamento.

## Falhas e custos

- Um clique repetido não cria outra tarefa enquanto o envio está em andamento.
- Durante uma tarefa pendente, pedido e teto ficam bloqueados.
- HTTP 503 com identificador é seguido por GET dessa tarefa, sem repetir POST.
- Falha de rede no envio pode ter criado uma tarefa. A tela bloqueia novo envio
  e orienta verificar o estado antes de tentar de novo. Não há chave de
  idempotência de criação no backend; o frontend não promete deduplicação global.
- Sessão expirada exige login e retoma a consulta pelo mesmo identificador.
- Reserva pendente é destacada. A interface não libera reservas nem reconcilia
  pagamentos; usa o estado financeiro confirmado pelo backend.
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
total da conversa, Enter/Shift+Enter e prevenção de envio repetido.
A CI executa esses checks com `npm ci` e lockfile versionado.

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
