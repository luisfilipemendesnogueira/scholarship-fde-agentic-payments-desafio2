import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { config, type Chat, type Task } from "../src/services/api";

vi.mock("../src/pages/CarteiraPage", () => ({
  default: ({ onBack }: { onBack: () => void }) => (
    <section>
      <h1>Carteira MetaMask autenticada</h1>
      <button onClick={onBack}>Voltar ao chat protegido</button>
    </section>
  ),
}));

const id = "595ce85d-4195-4664-a01b-e93c37da8d5a";
const tx = `0x${"a".repeat(64)}`;
let postStatus = 202;
let authStatus = 200;
let challenge = false;
let taskStatus = "concluida";
let taskHttp = 200;
let cap = 50000;
let spent = 50000;
let reserved = 0;
let reply = "Escolha a sessão das **16h30**. O total é R$ 128,00.";
let failedPost = false;
let failedAfterCreate = false;
let created = 0;
let fetchMock: ReturnType<typeof vi.fn>;
let chatRecords = new Map<
  string,
  { chat: Chat; messages: { key: string; question: string; taskId: string }[] }
>();
let taskRecords = new Map<string, Task>();
let nextChat = 0;
const taskData = (taskId: string): Task =>
  taskRecords.get(taskId) || {
    tarefa_id: taskId,
    pedido: "Uma visita em família",
    status: taskStatus,
    orcamento: {
      teto_unidades: cap,
      gasto_confirmado_unidades: spent,
      reservado_unidades: reserved,
      disponivel_unidades: cap - spent - reserved,
    },
    comprovantes_pagamento: spent
      ? [{ transacao: tx, valor_unidades: spent }]
      : [],
    ...(taskStatus === "pendente" ? {} : { resultado: { resposta: reply } }),
  };

const response = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });

beforeEach(() => {
  window.history.replaceState({}, "", "/");
  created = 0;
  chatRecords = new Map();
  taskRecords = new Map();
  nextChat = 0;
  postStatus = 202;
  authStatus = 200;
  challenge = false;
  taskStatus = "concluida";
  taskHttp = 200;
  cap = 50000;
  spent = 50000;
  reserved = 0;
  failedPost = false;
  failedAfterCreate = false;
  reply = "Escolha a sessão das **16h30**. O total é R$ 128,00.";
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("cognito-idp")) {
      if (authStatus !== 200)
        return response({ __type: "NotAuthorizedException" }, authStatus);
      const body = JSON.parse(String(init?.body || "{}"));
      if (challenge && body.AuthFlow)
        return response({
          ChallengeName: "NEW_PASSWORD_REQUIRED",
          Session: "challenge-in-memory",
          ChallengeParameters: { USER_ID_FOR_SRP: "invited-user" },
        });
      return response({
        AuthenticationResult: {
          AccessToken: "test-access-token-only",
          ExpiresIn: 3600,
        },
      });
    }
    if (url.endsWith("/buyer/sessao"))
      return response({ autenticado: true, usuario_id: "test-user" });
    if (url.endsWith("/buyer/carteira"))
      return response({
        endereco: "0x56f068ba9Fed604E60d9fE50fa73B83F5dA7aB9f",
        rede: "eip155:84532",
        ativo: "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        decimais: 6,
        compartilhada: true,
        saldo_unidades: "123456789",
        consultado_em: "2026-12-15T12:00:00Z",
      });
    if (url.endsWith("/buyer/conversas")) {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        const chat: Chat = {
          conversa_id: `aaaaaaaa-aaaa-4aaa-8aaa-${String(++nextChat).padStart(12, "0")}`,
          titulo: body.titulo,
          criada_em: new Date().toISOString(),
          atualizada_em: new Date().toISOString(),
          excluindo: false,
        };
        chatRecords.set(chat.conversa_id, { chat, messages: [] });
        return response(chat, 201);
      }
      return response({
        conversas: [...chatRecords.values()].map((item) => item.chat).reverse(),
      });
    }
    const chatMatch = url.match(/\/buyer\/conversas\/([^/?]+)/);
    if (chatMatch) {
      const record = chatRecords.get(chatMatch[1]);
      if (!record) return response({ erro: "Conversa não encontrada." }, 404);
      if (init?.method === "DELETE") {
        chatRecords.delete(chatMatch[1]);
        return response({ excluida: true });
      }
      if (url.endsWith("/mensagens")) {
        if (taskHttp !== 200)
          return response({ erro: "Tarefa não encontrada." }, taskHttp);
        const body = JSON.parse(String(init?.body));
        if (
          !record.messages.some((message) => message.taskId === body.tarefa_id)
        )
          record.messages.push({
            key: body.tarefa_id,
            taskId: body.tarefa_id,
            question: taskData(body.tarefa_id).pedido,
          });
        return response({ associada: true });
      }
      return response({
        conversa: record.chat,
        mensagens: record.messages.map((message) => ({
          key: message.key,
          question: message.question,
          task: taskData(message.taskId),
        })),
        proxima: "",
      });
    }
    if (url.endsWith("/buyer/tarefas") && init?.method === "POST") {
      if (failedPost) throw new TypeError("network");
      const body = JSON.parse(String(init.body));
      const nextId =
        created++ === 0 ? id : "595ce85d-4195-4664-a01b-e93c37da8d5b";
      const record = chatRecords.get(body.conversa_id);
      if (record) {
        record.messages.push({
          key: body.requisicao_id,
          taskId: nextId,
          question: body.pergunta,
        });
        if (record.chat.titulo === "Nova conversa")
          record.chat.titulo = body.pergunta.slice(0, 80);
      }
      if (failedAfterCreate) throw new TypeError("network after create");
      return response(
        {
          tarefa_id: nextId,
          status: "pendente",
          ...(postStatus === 503
            ? { erro: "Envio à fila não confirmado." }
            : {}),
        },
        postStatus,
      );
    }
    if (url.includes("/buyer/tarefas/")) {
      if (taskHttp !== 200)
        return response({ erro: "Tarefa não encontrada." }, taskHttp);
      const taskId = url.split("/").at(-1)!;
      const data = taskData(taskId);
      if (taskStatus === "concluida") taskRecords.set(taskId, data);
      return response(data);
    }
    throw new Error(`Unexpected HTTP: ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

async function signIn() {
  const user = userEvent.setup();
  await user.type(
    screen.getByLabelText("E-mail do convite"),
    "viajante@example.com",
  );
  await user.type(
    screen.getByLabelText("Senha", { exact: true }),
    "Senha-exemplo-123!",
  );
  await user.click(screen.getByRole("button", { name: "Entrar no chat" }));
  return user;
}

const posts = () =>
  fetchMock.mock.calls.filter(
    ([url, init]) =>
      url === `${config.api}/buyer/tarefas` && init?.method === "POST",
  );

const findAnswer = () =>
  screen.findByText(
    (_, node) =>
      node?.tagName === "P" &&
      !!node.textContent?.includes("O total é R$ 128,00"),
  );

describe("Planejamento local com backend remoto simulado", () => {
  it("salva chats separados na conta, reabre o histórico e mantém após novo login", async () => {
    const rendered = render(<App />);
    const user = await signIn();
    reply = "Resposta do primeiro passeio.";
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Primeiro passeio",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(reply);
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    await screen.findByText("Como posso ajudar na sua visita?");
    reply = "Resposta do segundo passeio.";
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Segundo passeio",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(reply);
    const sidebar = within(screen.getByLabelText("Histórico de conversas"));
    await user.click(sidebar.getByRole("button", { name: "Primeiro passeio" }));
    await screen.findByText("Resposta do primeiro passeio.");
    expect(
      screen.queryByText("Resposta do segundo passeio."),
    ).not.toBeInTheDocument();
    rendered.unmount();
    render(<App />);
    await signIn();
    await screen.findByText("Resposta do primeiro passeio.");
    expect(posts()).toHaveLength(2);
    expect(Object.keys(localStorage)).toEqual(["vale:theme"]);
  });

  it.each([0, 20000])(
    "lixeira limpa histórico e aviso de reserva %s sem repetir pagamento",
    async (pendingUnits) => {
      reserved = pendingUnits;
      spent = 30000;
      taskStatus = pendingUnits ? "interrompida" : "concluida";
      const rendered = render(<App />);
      const user = await signIn();
      reply = "Histórico que será removido.";
      taskRecords.set(id, taskData(id));
      await user.type(
        screen.getByLabelText("Seu pedido de viagem"),
        "Passeio removido",
      );
      await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
      await screen.findByText(reply);
      if (pendingUnits)
        expect(
          screen.getByText(/Este pedido tem uma reserva pendente/),
        ).toBeVisible();
      await user.click(
        screen.getByRole("button", {
          name: "Excluir conversa: Passeio removido",
        }),
      );
      await screen.findByText("Como posso ajudar na sua visita?");
      expect(
        screen.queryByText("Histórico que será removido."),
      ).not.toBeInTheDocument();
      expect(chatRecords.size).toBe(0);
      expect(
        screen.queryByText(/Este pedido tem uma reserva pendente/),
      ).not.toBeInTheDocument();
      expect(sessionStorage.getItem("vale:tarefa:test-user")).toBeNull();
      expect(taskRecords.has(id)).toBe(true);
      rendered.unmount();
      render(<App />);
      await signIn();
      expect(
        screen.queryByRole("button", { name: "Passeio removido" }),
      ).not.toBeInTheDocument();
      expect(posts()).toHaveLength(1);
    },
  );

  it("recupera envio sem resposta pelo histórico sem criar outra compra", async () => {
    failedAfterCreate = true;
    render(<App />);
    const user = await signIn();
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Pedido recuperável",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(/Envio bloqueado/);
    failedAfterCreate = false;
    await user.click(
      within(screen.getByLabelText("Histórico de conversas")).getByRole(
        "button",
        { name: "Pedido recuperável" },
      ),
    );
    await findAnswer();
    expect(screen.queryByText(/Envio bloqueado/)).not.toBeInTheDocument();
    expect(posts()).toHaveLength(1);
  });

  it("mostra o saldo somente depois do login", async () => {
    render(<App />);
    expect(
      fetchMock.mock.calls.some(([url]) => url.endsWith("/buyer/carteira")),
    ).toBe(false);
    await signIn();
    await screen.findByText("123,456789");
    expect(posts()).toHaveLength(0);
  });

  it("aceita teto digitado com vírgula e seis casas sem alterar o teto confirmado", async () => {
    render(<App />);
    const user = await signIn();
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Consultar agenda.",
    );
    const input = screen.getByLabelText("Teto deste pedido");
    await user.clear(input);
    await user.type(input, "1,025001");
    expect(
      within(screen.getByLabelText("Orçamento das consultas")).getByText(
        "1,025001",
        { selector: "strong" },
      ),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await findAnswer();
    expect(JSON.parse(String(posts()[0][1]?.body)).teto).toBe("1.025001");
    expect(
      within(screen.getByLabelText("Orçamento das consultas")).getByText(
        "0,05",
        { selector: "strong" },
      ),
    ).toBeVisible();
  });

  it.each(["", "-1", "9007199254,740992", "0.0000001", "1e-2"])(
    "não cria tarefa com teto inválido %s",
    async (value) => {
      render(<App />);
      const user = await signIn();
      await user.type(
        screen.getByLabelText("Seu pedido de viagem"),
        "Consultar atrações.",
      );
      const input = screen.getByLabelText("Teto deste pedido");
      await user.clear(input);
      if (value) await user.type(input, value);
      expect(input).toHaveAttribute("aria-invalid", "true");
      expect(
        screen.getByRole("button", { name: "Enviar mensagem" }),
      ).toBeDisabled();
      fireEvent.submit(input.closest("form")!);
      expect(posts()).toHaveLength(0);
    },
  );

  it("explora e filtra destinos após o login sem chamadas pagas", async () => {
    render(<App />);
    const user = await signIn();
    await user.click(screen.getByRole("button", { name: "Destinos do Vale" }));
    await user.click(screen.getByRole("button", { name: "Natureza" }));
    expect(
      screen
        .getAllByRole("article")
        .filter((node) => node.classList.contains("place-card")),
    ).toHaveLength(4);
    expect(
      screen.getByRole("heading", { name: "Parque Ipanema" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("link", { name: /Voltar para o chat/ }),
    ).not.toBeInTheDocument();
    expect(posts()).toHaveLength(0);
  });

  it("abre uma tela de login própria e não expõe destinos nem pedidos sem autenticação", async () => {
    render(<App />);
    expect(
      screen.getByRole("main", { name: "Bem-vindo ao Vale do Aço" }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: /Conhecer os destinos/ }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(
      screen.queryByLabelText("Seu pedido de viagem"),
    ).not.toBeInTheDocument();
    expect(posts()).toHaveLength(0);
  });

  it("autentica, envia uma vez, mostra orçamento real e comprovante, sem armazenar token", async () => {
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.click(
      screen.getByRole("button", { name: /Um passeio em família/ }),
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await findAnswer();
    expect(posts()).toHaveLength(1);
    expect(JSON.parse(String(posts()[0][1]?.body))).toEqual({
      pedido: expect.stringContaining("quatro pessoas"),
      teto: "0.05",
      conversa_id: expect.any(String),
      pergunta: expect.stringContaining("quatro pessoas"),
      requisicao_id: expect.any(String),
    });
    await user.click(screen.getByText("Comprovantes das consultas"));
    expect(
      screen.getByRole("link", { name: /0,05 USDC de teste/ }),
    ).toHaveAttribute("href", `https://base-sepolia.blockscout.com/tx/${tx}`);
    expect(Object.keys(localStorage)).toEqual(["vale:theme"]);
    expect(JSON.stringify(localStorage)).not.toContain(
      "test-access-token-only",
    );
    expect(sessionStorage.getItem("vale:tarefa:test-user")).toBe(id);
    expect(JSON.stringify(sessionStorage)).not.toContain(
      "test-access-token-only",
    );
    expect(screen.getByLabelText("Teto deste pedido")).toBeEnabled();
    // O painel continua usando o teto confirmado da tarefa, mesmo se o campo mudar.
    await user.clear(screen.getByLabelText("Teto deste pedido"));
    await user.type(screen.getByLabelText("Teto deste pedido"), "0");
    expect(
      within(screen.getByLabelText("Orçamento das consultas")).getByText(
        "Teto do último pedido",
      ),
    ).toBeVisible();
  });

  it("completa a troca da senha temporária usando a sessão e o username do desafio", async () => {
    challenge = true;
    render(<App />);
    const user = await signIn();
    await screen.findByRole("heading", { name: "Defina sua senha" });
    await user.type(
      screen.getByLabelText("Nova senha", { exact: true }),
      "Nova-senha-123!",
    );
    await user.type(
      screen.getByLabelText("Confirme a nova senha"),
      "Nova-senha-123!",
    );
    await user.click(
      screen.getByRole("button", { name: "Definir senha e entrar" }),
    );
    await screen.findByText("Conectado");
    const call = fetchMock.mock.calls.find(([, init]) =>
      String(init?.body).includes("NEW_PASSWORD_REQUIRED"),
    );
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
      Session: "challenge-in-memory",
      ChallengeResponses: {
        USERNAME: "invited-user",
        NEW_PASSWORD: "Nova-senha-123!",
      },
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("mantém o login aberto com mensagem compreensível se a senha estiver incorreta", async () => {
    authStatus = 400;
    render(<App />);
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "E-mail ou senha incorretos",
    );
    expect(screen.getByLabelText("Senha", { exact: true })).toHaveValue("");
    expect(posts()).toHaveLength(0);
  });

  it("envia teto zero e exibe gasto zero sem comprovante inventado", async () => {
    cap = 0;
    spent = 0;
    reply = "Compras desativadas pelo teto zero.";
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.click(screen.getByRole("button", { name: /Perto da natureza/ }));
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(reply);
    expect(JSON.parse(String(posts()[0][1]?.body)).teto).toBe("0");
    expect(
      screen.queryByText("Comprovantes das consultas"),
    ).not.toBeInTheDocument();
  });

  it("acompanha a tarefa devolvida no HTTP 503 sem criar outra", async () => {
    postStatus = 503;
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Planeje minha visita.",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await findAnswer();
    expect(posts()).toHaveLength(1);
  });

  it("bloqueia reenvio enquanto a tarefa está pendente", async () => {
    taskStatus = "pendente";
    spent = 0;
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Planeje minha visita.",
    );
    const button = screen.getByRole("button", { name: "Enviar mensagem" });
    fireEvent.click(button);
    fireEvent.click(button);
    await screen.findByText("Na fila");
    expect(button).toBeDisabled();
    expect(posts()).toHaveLength(1);
    expect(screen.getByLabelText("Teto deste pedido")).toBeDisabled();
  });

  it("não reenvia um POST que sofreu falha de conexão", async () => {
    failedPost = true;
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Planeje minha visita.",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "O pedido pode ter sido criado",
    );
    expect(
      screen.getByRole("button", { name: "Enviar mensagem" }),
    ).toBeDisabled();
    expect(posts()).toHaveLength(1);
  });

  it("retoma somente por GET após novo login e destaca reserva pendente", async () => {
    sessionStorage.setItem("vale:tarefa:test-user", id);
    spent = 30000;
    reserved = 20000;
    taskStatus = "interrompida";
    reply = "Não foi possível confirmar a mobilidade.";
    render(<App />);
    await signIn();
    await screen.findByText(reply);
    expect(
      screen.getByText(/Este pedido tem uma reserva pendente/),
    ).toBeVisible();
    expect(posts()).toHaveLength(0);
  });

  it("não executa HTML retornado pelo modelo nem carrega imagens externas", async () => {
    reply =
      '<script>alert("xss")</script>\n\n![tracking](https://example.com/tracker.png)\n\nResposta segura.';
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Minha visita.",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText("Resposta segura.");
    expect(document.querySelector(".markdown script")).toBeNull();
    expect(document.querySelector(".markdown img")).toBeNull();
  });

  it("sai da conta e limpa o resultado visível", async () => {
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.click(screen.getByRole("button", { name: "Sair da conta" }));
    await waitFor(() =>
      expect(screen.queryByText("Conectado")).not.toBeInTheDocument(),
    );
    expect(
      screen.getByRole("button", { name: "Entrar no chat" }),
    ).toBeEnabled();
  });
  it("mantém o teto de 0,03 e mostra bloqueio sem propor crédito pelo chat", async () => {
    cap = 30000;
    spent = 30000;
    reply =
      "A mobilidade foi bloqueada. Autorizações pelo chat não aumentam o teto.";
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Autorizo gastar mais pelo chat.",
    );
    await user.clear(screen.getByLabelText("Teto deste pedido"));
    await user.type(screen.getByLabelText("Teto deste pedido"), "0.03");
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(reply);
    expect(JSON.parse(String(posts()[0][1]?.body)).teto).toBe("0.03");
    await user.click(screen.getByText("Comprovantes das consultas"));
    expect(
      screen.getByRole("link", { name: /0,03 USDC de teste/ }),
    ).toBeVisible();
    expect(posts()).toHaveLength(1);
  });

  it("recupera sessão expirada acompanhando o mesmo identificador", async () => {
    taskHttp = 401;
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Minha visita.",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByLabelText("E-mail do convite");
    taskHttp = 200;
    await user.type(
      screen.getByLabelText("E-mail do convite"),
      "viajante@example.com",
    );
    await user.type(
      screen.getByLabelText("Senha", { exact: true }),
      "Senha-exemplo-123!",
    );
    await user.click(screen.getByRole("button", { name: "Entrar no chat" }));
    await findAnswer();
    expect(posts()).toHaveLength(1);
  });

  it("permite corrigir identificador inexistente sem ficar preso em execução", async () => {
    sessionStorage.setItem("vale:tarefa:test-user", id);
    taskHttp = 404;
    render(<App />);
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Tarefa não encontrada",
    );
    expect(
      screen.queryByRole("region", { name: "Resultado da viagem" }),
    ).not.toBeInTheDocument();
    expect(screen.getByLabelText("Seu pedido de viagem")).toBeEnabled();
    expect(posts()).toHaveLength(0);
  });
  it("mantém mensagens anteriores e envia contexto com o teto do novo pedido", async () => {
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Somos quatro pessoas. Qual sessão?",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await findAnswer();
    cap = 20000;
    spent = 20000;
    reply = "De bicicleta, o trajeto leva 65 minutos.";
    await user.clear(screen.getByLabelText("Teto deste pedido"));
    await user.type(screen.getByLabelText("Teto deste pedido"), "0.02");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "E de bicicleta?",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await screen.findByText(reply);
    expect(posts()).toHaveLength(2);
    const body = JSON.parse(String(posts()[1][1]?.body));
    expect(body.teto).toBe("0.02");
    expect(body.pedido).toContain("Somos quatro pessoas. Qual sessão?");
    expect(body.pedido).toContain("O total é R$ 128,00.");
    expect(body.pedido.endsWith("E de bicicleta?")).toBe(true);
    expect(
      screen.getByText("Somos quatro pessoas. Qual sessão?", { selector: "p" }),
    ).toBeVisible();
    expect(
      within(screen.getByText("Total desta conversa").parentElement!).getByText(
        "0,07 USDC de teste",
      ),
    ).toBeVisible();
  });

  it("Enter envia uma mensagem e Shift+Enter apenas quebra a linha", async () => {
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    const input = screen.getByLabelText("Seu pedido de viagem");
    await user.type(input, "Minha visita");
    await user.keyboard("{Shift>}{Enter}{/Shift}");
    expect(posts()).toHaveLength(0);
    expect(input).toHaveValue("Minha visita\n");
    await user.keyboard("{Enter}");
    await findAnswer();
    expect(posts()).toHaveLength(1);
  });

  it("nova conversa limpa mensagens e contexto sem criar pedido", async () => {
    render(<App />);
    const user = await signIn();
    await screen.findByText("Conectado");
    await user.type(
      screen.getByLabelText("Seu pedido de viagem"),
      "Minha visita",
    );
    await user.click(screen.getByRole("button", { name: "Enviar mensagem" }));
    await findAnswer();
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(screen.getByText("Como posso ajudar na sua visita?")).toBeVisible();
    expect(screen.queryByText(/O total é R\$ 128,00/)).not.toBeInTheDocument();
    expect(posts()).toHaveLength(1);
    expect(sessionStorage.getItem("vale:tarefa:test-user")).toBeNull();
  });
  it("salva somente a preferência de tema e a mantém após sair da conta", async () => {
    render(<App />);
    const user = userEvent.setup();
    await user.click(
      screen.getByRole("button", { name: "Alternar para modo escuro" }),
    );
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("vale:theme")).toBe("dark");
    await signIn();
    await screen.findByText("Conectado");
    await user.click(screen.getByRole("button", { name: "Sair da conta" }));
    expect(
      await screen.findByRole("button", { name: "Entrar no chat" }),
    ).toBeEnabled();
    expect(
      screen.getByRole("button", { name: "Alternar para modo claro" }),
    ).toBeEnabled();
    expect(Object.keys(localStorage)).toEqual(["vale:theme"]);
    expect(JSON.stringify(localStorage)).not.toContain(
      "test-access-token-only",
    );
  });
});

describe("Acesso protegido à MetaMask", () => {
  it("acesso direto ao HTML exige login antes de mostrar a carteira", async () => {
    window.history.replaceState({}, "", "/carteira.html");
    render(<App />);
    expect(screen.getByLabelText("Senha", { exact: true })).toBeVisible();
    expect(
      screen.queryByText("Carteira MetaMask autenticada"),
    ).not.toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/seller")),
    ).toBe(false);
    await signIn();
    await screen.findByText("Carteira MetaMask autenticada");
    expect(posts()).toHaveLength(0);
  });
  it("usa a mesma sessão do chat e volta ao login ao sair", async () => {
    render(<App />);
    const user = await signIn();
    await user.click(
      await screen.findByRole("button", {
        name: "Consultar com minha MetaMask",
      }),
    );
    await screen.findByText("Carteira MetaMask autenticada");
    expect(
      screen.queryByLabelText("Senha", { exact: true }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sair da conta" }));
    expect(
      await screen.findByLabelText("Senha", { exact: true }),
    ).toBeVisible();
    expect(
      screen.queryByText("Carteira MetaMask autenticada"),
    ).not.toBeInTheDocument();
  });
});
