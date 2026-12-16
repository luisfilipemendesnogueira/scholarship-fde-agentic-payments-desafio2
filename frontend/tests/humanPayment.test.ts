import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  encodeAbiParameters,
  encodeEventTopics,
  erc20Abi,
  type Address,
  type Hex,
} from "viem";
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import {
  encodePaymentRequiredHeader,
  encodePaymentResponseHeader,
} from "@x402/core/http";
import {
  NETWORK,
  USDC,
  SELLER,
  pay,
  pending,
  quote,
  reconcile,
  validateQuote,
  type Quote,
} from "../src/services/humanPayment";
import type { WalletProvider } from "../src/services/metamask";
const mocks = vi.hoisted(() => ({
  read: vi.fn(),
  receipt: vi.fn(),
  sign: vi.fn(),
}));
vi.mock("viem", async (importOriginal) => ({
  ...(await importOriginal<typeof import("viem")>()),
  createPublicClient: () => ({
    readContract: mocks.read,
    getTransactionReceipt: mocks.receipt,
  }),
  createWalletClient: () => ({ signTypedData: mocks.sign }),
}));
const wallet = privateKeyToAccount(generatePrivateKey());
const hash = `0x${"a".repeat(64)}` as Hex;
const authAbi = [
  {
    type: "event",
    name: "AuthorizationUsed",
    inputs: [
      { name: "authorizer", type: "address", indexed: true },
      { name: "nonce", type: "bytes32", indexed: true },
    ],
  },
] as const;
const request = vi.fn<(args: { method: string }) => Promise<unknown>>();
const provider = { request } as unknown as WalletProvider;
function offer(): Quote {
  return {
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
}
function receipt(nonce: Hex) {
  return {
    status: "success",
    logs: [
      {
        address: USDC,
        topics: encodeEventTopics({
          abi: erc20Abi,
          eventName: "Transfer",
          args: { from: wallet.address, to: SELLER as Address },
        }),
        data: encodeAbiParameters([{ type: "uint256" }], [10000n]),
      },
      {
        address: USDC,
        topics: encodeEventTopics({
          abi: authAbi,
          eventName: "AuthorizationUsed",
          args: { authorizer: wallet.address, nonce },
        }),
        data: "0x",
      },
    ],
  };
}
beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  request.mockImplementation(async (args) =>
    args.method === "eth_chainId" ? "0x14a34" : [wallet.address],
  );
  mocks.read.mockResolvedValue(100000n);
  mocks.sign.mockImplementation((data) => wallet.signTypedData(data));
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
describe("política humana e transporte x402", () => {
  it.each([
    ["network", "eip155:8453"],
    ["asset", wallet.address],
    ["payTo", wallet.address],
    ["amount", "20000"],
    ["scheme", "upto"],
  ])("bloqueia adulteração de %s antes de assinar", async (key, value) => {
    const q = offer();
    Object.assign(q.required.accepts[0], { [key]: value });
    await expect(pay(provider, wallet.address, q)).rejects.toThrow(/política/);
    expect(mocks.sign).not.toHaveBeenCalled();
  });
  it("bloqueia URL externa e cotação expirada", () => {
    expect(() =>
      validateQuote({ ...offer(), url: "https://outro.example/" }),
    ).toThrow();
    expect(() =>
      validateQuote({ ...offer(), at: Date.now() - 120001 }),
    ).toThrow();
  });
  it("conferir preço faz apenas GET sem assinatura", async () => {
    const fetch = vi.fn().mockResolvedValue(
      new Response("{}", {
        status: 402,
        headers: {
          "payment-required": encodePaymentRequiredHeader(offer().required),
        },
      }),
    );
    vi.stubGlobal("fetch", fetch);
    const q = await quote("agenda", { data: "2026-12-20" });
    expect(q.service).toBe("agenda");
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(mocks.sign).not.toHaveBeenCalled();
  });
  it("bloqueia rede errada e saldo insuficiente antes da assinatura", async () => {
    request.mockResolvedValueOnce("0x2105");
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /Sepolia/,
    );
    mocks.read.mockResolvedValue(0n);
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /Saldo/,
    );
    expect(mocks.sign).not.toHaveBeenCalled();
  });
  it("cancelamento não transmite assinatura nem mantém reserva", async () => {
    mocks.sign.mockRejectedValue({ code: 4001 });
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /recusou a assinatura/,
    );
    expect(fetch).not.toHaveBeenCalled();
    expect(pending(wallet.address)).toBeNull();
  });
  it("envia uma única vez e mantém pendência após falha de rede, inclusive no reload", async () => {
    const fetch = vi.fn().mockRejectedValue(Error("network"));
    vi.stubGlobal("fetch", fetch);
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /sem confirmação/,
    );
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(pending(wallet.address)?.amount).toBe("10000");
    const stored = JSON.stringify({ ...localStorage });
    expect(stored).not.toContain("signature");
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /pendente/,
    );
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it("confirma somente com Transfer e AuthorizationUsed da mesma compra", async () => {
    mocks.receipt.mockImplementation(async () =>
      receipt(pending(wallet.address)!.nonce),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response('{"sessoes":[]}', {
          status: 200,
          headers: {
            "payment-response": encodePaymentResponseHeader({
              success: true,
              network: NETWORK,
              transaction: hash,
            }),
          },
        }),
      ),
    );
    const result = await pay(provider, wallet.address, offer());
    expect(result.transaction).toBe(hash);
    expect(result.data).toEqual({ sessoes: [] });
    expect(pending(wallet.address)).toBeNull();
  });
  it("recibo de outra autorização não apaga pendência; reconciliação não repaga", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(Error("network")));
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow();
    const p = pending(wallet.address)!;
    mocks.receipt.mockResolvedValue(receipt(`0x${"b".repeat(64)}`));
    await expect(reconcile(provider, wallet.address, hash)).rejects.toThrow(
      /autorização/,
    );
    expect(pending(wallet.address)).not.toBeNull();
    mocks.receipt.mockResolvedValue(receipt(p.nonce));
    await reconcile(provider, wallet.address, hash);
    expect(pending(wallet.address)).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it("bloqueia duas abas concorrentes", async () => {
    Object.defineProperty(navigator, "locks", {
      configurable: true,
      value: {
        request: async (
          _: unknown,
          __: unknown,
          callback: (lock: null) => unknown,
        ) => callback(null),
      },
    });
    await expect(pay(provider, wallet.address, offer())).rejects.toThrow(
      /andamento/,
    );
    expect(mocks.sign).not.toHaveBeenCalled();
  });
});

it("sessão expirada antes de assinar bloqueia a compra", async () => {
  await expect(
    pay(provider, wallet.address, offer(), () => false),
  ).rejects.toThrow(/Sessão expirada/);
  expect(mocks.sign).not.toHaveBeenCalled();
});
it("sessão expirada durante a aprovação não transmite o pagamento", async () => {
  let valid = true;
  mocks.sign.mockImplementation(async (data) => {
    valid = false;
    return wallet.signTypedData(data);
  });
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  await expect(
    pay(provider, wallet.address, offer(), () => valid),
  ).rejects.toThrow(/Sessão expirada/);
  expect(fetch).not.toHaveBeenCalled();
  expect(pending(wallet.address)).toBeNull();
});
