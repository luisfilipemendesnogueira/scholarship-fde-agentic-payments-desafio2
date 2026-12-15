import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import WalletPanel from "../src/components/WalletPanel";

const data = (units = "123456789") => ({
  endereco: "0x56f068ba9Fed604E60d9fE50fa73B83F5dA7aB9f",
  rede: "eip155:84532",
  ativo: "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
  decimais: 6,
  compartilhada: true,
  saldo_unidades: units,
  consultado_em: "2026-12-15T12:00:00Z",
});
const response = (body: object, status = 200) =>
  new Response(JSON.stringify(body), { status });
let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn(async () => response(data()));
  vi.stubGlobal("fetch", fetchMock);
});

describe("Saldo informativo da carteira", () => {
  it("atualiza automaticamente e pausa quando a aba está oculta", async () => {
    vi.useFakeTimers();
    const visible = vi
      .spyOn(document, "visibilityState", "get")
      .mockReturnValue("visible");
    try {
      let component: ReturnType<typeof render>;
      await act(async () => {
        component = render(<WalletPanel token="teste" completedTaskId="" />);
      });
      expect(fetchMock).toHaveBeenCalledTimes(1);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(30000);
      });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      visible.mockReturnValue("hidden");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(30000);
      });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      component!.unmount();
    } finally {
      vi.useRealTimers();
    }
  });
  it("consulta com access token e separa saldo e teto", async () => {
    render(<WalletPanel token="token-de-teste" completedTaskId="" />);
    await screen.findByText("123,456789");
    expect(screen.getByText(/Carteira compartilhada/)).toBeVisible();
    expect(screen.getByText(/O saldo não é o teto/)).toBeVisible();
    expect(fetchMock.mock.calls[0][1]).toMatchObject({
      method: "GET",
      headers: { Authorization: "Bearer token-de-teste" },
      cache: "no-store",
    });
    expect(screen.getByRole("link")).toHaveAttribute(
      "href",
      `https://base-sepolia.blockscout.com/address/${data().endereco}`,
    );
  });

  it("preserva casas decimais além da precisão de Number", async () => {
    fetchMock.mockResolvedValue(response(data("9007199254740993")));
    render(<WalletPanel token="teste" completedTaskId="" />);
    await screen.findByText("9.007.199.254,740993");
  });

  it("falha não vira zero e permite atualizar sem criar tarefa", async () => {
    fetchMock.mockResolvedValueOnce(response({ erro: "indisponível" }, 503));
    render(<WalletPanel token="teste" completedTaskId="" />);
    await screen.findByText(/Não foi possível atualizar/);
    expect(screen.getByText("—")).toBeVisible();
    expect(screen.queryByText("0,000000")).not.toBeInTheDocument();
    fetchMock.mockResolvedValue(response(data("0")));
    fireEvent.click(
      screen.getByRole("button", { name: "Atualizar saldo da carteira" }),
    );
    await screen.findByText("0,000000");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(
      fetchMock.mock.calls.every(
        ([url, init]) =>
          String(url).endsWith("/buyer/carteira") && init.method === "GET",
      ),
    ).toBe(true);
  });

  it("reconsulta ao concluir outra tarefa e mantém último saldo se RPC falhar", async () => {
    const { rerender } = render(
      <WalletPanel token="teste" completedTaskId="" />,
    );
    await screen.findByText("123,456789");
    fetchMock.mockRejectedValue(new TypeError("network"));
    rerender(<WalletPanel token="teste" completedTaskId="tarefa-concluida" />);
    await screen.findByText(/Não foi possível atualizar/);
    expect(screen.getByText("Último saldo consultado")).toBeVisible();
    expect(screen.getByText("123,456789")).toBeVisible();
  });

  it("recusa saldo de outro ativo ou rede", async () => {
    fetchMock.mockResolvedValue(response({ ...data(), rede: "eip155:8453" }));
    render(<WalletPanel token="teste" completedTaskId="" />);
    await screen.findByText(/Não foi possível atualizar/);
    expect(screen.queryByText("123,456789")).not.toBeInTheDocument();
  });

  it("aborta consulta ao sair da tela", async () => {
    fetchMock.mockImplementation(() => new Promise(() => {}));
    const { unmount } = render(
      <WalletPanel token="teste" completedTaskId="" />,
    );
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const signal = fetchMock.mock.calls[0][1].signal as AbortSignal;
    unmount();
    expect(signal.aborted).toBe(true);
  });
});
