import { useEffect, useRef, useState } from "react";
import { ExternalLink, RefreshCw, Wallet } from "lucide-react";
import { ApiError, request } from "../services/api";

interface WalletBalance {
  endereco: string;
  saldo_unidades: string;
  consultado_em: string;
}

export default function WalletPanel({
  token,
  completedTaskId,
}: {
  token: string;
  completedTaskId: string;
}) {
  const [balance, setBalance] = useState<WalletBalance | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const lastStarted = useRef(0);

  useEffect(() => {
    const refresh = () => {
      if (
        document.visibilityState !== "visible" ||
        navigator.onLine === false ||
        Date.now() - lastStarted.current < 15000
      )
        return;
      setRevision((value) => value + 1);
    };
    const timer = window.setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [token]);

  useEffect(() => {
    const controller = new AbortController();
    lastStarted.current = Date.now();
    setLoading(true);
    setError("");
    async function load() {
      try {
        const data = await request(
          "/buyer/carteira",
          token,
          undefined,
          controller.signal,
        );
        if (
          data.rede !== "eip155:84532" ||
          data.ativo !== "0x036CbD53842c5426634e7929541eC2318f3dCF7e" ||
          data.endereco !== "0x56f068ba9Fed604E60d9fE50fa73B83F5dA7aB9f" ||
          data.decimais !== 6 ||
          data.compartilhada !== true ||
          typeof data.saldo_unidades !== "string" ||
          !/^(0|[1-9]\d{0,77})$/.test(data.saldo_unidades) ||
          BigInt(data.saldo_unidades) >= 2n ** 256n ||
          typeof data.consultado_em !== "string" ||
          !Number.isFinite(Date.parse(data.consultado_em))
        )
          throw new Error("Resposta de carteira incompatível.");
        if (!controller.signal.aborted) setBalance(data);
      } catch (err) {
        if (!controller.signal.aborted)
          setError(
            err instanceof ApiError && [401, 403].includes(err.status)
              ? "Sessão expirada. Entre novamente para consultar o saldo."
              : "Não foi possível atualizar o saldo. Tente novamente.",
          );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [token, completedTaskId, revision]);

  const units = balance ? BigInt(balance.saldo_unidades) : null;
  const formatted =
    units === null
      ? "—"
      : `${(units / 1_000_000n).toLocaleString("pt-BR")},${(units % 1_000_000n).toString().padStart(6, "0")}`;

  return (
    <section className="wallet-panel panel" aria-label="Carteira do comprador">
      <div className="panel-title">
        <span className="icon-box">
          <Wallet size={18} />
        </span>
        <h3>Carteira do comprador</h3>
        <button
          type="button"
          className="icon-button wallet-refresh"
          aria-label="Atualizar saldo da carteira"
          disabled={loading}
          onClick={() => setRevision((value) => value + 1)}
        >
          <RefreshCw size={16} className={loading ? "spin" : undefined} />
        </button>
      </div>
      <div className="wallet-balance" aria-live="polite" aria-busy={loading}>
        <span>
          {error && balance ? "Último saldo consultado" : "Saldo na rede"}
        </span>
        <strong>{formatted}</strong>
        <small>USDC de teste · Base Sepolia</small>
      </div>
      {loading && <p role="status">Consultando saldo…</p>}
      {error && (
        <p className="warning" role="status">
          {error}
        </p>
      )}
      {balance && (
        <>
          <a
            className="wallet-address"
            href={`https://base-sepolia.blockscout.com/address/${balance.endereco}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            <code>
              {balance.endereco.slice(0, 8)}…{balance.endereco.slice(-6)}
            </code>
            <ExternalLink size={13} />
          </a>
          <p className="wallet-updated">
            Consultado às{" "}
            {new Date(balance.consultado_em).toLocaleTimeString("pt-BR")}
          </p>
        </>
      )}
      <p className="wallet-note">
        Carteira compartilhada da demonstração. O saldo não é o teto nem o
        disponível deste pedido.
      </p>
    </section>
  );
}
