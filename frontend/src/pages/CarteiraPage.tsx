import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Compass,
  ExternalLink,
  Moon,
  Sun,
  Wallet,
} from "lucide-react";
import { getAddress, type Address, type Hex } from "viem";
import {
  discoverMetaMask,
  switchToSepolia,
  type WalletProvider,
} from "../services/metamask";
import {
  SERVICES,
  SELLER,
  USDC,
  balance,
  money,
  pay,
  pending,
  quote,
  reconcile,
  PaymentError,
  type Quote,
  type Result,
  type Service,
} from "../services/humanPayment";

type Catalog = {
  ofertas: { id: string; cobertura: string; atualizacao: string }[];
};
const locations = {
  "parque-das-cachoeiras": "Parque das Cachoeiras",
  "centro-cultural-usiminas": "Centro Cultural Usiminas",
  "parque-ipanema": "Parque Ipanema",
  "centro-cultural-aperam": "Centro Cultural Aperam",
};
const pairs = [
  ["parque-das-cachoeiras", "centro-cultural-usiminas"],
  ["parque-ipanema", "centro-cultural-usiminas"],
  ["centro-cultural-usiminas", "centro-cultural-aperam"],
];
export default function CarteiraPage({
  embedded = false,
  onBack,
  sessionValid = () => true,
}: {
  embedded?: boolean;
  onBack?: () => void;
  sessionValid?: () => boolean;
}) {
  const [provider, setProvider] = useState<WalletProvider>();
  const [account, setAccount] = useState<Address>();
  const [amount, setAmount] = useState<string>();
  const [service, setService] = useState<Service>("agenda");
  const [day, setDay] = useState(new Date().toISOString().slice(0, 10));
  const [time, setTime] = useState("14:00");
  const [from, setFrom] = useState("parque-das-cachoeiras");
  const [to, setTo] = useState("centro-cultural-usiminas");
  const [transport, setTransport] = useState("carro");
  const [offer, setOffer] = useState<Quote>();
  const [result, setResult] = useState<Result>();
  const [catalog, setCatalog] = useState<Catalog>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const [hash, setHash] = useState("");
  const [theme, setTheme] = useState(() =>
    localStorage.getItem("vale:theme") === "dark" ? "dark" : "light",
  );
  const lock = useRef(false);
  useEffect(() => discoverMetaMask(setProvider), []);
  useEffect(() => {
    if (embedded) return;
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("vale:theme", theme);
  }, [theme, embedded]);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/seller/catalogo/ofertas", {
      credentials: "omit",
      signal: controller.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setCatalog)
      .catch(() => {
        if (!controller.signal.aborted)
          setMessage(
            "Não foi possível carregar o catálogo público. Confira a conexão.",
          );
      });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (!provider) return;
    const reset = () => {
      setAccount(undefined);
      setOffer(undefined);
      setAmount(undefined);
      setMessage("A rede ou conta mudou. Conecte novamente.");
    };
    for (const event of ["accountsChanged", "chainChanged", "disconnect"])
      provider.on?.(event, reset);
    return () => {
      for (const event of ["accountsChanged", "chainChanged", "disconnect"])
        provider.removeListener?.(event, reset);
    };
  }, [provider]);
  useEffect(() => {
    setOffer(undefined);
  }, [service, day, time, from, to, transport, account]);
  useEffect(() => {
    if (!account || !provider) return;
    let active = true;
    const refresh = async () => {
      if (document.hidden) return;
      try {
        const value = await balance(provider, account);
        if (active) setAmount(money(value));
      } catch {
        if (active) setAmount(undefined);
      }
    };
    void refresh();
    const timer = setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [account, provider]);
  async function action(work: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    try {
      await work();
    } catch (e) {
      setMessage(
        e instanceof PaymentError
          ? e.message
          : "Operação cancelada ou indisponível. Confira a MetaMask e a conexão.",
      );
    } finally {
      if (account) {
        try {
          setUncertain(Boolean(pending(account)));
        } catch {
          setUncertain(true);
        }
      }
      lock.current = false;
      setBusy(false);
    }
  }
  const description = catalog?.ofertas.find((o) => o.id === service);
  return (
    <div className="human-page">
      {!embedded && (
        <header className="human-header">
          <a href="/">
            <img src="/logo-vale.svg" alt="Viagens no Vale do Aço" />
          </a>
          <button
            className="icon-button"
            aria-label="Alternar tema"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun /> : <Moon />}
          </button>
        </header>
      )}
      <main className="human-main">
        {onBack ? (
          <button className="human-back" onClick={onBack}>
            <ArrowLeft size={16} /> Voltar ao chat
          </button>
        ) : (
          <a className="human-back" href="/">
            <ArrowLeft size={16} /> Voltar ao chat
          </a>
        )}
        <div className="human-heading">
          <Compass />
          <div>
            <p>VIAGENS NO VALE DO AÇO</p>
            <h1>Uma consulta, sua escolha.</h1>
          </div>
        </div>
        <p>
          Consulte agenda, vagas ou trajetos pagando com sua própria MetaMask.
          Acesso protegido pelo Cognito. Dados turísticos simulados.
        </p>
        <section className="human-card" aria-label="Sua carteira">
          <h2>
            <Wallet size={20} /> Sua carteira
          </h2>
          <p>Base Sepolia · USDC de teste</p>
          {account ? (
            <>
              <code className="human-address">{account}</code>
              <a
                className="human-back"
                href={`https://base-sepolia.blockscout.com/address/${account}`}
                target="_blank"
                rel="noopener noreferrer"
              >
                Ver carteira no explorador <ExternalLink size={14} />
              </a>
              <p>
                Saldo: <strong>{amount ?? "indisponível"}</strong> USDC de teste
              </p>
            </>
          ) : (
            <p>
              Essa carteira é sua. O saldo e o teto do agente com KMS são
              separados.
            </p>
          )}
          {!provider && (
            <p>
              Instale ou desbloqueie a extensão MetaMask e recarregue esta
              página no navegador do computador.
            </p>
          )}
          <button
            className="botao"
            disabled={busy || !provider}
            onClick={() =>
              void action(async () => {
                await provider!.request({
                  method: "wallet_requestPermissions",
                  params: [{ eth_accounts: {} }],
                });
                await switchToSepolia(provider!);
                const accounts = await provider!.request({
                  method: "eth_requestAccounts",
                });
                if (!accounts[0])
                  throw new PaymentError("Nenhuma conta selecionada.");
                const selected = getAddress(accounts[0]);
                const value = await balance(provider!, selected);
                const p = pending(selected);
                setAccount(selected);
                setAmount(money(value));
                setUncertain(Boolean(p));
                setOffer(undefined);
              })
            }
          >
            {busy
              ? "Aguarde…"
              : account
                ? "Reconectar / autorizar conta"
                : "Conectar MetaMask · Base Sepolia"}
          </button>
          {account && (
            <button
              className="human-back"
              disabled={busy}
              onClick={() =>
                void action(async () => {
                  const chain = await provider!.request({
                    method: "eth_chainId",
                  });
                  if (Number(chain) !== 84532)
                    throw new PaymentError(
                      "Selecione Base Sepolia antes de adicionar o USDC de teste.",
                    );
                  const added = await provider!.request({
                    method: "wallet_watchAsset",
                    params: {
                      type: "ERC20",
                      options: { address: USDC, symbol: "USDC", decimals: 6 },
                    },
                  });
                  setMessage(
                    added
                      ? "USDC de teste adicionado à lista da MetaMask. Selecione Base Sepolia para ver o saldo."
                      : "A MetaMask não confirmou a inclusão do token. Nenhum pagamento foi enviado.",
                  );
                })
              }
            >
              Mostrar USDC de teste na MetaMask
            </button>
          )}
        </section>
        <section className="human-card">
          <h2>Escolha a informação</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void action(async () => {
                setOffer(undefined);
                setResult(undefined);
                if (
                  service === "mobilidade" &&
                  !pairs.some(
                    ([a, b]) =>
                      (from === a && to === b) || (from === b && to === a),
                  )
                )
                  throw new PaymentError(
                    "Trajeto fora da cobertura simulada. Consulte o catálogo abaixo.",
                  );
                const params: Record<string, string> =
                  service === "mobilidade"
                    ? {
                        origem: from,
                        destino: to,
                        saida: `${day}T${time}:00-03:00`,
                        meio: transport,
                      }
                    : { data: day };
                setOffer(await quote(service, params));
              });
            }}
          >
            <fieldset disabled={busy}>
              <div className="human-fields">
                <label>
                  Serviço
                  <select
                    value={service}
                    onChange={(e) => setService(e.target.value as Service)}
                  >
                    {Object.entries(SERVICES).map(([id, s]) => (
                      <option key={id} value={id}>
                        {s.name} · {money(s.amount)} USDC
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Data
                  <input
                    type="date"
                    required
                    value={day}
                    onChange={(e) => setDay(e.target.value)}
                  />
                </label>
                {service === "mobilidade" && (
                  <>
                    <label>
                      Origem
                      <select
                        value={from}
                        onChange={(e) => setFrom(e.target.value)}
                      >
                        {Object.entries(locations).map(([id, name]) => (
                          <option key={id} value={id}>
                            {name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Destino
                      <select
                        value={to}
                        onChange={(e) => setTo(e.target.value)}
                      >
                        {Object.entries(locations).map(([id, name]) => (
                          <option key={id} value={id}>
                            {name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Saída · Brasília
                      <input
                        type="time"
                        required
                        value={time}
                        onChange={(e) => setTime(e.target.value)}
                      />
                    </label>
                    <label>
                      Transporte
                      <select
                        value={transport}
                        onChange={(e) => setTransport(e.target.value)}
                      >
                        {Object.entries({
                          carro: "Carro",
                          onibus: "Ônibus",
                          a_pe: "A pé",
                          bicicleta: "Bicicleta",
                        }).map(([id, name]) => (
                          <option key={id} value={id}>
                            {name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </>
                )}
              </div>
              <p>{description?.cobertura}</p>
              <small>{description?.atualizacao}</small>
              <button className="botao" type="submit">
                Conferir preço · sem pagamento
              </button>
            </fieldset>
          </form>
        </section>
        {offer && (
          <section className="human-card human-checkout">
            <h2>Confira antes de aprovar</h2>
            <p>Oferta HTTP 402 · x402 v2 exact</p>
            <p>
              <strong>
                {SERVICES[offer.service].name} ·{" "}
                {money(SERVICES[offer.service].amount)} USDC de teste
              </strong>
            </p>
            <p>
              Destinatário: <code className="human-address">{SELLER}</code>
            </p>
            <p>
              A cotação vale por dois minutos. A MetaMask pedirá uma assinatura
              para esse valor exato.
            </p>
            <button
              className="botao"
              disabled={busy || !account || uncertain}
              onClick={() =>
                void action(async () => {
                  if (!provider || !account) return;
                  setOffer(undefined);
                  const paid = await pay(
                    provider,
                    account,
                    offer,
                    sessionValid,
                  );
                  setResult(paid);
                  try {
                    setAmount(money(await balance(provider, account)));
                  } catch {
                    setAmount(undefined);
                  }
                })
              }
            >
              Aprovar pagamento na MetaMask
            </button>
            {!account && <p>Conecte a carteira para aprovar.</p>}
          </section>
        )}
        {uncertain && (
          <section className="human-card human-warning">
            <h2>Pagamento pendente de conferência</h2>
            <p>
              Não repita a compra. O registro foi preservado neste navegador.
              Confira o histórico da sua carteira e informe o hash da
              transferência para reconciliar a mesma autorização.
            </p>
            <p>
              Se não houve transferência, solicite revisão operacional. Não
              apague os dados do site para tentar novamente.
            </p>
            <label>
              Hash da transação
              <input
                value={hash}
                onChange={(e) => setHash(e.target.value.trim())}
                placeholder="0x…"
              />
            </label>
            <button
              className="botao"
              disabled={busy || !account || !hash}
              onClick={() =>
                void action(async () => {
                  await reconcile(provider!, account!, hash as Hex);
                  setUncertain(false);
                  setMessage(
                    "Transferência confirmada. A reconciliação não recupera automaticamente o recurso; não é necessário pagar novamente para reconciliar.",
                  );
                })
              }
            >
              Conferir transação · sem novo pagamento
            </button>
          </section>
        )}
        {message && (
          <p role="alert" className="human-card human-warning">
            {message}
          </p>
        )}
        {result && (
          <section className="human-card">
            <h2>Consulta confirmada</h2>
            <p>
              Gasto: <strong>{money(result.amount)} USDC de teste</strong>
            </p>
            <a
              className="human-back"
              href={`https://base-sepolia.blockscout.com/tx/${result.transaction}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              Ver comprovante <ExternalLink size={16} />
            </a>
            <code className="human-address">{result.transaction}</code>
            <pre>{JSON.stringify(result.data, null, 2)}</pre>
          </section>
        )}
        <footer>
          Programação, preços, vagas e trajetos são simulados. Consultas não
          reservam ingressos. Esta página está em localhost; o seller está na
          AWS. Nenhuma chave privada é solicitada.
        </footer>
      </main>
    </div>
  );
}
