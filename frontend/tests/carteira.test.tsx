import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import CarteiraPage from "../src/pages/CarteiraPage";
import {
  quote,
  pay,
  pending,
  reviewPending,
} from "../src/services/humanPayment";
const metamask = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../src/services/metamask", () => ({
  discoverMetaMask: (found: (p: unknown) => void) => {
    found({
      request: metamask.request,
    });
    return () => {};
  },
  switchToSepolia: vi.fn().mockResolvedValue(undefined),
}));
vi.mock("../src/services/humanPayment", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../src/services/humanPayment")>()),
  balance: vi.fn().mockResolvedValue(100000n),
  pending: vi.fn().mockReturnValue(null),
  quote: vi.fn().mockResolvedValue({ service: "agenda", at: Date.now() }),
  pay: vi.fn().mockResolvedValue({
    transaction: `0x${"a".repeat(64)}`,
    amount: "10000",
    data: { sessoes: [] },
  }),
  reviewPending: vi.fn(),
}));
beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  vi.mocked(pending).mockReturnValue(null);
  vi.mocked(quote).mockResolvedValue({
    service: "agenda",
    at: Date.now(),
  } as Awaited<ReturnType<typeof quote>>);
  vi.mocked(pay).mockResolvedValue({
    transaction: `0x${"a".repeat(64)}`,
    amount: "10000",
    data: { data: "2026-12-23", sessoes: [] },
  });
  metamask.request.mockImplementation(async ({ method }) => {
    if (method === "eth_chainId") return "0x14a34";
    if (method === "wallet_watchAsset") return true;
    return ["0x1111111111111111111111111111111111111111"];
  });
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response('{"ofertas":[]}', { status: 200 })),
  );
});

it("datas cadastradas são atalhos e outra data avisa antes de qualquer pagamento", async () => {
  render(<CarteiraPage />);
  fireEvent.change(screen.getByLabelText("Data"), {
    target: { value: "2026-12-25" },
  });
  expect(
    await screen.findByText(
      /Não há programação cadastrada nesta demo para 25\/12\/2026/,
    ),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "25/12/2026" }),
  ).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "23/12/2026" }));
  expect(screen.getByLabelText("Data")).toHaveValue("2026-12-23");
  expect(screen.getByRole("button", { name: "23/12/2026" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  expect(
    screen.queryByText(/Não há programação cadastrada nesta demo/),
  ).not.toBeInTheDocument();
  expect(quote).not.toHaveBeenCalled();
  expect(pay).not.toHaveBeenCalled();
});

it("resultado mantém o serviço e a data comprados ao mudar o formulário e conferir outro preço", async () => {
  render(<CarteiraPage />);
  fireEvent.click(
    screen.getByRole("button", { name: "Conectar MetaMask · Base Sepolia" }),
  );
  await screen.findByText("0x1111111111111111111111111111111111111111");
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  fireEvent.click(
    await screen.findByRole("button", {
      name: "Aprovar pagamento na MetaMask",
    }),
  );
  await screen.findByRole("heading", { name: "Agenda de 23/12/2026" });
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
    ).toBeEnabled(),
  );
  fireEvent.change(screen.getByLabelText("Serviço"), {
    target: { value: "bilheteria" },
  });
  fireEvent.change(screen.getByLabelText("Data"), {
    target: { value: "2026-12-24" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  await screen.findByText("Confira antes de aprovar");
  expect(
    screen.getByRole("heading", { name: "Agenda de 23/12/2026" }),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("heading", { name: /Vagas e preços finais/ }),
  ).not.toBeInTheDocument();
  expect(pay).toHaveBeenCalledTimes(1);
});

it("histórico começa recolhido e os registros antigos são preservados", async () => {
  const account = "0x1111111111111111111111111111111111111111";
  const history = [
    {
      pending: {
        account,
        service: "agenda",
        amount: "10000",
        nonce: `0x${"b".repeat(64)}`,
        created: Date.now() - 3600000,
      },
      outcome: "expired_unused",
      reviewedAt: Date.now(),
    },
  ];
  const stored = JSON.stringify(history);
  const key = `vale:human-payment:history:${account}`;
  localStorage.setItem(key, stored);
  render(<CarteiraPage />);
  fireEvent.click(
    screen.getByRole("button", { name: "Conectar MetaMask · Base Sepolia" }),
  );
  const summary = await screen.findByText(/Histórico de pagamentos conferidos/);
  expect(summary.closest("details")).not.toHaveAttribute("open");
  expect(localStorage.getItem(key)).toBe(stored);
  expect(pay).not.toHaveBeenCalled();
});

it("a cobertura pública permite consultar trajetos da Usipa nos dois sentidos", async () => {
  vi.mocked(fetch).mockImplementation(
    async (url) =>
      new Response(
        JSON.stringify(
          String(url).endsWith("atracoes")
            ? {
                atracoes: [
                  {
                    id: "usipa",
                    nome: "Usipa — CEBUS e atividades educativas",
                  },
                ],
              }
            : {
                ofertas: [
                  {
                    id: "mobilidade",
                    cobertura: "Usipa e centros culturais",
                    atualizacao: "Simulada",
                    trajetos: [
                      ["usipa", "centro-cultural-usiminas"],
                      ["usipa", "parque-ipanema"],
                    ],
                  },
                ],
              },
        ),
        { status: 200 },
      ),
  );
  render(<CarteiraPage />);
  await screen.findByText("Uma consulta, sua escolha.");
  fireEvent.change(screen.getByLabelText("Serviço"), {
    target: { value: "mobilidade" },
  });
  await screen.findByText("Usipa e centros culturais");
  fireEvent.change(screen.getByLabelText("Origem"), {
    target: { value: "usipa" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  await waitFor(() =>
    expect(quote).toHaveBeenCalledWith(
      "mobilidade",
      expect.objectContaining({
        origem: "usipa",
        destino: "centro-cultural-usiminas",
      }),
    ),
  );
  fireEvent.change(screen.getByLabelText("Origem"), {
    target: { value: "centro-cultural-usiminas" },
  });
  fireEvent.change(screen.getByLabelText("Destino"), {
    target: { value: "usipa" },
  });
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
    ).toBeEnabled(),
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  await waitFor(() =>
    expect(quote).toHaveBeenCalledWith(
      "mobilidade",
      expect.objectContaining({
        origem: "centro-cultural-usiminas",
        destino: "usipa",
      }),
    ),
  );
  expect(pay).not.toHaveBeenCalled();
});

it("conferir pendência sem hash libera somente após a revisão e exige nova cotação", async () => {
  const account = "0x1111111111111111111111111111111111111111" as const;
  const p = {
    account,
    service: "agenda" as const,
    amount: "10000",
    nonce: `0x${"b".repeat(64)}` as const,
    created: Date.now() - 3600000,
  };
  vi.mocked(pending).mockReturnValue(p);
  vi.mocked(reviewPending).mockImplementation(async () => {
    vi.mocked(pending).mockReturnValue(null);
    return { pending: p, outcome: "expired_unused", reviewedAt: Date.now() };
  });
  render(<CarteiraPage />);
  fireEvent.click(
    screen.getByRole("button", { name: "Conectar MetaMask · Base Sepolia" }),
  );
  await screen.findByText("Pagamento pendente de conferência");
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  const approve = await screen.findByRole("button", {
    name: "Aprovar pagamento na MetaMask",
  });
  expect(approve).toBeDisabled();
  fireEvent.click(
    screen.getByRole("button", {
      name: "Verificar pendência na rede · sem pagamento",
    }),
  );
  await screen.findByText(/a autorização expirou sem pagamento/i);
  expect(
    screen.queryByText("Pagamento pendente de conferência"),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Aprovar pagamento na MetaMask" }),
  ).not.toBeInTheDocument();
  expect(pay).not.toHaveBeenCalled();
});
it("componente autenticado carrega catálogo público sem enviar credenciais e não inicia pagamento", async () => {
  render(<CarteiraPage />);
  expect(screen.queryByLabelText("Senha")).not.toBeInTheDocument();
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/seller/catalogo/ofertas",
      expect.objectContaining({ credentials: "omit" }),
    ),
  );
  expect(pay).not.toHaveBeenCalled();
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  await screen.findByText("Confira antes de aprovar");
  expect(quote).toHaveBeenCalledTimes(1);
  expect(pay).not.toHaveBeenCalled();
  expect(
    screen.getByRole("button", { name: "Aprovar pagamento na MetaMask" }),
  ).toBeDisabled();
});
it("exige conexão e clique explícito na aprovação após cotação", async () => {
  render(<CarteiraPage />);
  fireEvent.click(
    screen.getByRole("button", { name: "Conectar MetaMask · Base Sepolia" }),
  );
  await screen.findByText("0x1111111111111111111111111111111111111111");
  fireEvent.click(
    screen.getByRole("button", { name: "Conferir preço · sem pagamento" }),
  );
  const approve = await screen.findByRole("button", {
    name: "Aprovar pagamento na MetaMask",
  });
  expect(pay).not.toHaveBeenCalled();
  fireEvent.click(approve);
  await screen.findByText("Consulta confirmada");
  expect(pay).toHaveBeenCalledTimes(1);
});

it("reconectar renova permissão explicitamente e adicionar USDC não paga", async () => {
  render(<CarteiraPage />);
  fireEvent.click(
    screen.getByRole("button", { name: "Conectar MetaMask · Base Sepolia" }),
  );
  await screen.findByText("0x1111111111111111111111111111111111111111");
  expect(metamask.request).toHaveBeenCalledWith({
    method: "wallet_requestPermissions",
    params: [{ eth_accounts: {} }],
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Reconectar / autorizar conta" }),
  );
  await waitFor(() =>
    expect(
      metamask.request.mock.calls.filter(
        ([arg]) => arg.method === "wallet_requestPermissions",
      ),
    ).toHaveLength(2),
  );
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Reconectar / autorizar conta" }),
    ).toBeEnabled(),
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Mostrar USDC de teste na MetaMask" }),
  );
  await screen.findByText(/USDC de teste adicionado à lista/);
  expect(metamask.request).toHaveBeenCalledWith({
    method: "wallet_watchAsset",
    params: {
      type: "ERC20",
      options: {
        address: "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        symbol: "USDC",
        decimals: 6,
      },
    },
  });
  expect(pay).not.toHaveBeenCalled();
});
