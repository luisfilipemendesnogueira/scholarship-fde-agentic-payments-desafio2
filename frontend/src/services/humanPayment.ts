import { x402Client, x402HTTPClient } from "@x402/core/client";
import { PaymentRequiredV2Schema } from "@x402/core/schemas";
import type { PaymentRequired, PaymentRequirements } from "@x402/core/types";
import { ExactEvmScheme } from "@x402/evm/exact/client";
import type { ClientEvmSigner } from "@x402/evm";
import {
  createPublicClient,
  createWalletClient,
  custom,
  decodeEventLog,
  erc20Abi,
  formatUnits,
  getAddress,
  recoverTypedDataAddress,
  type Address,
  type Hex,
} from "viem";
import { baseSepolia } from "viem/chains";
import type { WalletProvider } from "./metamask";

export const NETWORK = "eip155:84532";
export const USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e";
export const SELLER = "0x26509a79B8470B05848DaAf506f695b04F39B0dd";
export const SERVICES = {
  agenda: { name: "Agenda", route: "/agenda/cotacoes", amount: "10000" },
  bilheteria: {
    name: "Bilheteria",
    route: "/bilheteria/cotacoes",
    amount: "30000",
  },
  mobilidade: {
    name: "Mobilidade",
    route: "/mobilidade/tempo-de-trajeto",
    amount: "20000",
  },
} as const;
export type Service = keyof typeof SERVICES;
export type Quote = {
  service: Service;
  url: string;
  required: PaymentRequired;
  at: number;
};
export type Pending = {
  account: Address;
  service: Service;
  amount: string;
  nonce: Hex;
  created: number;
  validBefore?: string;
  transaction?: Hex;
};
export type PaymentReview = {
  pending: Pending;
  outcome: "confirmed" | "expired_unused";
  reviewedAt: number;
  transaction?: Hex;
  blockNumber?: string;
  blockHash?: Hex;
  expirySource?: "authorization" | "legacy_policy_300_seconds";
};
export type Result = { transaction: Hex; amount: string; data: unknown };
const KEY = "vale:human-payment:";
export const money = (amount: string | bigint) =>
  formatUnits(BigInt(amount), 6);
const types = {
  TransferWithAuthorization: [
    { name: "from", type: "address" },
    { name: "to", type: "address" },
    { name: "value", type: "uint256" },
    { name: "validAfter", type: "uint256" },
    { name: "validBefore", type: "uint256" },
    { name: "nonce", type: "bytes32" },
  ],
} as const;
const authAbi = [
  {
    type: "function",
    name: "authorizationState",
    stateMutability: "view",
    inputs: [
      { name: "authorizer", type: "address" },
      { name: "nonce", type: "bytes32" },
    ],
    outputs: [{ name: "used", type: "bool" }],
  },
  {
    type: "event",
    name: "AuthorizationUsed",
    inputs: [
      { name: "authorizer", type: "address", indexed: true },
      { name: "nonce", type: "bytes32", indexed: true },
    ],
  },
] as const;
export class PaymentError extends Error {}

export function walletFailure(error: unknown, stage: string) {
  let current = error;
  const seen = new Set<unknown>();
  for (
    let i = 0;
    i < 8 && current && typeof current === "object" && !seen.has(current);
    i++
  ) {
    seen.add(current);
    const item = current as {
      code?: unknown;
      cause?: unknown;
      error?: unknown;
    };
    if (item.code === 4001)
      return "Você recusou a assinatura na MetaMask. Nenhum pedido pago foi enviado.";
    if (item.code === -32002)
      return "Já há uma solicitação aberta na MetaMask. Abra a extensão e conclua ou cancele essa solicitação. Nenhum pedido pago foi enviado.";
    if (item.code === 4100)
      return `A MetaMask não autorizou a conta ou o método na etapa de ${stage} (código 4100). Use Reconectar / autorizar conta e confirme a mesma conta na extensão. Nenhum pedido pago foi enviado.`;
    if (item.code === 4200 || item.code === -32601)
      return "A carteira não oferece assinatura EIP-712 nesta conexão. Use a extensão MetaMask no navegador. Nenhum pedido pago foi enviado.";
    if (item.code === -32602)
      return "A MetaMask rejeitou os parâmetros da assinatura EIP-712. Nenhum pedido pago foi enviado.";
    current = item.cause ?? item.error;
  }
  return `Falha na etapa de ${stage}. Nenhum pedido pago foi enviado. Não foi possível confirmar a causa; não significa que você cancelou.`;
}

const fail = (message: string): never => {
  throw new PaymentError(message);
};
const same = (a: unknown, b: string) =>
  typeof a === "string" && a.toLowerCase() === b.toLowerCase();
const rpc = (provider: WalletProvider) =>
  createPublicClient({
    chain: baseSepolia,
    transport: custom(provider, { retryCount: 0 }),
  });

export async function checkWallet(provider: WalletProvider, account: Address) {
  const chain = await provider.request({ method: "eth_chainId" });
  if (Number(chain) !== 84532) fail("Selecione Base Sepolia na MetaMask.");
  const accounts = await provider.request({ method: "eth_accounts" });
  if (!same(accounts[0], account))
    fail("A conta mudou. Conecte novamente e confira o preço.");
}
export async function balance(provider: WalletProvider, account: Address) {
  await checkWallet(provider, account);
  return rpc(provider).readContract({
    address: USDC,
    abi: erc20Abi,
    functionName: "balanceOf",
    args: [account],
  });
}
export function pending(account: Address): Pending | null {
  const value = localStorage.getItem(KEY + account.toLowerCase());
  if (!value) return null;
  try {
    const p = JSON.parse(value) as Pending;
    if (
      !same(p.account, account) ||
      !Object.hasOwn(SERVICES, p.service) ||
      p.amount !== SERVICES[p.service].amount ||
      !/^0x[0-9a-f]{64}$/i.test(p.nonce) ||
      !Number.isSafeInteger(p.created) ||
      p.created <= 0 ||
      p.created > Date.now() ||
      (p.validBefore !== undefined &&
        (!/^\d+$/.test(p.validBefore) ||
          BigInt(p.validBefore) <= 0n ||
          BigInt(p.validBefore) >
            BigInt(Math.ceil(p.created / 1000)) + 300n)) ||
      (p.transaction !== undefined && !/^0x[0-9a-f]{64}$/i.test(p.transaction))
    )
      return fail("Registro pendente inválido; requer revisão manual.");
    return {
      account: p.account,
      service: p.service,
      amount: p.amount,
      nonce: p.nonce,
      created: p.created,
      ...(p.validBefore !== undefined ? { validBefore: p.validBefore } : {}),
      ...(p.transaction !== undefined ? { transaction: p.transaction } : {}),
    };
  } catch {
    return fail("Registro pendente inválido; requer revisão manual.");
  }
}

export function paymentHistory(account: Address): PaymentReview[] {
  try {
    const history: unknown = JSON.parse(
      localStorage.getItem(KEY + "history:" + account.toLowerCase()) ?? "[]",
    );
    if (
      !Array.isArray(history) ||
      history.some(
        (entry: PaymentReview) =>
          !entry ||
          !entry.pending ||
          !same(entry.pending.account, account) ||
          !Object.hasOwn(SERVICES, entry.pending.service) ||
          entry.pending.amount !== SERVICES[entry.pending.service].amount ||
          !/^0x[0-9a-f]{64}$/i.test(entry.pending.nonce) ||
          !["confirmed", "expired_unused"].includes(entry.outcome) ||
          (entry.transaction !== undefined &&
            !/^0x[0-9a-f]{64}$/i.test(entry.transaction)),
      )
    )
      throw Error();
    return history as PaymentReview[];
  } catch {
    return fail(
      "Histórico local inválido; a pendência foi preservada para revisão.",
    );
  }
}

function archivePayment(review: PaymentReview) {
  const account = review.pending.account;
  const current = pending(account);
  if (!current || current.nonce !== review.pending.nonce)
    fail("O registro mudou durante a conferência. Verifique novamente.");
  // Preserva os metadados financeiros antes de remover apenas o bloqueio ativo.
  localStorage.setItem(
    KEY + "history:" + account.toLowerCase(),
    JSON.stringify([...paymentHistory(account), review]),
  );
  localStorage.removeItem(KEY + account.toLowerCase());
}

async function withPaymentLock<T>(
  account: Address,
  work: () => Promise<T>,
): Promise<T> {
  if (!navigator.locks)
    fail("Use um navegador atualizado em localhost, com suporte a Web Locks.");
  return navigator.locks.request(
    KEY + account.toLowerCase(),
    { ifAvailable: true },
    async (lock) => {
      if (!lock)
        return fail("Há outra compra ou conferência em andamento nesta conta.");
      return work();
    },
  );
}

/** Busca somente o intervalo da autorização; nenhum payload é reenviado. */
async function findPaymentHash(
  client: ReturnType<typeof rpc>,
  p: Pending,
  expiry: bigint,
  tip: bigint,
) {
  async function firstBlock(timestamp: bigint) {
    let lo = 0n,
      hi = tip;
    while (lo < hi) {
      const mid = (lo + hi) / 2n;
      const block = await client.getBlock({ blockNumber: mid });
      if (block.timestamp < timestamp) lo = mid + 1n;
      else hi = mid;
    }
    return lo;
  }
  const start = BigInt(Math.floor(p.created / 1000)) - 600n;
  const from = await firstBlock(start > 0n ? start : 0n);
  const to = await firstBlock(expiry + 600n);
  if (to - from > 20000n)
    fail(
      "A janela de busca não pôde ser delimitada. A pendência permanece para revisão.",
    );
  const hashes = new Set<Hex>();
  for (let n = from; n <= to; n += 1000n) {
    const logs = await client.getLogs({
      address: USDC,
      event: authAbi[1],
      args: { authorizer: p.account, nonce: p.nonce },
      fromBlock: n,
      toBlock: n + 999n < to ? n + 999n : to,
    });
    for (const log of logs)
      if (log.transactionHash) hashes.add(log.transactionHash);
  }
  if (hashes.size !== 1)
    fail(
      "A autorização foi utilizada ou cancelada, mas não localizei uma transferência única. A pendência foi preservada; use o hash ou solicite revisão.",
    );
  return [...hashes][0]!;
}

export async function reviewPending(
  provider: WalletProvider,
  account: Address,
): Promise<PaymentReview> {
  return withPaymentLock(account, async () => {
    const p = pending(account);
    if (!p) return fail("Nenhum pagamento pendente nesta conta.");
    await checkWallet(provider, account);
    const client = rpc(provider);
    const block = await client.getBlock({ blockTag: "finalized" });
    if (block.number === null || !block.hash)
      return fail(
        "A rede não confirmou um bloco finalizado. A pendência foi preservada.",
      );
    // Clientes antigos limitavam a autorização a 300 s antes de gravar created.
    // Usa-se o limite superior conservador, nunca apenas o relógio do navegador.
    const expiry =
      p.validBefore !== undefined
        ? BigInt(p.validBefore)
        : BigInt(Math.ceil(p.created / 1000)) + 300n;
    const used = await client.readContract({
      address: USDC,
      abi: authAbi,
      functionName: "authorizationState",
      args: [p.account, p.nonce],
      blockNumber: block.number,
    });
    let review: PaymentReview;
    if (used) {
      const hash =
        p.transaction ??
        (await findPaymentHash(client, p, expiry, block.number));
      const receipt = await client.getTransactionReceipt({ hash });
      if (receipt.blockNumber > block.number)
        return fail(
          "A transferência ainda não foi finalizada pela rede. Confira novamente depois; não repita a compra.",
        );
      await verifyReceipt(provider, p, hash);
      review = {
        pending: p,
        outcome: "confirmed",
        reviewedAt: Date.now(),
        transaction: hash,
        blockNumber: block.number.toString(),
        blockHash: block.hash,
      };
    } else if (used === false && block.timestamp > expiry) {
      review = {
        pending: p,
        outcome: "expired_unused",
        reviewedAt: Date.now(),
        blockNumber: block.number.toString(),
        blockHash: block.hash,
        expirySource:
          p.validBefore !== undefined
            ? "authorization"
            : "legacy_policy_300_seconds",
      };
    } else {
      return fail(
        "A rede ainda não confirmou a expiração desta autorização. Aguarde a finalização e confira novamente; não repita a compra.",
      );
    }
    await checkWallet(provider, account);
    archivePayment(review);
    return review;
  });
}
export function validateOffer(offer: PaymentRequirements, service: Service) {
  if (
    offer.scheme !== "exact" ||
    offer.network !== NETWORK ||
    !same(offer.asset, USDC) ||
    !same(offer.payTo, SELLER) ||
    offer.amount !== SERVICES[service].amount ||
    offer.maxTimeoutSeconds < 1 ||
    offer.maxTimeoutSeconds > 300 ||
    offer.extra?.name !== "USDC" ||
    offer.extra?.version !== "2" ||
    (offer.extra?.assetTransferMethod &&
      offer.extra.assetTransferMethod !== "eip3009")
  )
    fail(
      "Oferta fora da política: rede, USDC, destinatário ou preço não autorizado.",
    );
}
export async function quote(
  service: Service,
  params: Record<string, string>,
): Promise<Quote> {
  const url = new URL("/seller" + SERVICES[service].route, location.origin);
  url.search = new URLSearchParams(params).toString();
  const response = await fetch(url, {
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(40000),
  });
  if (response.status !== 402)
    fail(
      `Esperado HTTP 402; recebido ${response.status}. Confira os parâmetros.`,
    );
  const http = new x402HTTPClient(new x402Client());
  const parsed = PaymentRequiredV2Schema.safeParse(
    http.getPaymentRequiredResponse((n) => response.headers.get(n)),
  );
  if (
    !parsed.success ||
    parsed.data.accepts.length !== 1 ||
    Object.keys(parsed.data.extensions ?? {}).length
  )
    fail("Apenas uma oferta x402 v2 sem extensões é permitida.");
  const required = parsed.data as unknown as PaymentRequired;
  validateOffer(required.accepts[0], service);
  return { service, url: url.href, required, at: Date.now() };
}
export function validateQuote(q: Quote) {
  const url = new URL(q.url);
  if (
    url.origin !== location.origin ||
    url.pathname !== "/seller" + SERVICES[q.service].route ||
    url.username ||
    url.password ||
    url.hash ||
    Date.now() - q.at > 120000 ||
    q.at > Date.now() ||
    q.required.x402Version !== 2 ||
    q.required.accepts.length !== 1 ||
    Object.keys(q.required.extensions ?? {}).length
  )
    fail("Cotação expirada ou destino inválido. Confira o preço novamente.");
  validateOffer(q.required.accepts[0], q.service);
}

export async function verifyReceipt(
  provider: WalletProvider,
  p: Pending,
  hash: Hex,
) {
  await checkWallet(provider, p.account);
  if (!/^0x[0-9a-f]{64}$/i.test(hash))
    fail("Informe um hash de transação válido.");
  const receipt = await rpc(provider).getTransactionReceipt({ hash });
  if (receipt.status !== "success") fail("Transferência ainda não confirmada.");
  let transfer = false,
    authorization = false;
  for (const log of receipt.logs) {
    if (!same(log.address, USDC)) continue;
    try {
      const e = decodeEventLog({
        abi: erc20Abi,
        data: log.data,
        topics: log.topics,
      });
      if (
        e.eventName === "Transfer" &&
        same(e.args.from, p.account) &&
        same(e.args.to, SELLER) &&
        e.args.value === BigInt(p.amount)
      )
        transfer = true;
    } catch {
      /* Outro evento do contrato. */
    }
    try {
      const e = decodeEventLog({
        abi: authAbi,
        data: log.data,
        topics: log.topics,
      });
      if (same(e.args.authorizer, p.account) && same(e.args.nonce, p.nonce))
        authorization = true;
    } catch {
      /* Outro evento do contrato. */
    }
  }
  if (!transfer || !authorization)
    fail("Recibo não comprova o valor e a autorização desta compra.");
}
export async function reconcile(
  provider: WalletProvider,
  account: Address,
  hash: Hex,
) {
  return withPaymentLock(account, async () => {
    const p = pending(account);
    if (!p) return fail("Nenhum pagamento pendente nesta conta.");
    await verifyReceipt(provider, p, hash);
    await checkWallet(provider, account);
    archivePayment({
      pending: p,
      outcome: "confirmed",
      reviewedAt: Date.now(),
      transaction: hash,
    });
  });
}

export async function pay(
  provider: WalletProvider,
  account: Address,
  q: Quote,
  sessionValid: () => boolean = () => true,
): Promise<Result> {
  if (!navigator.locks)
    fail("Use um navegador atualizado em localhost, com suporte a Web Locks.");
  return navigator.locks.request(
    KEY + account.toLowerCase(),
    { ifAvailable: true },
    async (lock) => {
      if (!lock) return fail("Há outra compra em andamento nesta conta.");
      if (!sessionValid())
        fail("Sessão expirada. Entre novamente antes de pagar.");
      validateQuote(q);
      if (pending(account))
        fail("Há pagamento pendente. Reconcilie antes de comprar novamente.");
      if (
        (await balance(provider, account)) < BigInt(SERVICES[q.service].amount)
      )
        fail("Saldo USDC de teste insuficiente na sua carteira.");
      const wallet = createWalletClient({
        account,
        chain: baseSepolia,
        transport: custom(provider, { retryCount: 0 }),
      });
      let intent: Pending | null = null;
      let sent = false;
      let stage = "preparação x402";
      const key = KEY + account.toLowerCase();
      const signer: ClientEvmSigner = {
        address: account,
        async signTypedData(input) {
          if (!sessionValid())
            fail("Sessão expirada. Entre novamente antes de pagar.");
          validateQuote(q);
          await checkWallet(provider, account);
          const d = input.domain,
            m = input.message,
            now = BigInt(Math.floor(Date.now() / 1000));
          if (
            d.name !== "USDC" ||
            d.version !== "2" ||
            Number(d.chainId) !== 84532 ||
            !same(d.verifyingContract, USDC) ||
            input.primaryType !== "TransferWithAuthorization" ||
            JSON.stringify(input.types.TransferWithAuthorization) !==
              JSON.stringify(types.TransferWithAuthorization) ||
            !same(m.from, account) ||
            !same(m.to, SELLER) ||
            String(m.value) !== SERVICES[q.service].amount ||
            !/^\d+$/.test(String(m.validBefore)) ||
            !/^\d+$/.test(String(m.validAfter)) ||
            BigInt(String(m.validAfter)) > now ||
            BigInt(String(m.validBefore)) <= now ||
            BigInt(String(m.validBefore)) > now + 300n ||
            typeof m.nonce !== "string" ||
            !/^0x[0-9a-f]{64}$/i.test(m.nonce)
          )
            fail("Autorização de assinatura fora da política.");
          const message = {
            from: account,
            to: SELLER as Address,
            value: BigInt(String(m.value)),
            validAfter: BigInt(String(m.validAfter)),
            validBefore: BigInt(String(m.validBefore)),
            nonce: m.nonce as Hex,
          };
          const data = {
            domain: {
              name: "USDC",
              version: "2",
              chainId: 84532,
              verifyingContract: USDC as Address,
            },
            types,
            primaryType: "TransferWithAuthorization" as const,
            message,
          };
          intent = {
            account,
            service: q.service,
            amount: SERVICES[q.service].amount,
            nonce: message.nonce,
            created: Date.now(),
            validBefore: message.validBefore.toString(),
          };
          // Gravar somente metadados antes da aprovação, nunca assinatura/payload.
          localStorage.setItem(key, JSON.stringify(intent));
          stage = "solicitação de assinatura na MetaMask";
          const signature = await wallet.signTypedData(data);
          stage = "verificação da assinatura";
          if (
            !same(
              await recoverTypedDataAddress({ ...data, signature }),
              account,
            )
          )
            fail("Assinatura não corresponde à conta conectada.");
          return signature;
        },
      };
      try {
        const client = new x402Client();
        client.register(NETWORK, new ExactEvmScheme(signer));
        const payload = await client.createPaymentPayload(q.required);
        const http = new x402HTTPClient(client);
        if (!intent) fail("Nenhuma autorização foi assinada.");
        stage = "conferência da conta após assinatura";
        await checkWallet(provider, account);
        validateQuote(q);
        if (!sessionValid())
          fail("Sessão expirada. Nenhum pedido pago foi enviado.");
        stage = "codificação do pagamento";
        const headers = http.encodePaymentSignatureHeader(payload);
        sent = true;
        const response = await fetch(q.url, {
          headers,
          credentials: "omit",
          redirect: "error",
          cache: "no-store",
          signal: AbortSignal.timeout(40000),
        });
        const settlement = http.getPaymentSettleResponse((n) =>
          response.headers.get(n),
        );
        if (!settlement.success || settlement.network !== NETWORK)
          fail("Seller não confirmou a liquidação. Não repita o pagamento.");
        const hash = settlement.transaction as Hex;
        if (/^0x[0-9a-f]{64}$/i.test(hash))
          localStorage.setItem(
            key,
            JSON.stringify({ ...pending(account), transaction: hash }),
          );
        await verifyReceipt(provider, intent!, hash);
        if (!response.ok)
          fail(
            "Pagamento confirmado, mas o recurso falhou. Consulte o explorador e o operador; não repita a compra.",
          );
        const data: unknown = await response.json();
        archivePayment({
          pending: pending(account)!,
          outcome: "confirmed",
          reviewedAt: Date.now(),
          transaction: hash,
        });
        return {
          transaction: hash,
          amount: SERVICES[q.service].amount,
          data,
        };
      } catch (error) {
        if (!sent) localStorage.removeItem(key);
        if (error instanceof PaymentError) throw error;
        return fail(
          sent
            ? "Pagamento sem confirmação. Confira a transação no explorador e reconcilie; não compre novamente."
            : walletFailure(error, stage),
        );
      }
    },
  );
}
