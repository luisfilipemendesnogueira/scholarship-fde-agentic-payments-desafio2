import type { EIP1193Provider } from "viem";

export type WalletProvider = EIP1193Provider & {
  on?: (event: string, listener: () => void) => void;
  removeListener?: (event: string, listener: () => void) => void;
};

export function discoverMetaMask(found: (provider: WalletProvider) => void) {
  const listener = (event: Event) => {
    const detail = (event as CustomEvent).detail;
    if (
      detail?.info?.rdns === "io.metamask" &&
      typeof detail?.provider?.request === "function"
    )
      found(detail.provider);
  };
  window.addEventListener("eip6963:announceProvider", listener);
  window.dispatchEvent(new Event("eip6963:requestProvider"));
  return () => window.removeEventListener("eip6963:announceProvider", listener);
}

export async function switchToSepolia(provider: WalletProvider) {
  try {
    await provider.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: "0x14a34" }],
    });
  } catch (error) {
    const code =
      (error as { code?: number; cause?: { code?: number } })?.code ??
      (error as { cause?: { code?: number } })?.cause?.code;
    if (code !== 4902) throw error;
    await provider.request({
      method: "wallet_addEthereumChain",
      params: [
        {
          chainId: "0x14a34",
          chainName: "Base Sepolia",
          nativeCurrency: { name: "Ether", symbol: "ETH", decimals: 18 },
          rpcUrls: ["https://sepolia.base.org"],
          blockExplorerUrls: ["https://base-sepolia.blockscout.com"],
        },
      ],
    });
    await provider.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: "0x14a34" }],
    });
  }
}
