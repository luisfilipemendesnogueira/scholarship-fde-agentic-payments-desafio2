import { beforeEach, expect, it, vi } from "vitest";
import {
  pay,
  NETWORK,
  USDC,
  SELLER,
  walletFailure,
  type Quote,
} from "../src/services/humanPayment";
import type { WalletProvider } from "../src/services/metamask";
beforeEach(() => {
  localStorage.clear();
  Object.defineProperty(navigator, "locks", {
    configurable: true,
    value: {
      request: async (
        _: unknown,
        __: unknown,
        callback: (lock: object) => unknown,
      ) => callback({}),
    },
  });
});
it("usa o viem real para solicitar eth_signTypedData_v4 e trata a recusa sem transmitir pagamento", async () => {
  const account = "0x1111111111111111111111111111111111111111" as const;
  const request = vi.fn(async ({ method }: { method: string }) => {
    if (method === "eth_chainId") return "0x14a34";
    if (method === "eth_accounts") return [account];
    if (method === "eth_call")
      return "0x" + 100000n.toString(16).padStart(64, "0");
    if (method === "eth_signTypedData_v4") throw { code: 4001 };
    throw Error("Metodo inesperado");
  });
  const q: Quote = {
    service: "agenda",
    url: location.origin + "/seller/agenda/cotacoes?data=2026-12-20",
    at: Date.now(),
    required: {
      x402Version: 2,
      resource: { url: "https://seller/agenda/cotacoes" },
      accepts: [
        {
          scheme: "exact",
          network: NETWORK,
          amount: "10000",
          asset: USDC,
          payTo: SELLER,
          maxTimeoutSeconds: 300,
          extra: { name: "USDC", version: "2" },
        },
      ],
    },
  };
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  await expect(
    pay({ request } as unknown as WalletProvider, account, q),
  ).rejects.toThrow(/recusou a assinatura/);
  expect(
    request.mock.calls.some(([arg]) => arg.method === "eth_signTypedData_v4"),
  ).toBe(true);
  expect(fetch).not.toHaveBeenCalled();
  expect(localStorage.length).toBe(0);
});
it.each([
  [-32002, /solicitação aberta/],
  [4100, /não autorizou/],
  [4200, /não oferece/],
  [-32602, /parâmetros/],
])("mostra diagnóstico seguro para código %s", (code, expected) => {
  expect(
    walletFailure(
      { cause: { code, data: { signature: "NAO MOSTRAR" } } },
      "assinatura",
    ),
  ).toMatch(expected);
  expect(
    walletFailure(
      { cause: { code, data: { signature: "NAO MOSTRAR" } } },
      "assinatura",
    ),
  ).not.toContain("NAO MOSTRAR");
});
it("falha desconhecida informa a etapa sem imprimir dados da carteira", () => {
  const message = walletFailure(
    { message: "dados sensiveis" },
    "preparação x402",
  );
  expect(message).toContain("preparação x402");
  expect(message).not.toContain("dados sensiveis");
});
