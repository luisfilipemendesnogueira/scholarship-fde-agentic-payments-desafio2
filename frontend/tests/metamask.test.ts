import { describe, expect, it, vi } from "vitest";
import {
  discoverMetaMask,
  switchToSepolia,
  type WalletProvider,
} from "../src/services/metamask";
describe("descoberta MetaMask", () => {
  it("seleciona MetaMask por EIP-6963 e remove listener", () => {
    const found = vi.fn();
    const stop = discoverMetaMask(found);
    const provider = { request: vi.fn() };
    window.dispatchEvent(
      new CustomEvent("eip6963:announceProvider", {
        detail: { info: { rdns: "outro" }, provider },
      }),
    );
    expect(found).not.toHaveBeenCalled();
    window.dispatchEvent(
      new CustomEvent("eip6963:announceProvider", {
        detail: { info: { rdns: "io.metamask" }, provider },
      }),
    );
    expect(found).toHaveBeenCalledWith(provider);
    stop();
    window.dispatchEvent(
      new CustomEvent("eip6963:announceProvider", {
        detail: { info: { rdns: "io.metamask" }, provider },
      }),
    );
    expect(found).toHaveBeenCalledTimes(1);
  });
  it("adiciona Base Sepolia quando a carteira não conhece a rede", async () => {
    const request = vi
      .fn()
      .mockRejectedValueOnce({ code: 4902 })
      .mockResolvedValue(null);
    await switchToSepolia({ request } as unknown as WalletProvider);
    expect(request.mock.calls.map(([p]) => p.method)).toEqual([
      "wallet_switchEthereumChain",
      "wallet_addEthereumChain",
      "wallet_switchEthereumChain",
    ]);
  });
  it("não tenta adicionar rede após recusa do usuário", async () => {
    const request = vi.fn().mockRejectedValue({ code: 4001 });
    await expect(
      switchToSepolia({ request } as unknown as WalletProvider),
    ).rejects.toEqual({ code: 4001 });
    expect(request).toHaveBeenCalledTimes(1);
  });
});
