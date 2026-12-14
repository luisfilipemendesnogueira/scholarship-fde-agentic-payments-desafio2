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
import { config } from "../src/services/api";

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
let created = 0;
let fetchMock: ReturnType<typeof vi.fn>;

const response = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });

beforeEach(() => {
  window.history.replaceState({}, "", "/");
  created = 0;
  postStatus = 202;
  authStatus = 200;
  challenge = false;
  taskStatus = "concluida";
  taskHttp = 200;
  cap = 50000;
  spent = 50000;
  reserved = 0;
  failedPost = false;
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
    if (url.endsWith("/buyer/tarefas") && init?.method === "POST") {
      if (failedPost) throw new TypeError("network");
      return response(
        {
          tarefa_id:
            created++ === 0 ? id : "595ce85d-4195-4664-a01b-e93c37da8d5b",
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
      return response({
        tarefa_id: url.split("/").at(-1),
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
        ...(taskStatus === "pendente"
          ? {}
          : { resultado: { resposta: reply } }),
      });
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

describe("Planejamento local com backend remoto simulado", () => {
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
    await screen.findByText(/O total é R\$ 128,00/);
    expect(posts()).toHaveLength(1);
    expect(JSON.parse(String(posts()[0][1]?.body))).toEqual({
      pedido: expect.stringContaining("quatro pessoas"),
      teto: "0.05",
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
    // O painel continua usando o teto confirmado da tarefa, mesmo se o seletor mudar.
    await user.selectOptions(screen.getByLabelText("Teto deste pedido"), "0");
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
    await screen.findByText(/O total é R\$ 128,00/);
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
    expect(screen.getByText(/Há uma reserva pendente/)).toBeVisible();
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
    await user.selectOptions(
      screen.getByLabelText("Teto deste pedido"),
      "0.03",
    );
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
    await screen.findByText(/O total é R\$ 128,00/);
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
    await screen.findByText(/O total é R\$ 128,00/);
    cap = 20000;
    spent = 20000;
    reply = "De bicicleta, o trajeto leva 65 minutos.";
    await user.selectOptions(
      screen.getByLabelText("Teto deste pedido"),
      "0.02",
    );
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
      screen.getByText("Somos quatro pessoas. Qual sessão?"),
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
    await screen.findByText(/O total é R\$ 128,00/);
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
    await screen.findByText(/O total é R\$ 128,00/);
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
