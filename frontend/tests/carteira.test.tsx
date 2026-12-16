import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import CarteiraPage from "../src/pages/CarteiraPage";
import { quote, pay } from "../src/services/humanPayment";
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
}));
beforeEach(() => {
  vi.clearAllMocks();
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
