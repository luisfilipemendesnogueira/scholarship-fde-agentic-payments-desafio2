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
import HumanQueryResult, {
  readableDay,
  type DisplayedQuery,
} from "../components/HumanQueryResult";
import { DEMO_SESSION_DATES } from "../data/simulatedSchedule";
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
  reviewPending,
  paymentHistory,
  PaymentError,
  type Quote,
  type Service,
  type PaymentReview,
} from "../services/humanPayment";

type Catalog = {
  ofertas: {
    id: string;
    cobertura: string;
    atualizacao: string;
    trajetos?: [string, string][];
  }[];
};
const initialLocations: Record<string, string> = {
  "parque-das-cachoeiras": "Parque das Cachoeiras",
  "centro-cultural-usiminas": "Centro Cultural Usiminas",
  "parque-ipanema": "Parque Ipanema",
  "centro-cultural-aperam": "Centro Cultural Aperam",
  usipa: "Usipa — CEBUS e atividades educativas",
};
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
  const [result, setResult] = useState<DisplayedQuery>();
  const [catalog, setCatalog] = useState<Catalog>();
  const [locations, setLocations] = useState(initialLocations);
  const [history, setHistory] = useState<PaymentReview[]>([]);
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
    fetch("/seller/catalogo/atracoes", {
      credentials: "omit",
      signal: controller.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data: { atracoes: { id: string; nome: string }[] }) => {
        const names = Object.fromEntries(
          data.atracoes
            .filter(
              (a) => typeof a.id === "string" && typeof a.nome === "string",
            )
            .map((a) => [a.id, a.nome]),
        );
        setLocations({ ...initialLocations, ...names });
      })
      .catch(() => {
        /* Mantém os nomes locais; a cobertura vem das ofertas. */
      });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (!provider) return;
    const reset = () => {
      setAccount(undefined);
      setOffer(undefined);
      setAmount(undefined);
      setUncertain(false);
      setHistory([]);
      setResult(undefined);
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
          setHistory(paymentHistory(account));
        } catch {
          setUncertain(true);
        }
      }
      lock.current = false;
      setBusy(false);
    }
  }
  const description = catalog?.ofertas.find((o) => o.id === service);
  const pairs =
    catalog?.ofertas.find((o) => o.id === "mobilidade")?.trajetos ?? [];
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
                if (selected !== account) setResult(undefined);
                setAmount(money(value));
                setUncertain(Boolean(p));
                setHistory(paymentHistory(selected));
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
                    aria-describedby={
                      service !== "mobilidade" ? "human-dates-help" : undefined
                    }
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
              <p>
                {service === "agenda"
                  ? "Horários, atividades e preços de referência. Não confirma vagas nem preço final."
                  : service === "bilheteria"
                    ? "Horários, preço final por pessoa e vagas informadas por sessão."
                    : "Duração e chegada estimada para o trajeto e transporte escolhidos."}
              </p>
              {service !== "mobilidade" && (
                <div className="human-demo-dates" id="human-dates-help">
                  <p>Datas com programação simulada nesta demo:</p>
                  <div
                    className="human-date-options"
                    role="group"
                    aria-label="Datas com programação simulada"
                  >
                    {DEMO_SESSION_DATES.map((date) => (
                      <button
                        type="button"
                        key={date}
                        aria-pressed={day === date}
                        onClick={() => setDay(date)}
                      >
                        {readableDay(date)}
                      </button>
                    ))}
                  </div>
                  {day && !DEMO_SESSION_DATES.some((date) => date === day) && (
                    <p className="human-date-warning" role="status">
                      Não há programação cadastrada nesta demo para{" "}
                      {readableDay(day)}. Uma consulta nessa data pode retornar
                      vazia; escolha uma das datas acima para ver as opções
                      cadastradas.
                    </p>
                  )}
                  <small>
                    As datas indicam programação cadastrada, não disponibilidade
                    de vagas. Você pode escolher outra data no campo acima.
                  </small>
                </div>
              )}
              {description && (
                <details className="human-disclosure">
                  <summary>Cobertura desta consulta</summary>
                  <p className="human-disclosure-body">
                    {description.cobertura}
                  </p>
                </details>
              )}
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
                  setResult({ ...paid, service: offer.service });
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
              Você pode conferir a autorização na rede mesmo sem saber o hash.
            </p>
            <p>
              A conferência não pede assinatura nem faz um novo pagamento. Se a
              rede comprovar que a autorização expirou sem uso, novas compras
              serão liberadas e o registro ficará no histórico. Não apague os
              dados do site para tentar novamente.
            </p>
            <button
              className="botao"
              disabled={busy || !account}
              onClick={() =>
                void action(async () => {
                  const review = await reviewPending(provider!, account!);
                  setUncertain(false);
                  setOffer(undefined);
                  setHash(review.transaction ?? "");
                  setHistory(paymentHistory(account!));
                  setMessage(
                    review.outcome === "expired_unused"
                      ? "A rede confirmou: a autorização expirou sem pagamento. O registro foi preservado no histórico. Confira um novo preço antes de aprovar outra compra."
                      : "Transferência localizada e confirmada. O comprovante foi preservado no histórico. Não pague a mesma consulta novamente; solicite ao operador a recuperação do recurso.",
                  );
                })
              }
            >
              Verificar pendência na rede · sem pagamento
            </button>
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
                  setOffer(undefined);
                  setHistory(paymentHistory(account!));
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
        {result && <HumanQueryResult result={result} names={locations} />}
        {history.length > 0 && (
          <details className="human-card human-history">
            <summary>
              Histórico de pagamentos conferidos <span>({history.length})</span>
            </summary>
            <div className="human-history-list">
              {[...history].reverse().map((review, index) => (
                <div
                  className="human-history-entry"
                  key={`${review.pending.nonce}:${index}`}
                >
                  <p>
                    {SERVICES[review.pending.service]?.name} ·{" "}
                    {money(review.pending.amount)} USDC de teste —{" "}
                    {review.outcome === "confirmed"
                      ? "Transferência confirmada"
                      : "Autorização expirada sem pagamento"}
                  </p>
                  <small>
                    Conferido em{" "}
                    {new Date(review.reviewedAt).toLocaleString("pt-BR", {
                      timeZone: "America/Sao_Paulo",
                    })}
                  </small>
                  {review.transaction && (
                    <a
                      className="human-back"
                      href={`https://base-sepolia.blockscout.com/tx/${review.transaction}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Ver comprovante <ExternalLink size={14} />
                    </a>
                  )}
                </div>
              ))}
            </div>
          </details>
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
