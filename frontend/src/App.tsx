import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  ArrowRight,
  Bike,
  Check,
  CheckCheck,
  ChevronDown,
  Compass,
  Download,
  ExternalLink,
  Leaf,
  LoaderCircle,
  LockKeyhole,
  LogOut,
  MapPin,
  Menu,
  MessageSquare,
  Moon,
  Plus,
  Send,
  Settings2,
  Sun,
  Ticket,
  UserRound,
  X,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ApiError,
  money,
  request,
  signOut,
  terminal,
  validTaskId,
  type Session,
  type Task,
} from "./services/api";
import {
  conversationRequest,
  conversationTotals,
  hasUnfinished,
  type Turn,
} from "./utils/conversation";
import LoginPage from "./pages/LoginPage";
import BudgetPanel from "./components/BudgetPanel";
import Destinations from "./components/Destinations";
import { suggestions } from "./data/catalog";

const storageKey = (user: string) => `vale:tarefa:${user}`;
const themeKey = "vale:theme";
type Theme = "light" | "dark";
const initialTheme = (): Theme => {
  try {
    return localStorage.getItem(themeKey) === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
};
const labels: Record<string, string> = {
  pendente: "Na fila",
  em_execucao: "Consultando informações",
  concluida: "Pedido concluído",
  interrompida: "Consulta interrompida",
  falhou: "Não foi possível concluir",
  revisao_necessaria: "Precisa de revisão",
};
const initialView = () =>
  ["destinos", "sobre"].includes(location.hash.slice(1))
    ? location.hash.slice(1)
    : "chat";

function Brand() {
  return (
    <a className="brand" href="#chat" aria-label="Viagens no Vale do Aço, chat">
      <img src="/logo-vale.svg" alt="Viagens no Vale do Aço" />
    </a>
  );
}

function Message({
  turn,
  onDownload,
}: {
  turn: Turn;
  onDownload: (task: Task) => void;
}) {
  const task = turn.task;
  const waiting = turn.sending || (task && !terminal(task.status));
  return (
    <div className="chat-turn">
      {turn.question && (
        <article className="chat-message user-message">
          <div className="message-avatar user-avatar">
            <UserRound size={20} />
          </div>
          <div className="message-body">
            <span className="message-author">Você</span>
            <p>{turn.question}</p>
          </div>
        </article>
      )}
      <article
        className="chat-message agent-message"
        aria-label="Resposta do agente"
      >
        <div className="message-avatar">
          <Compass size={22} />
        </div>
        <div className="message-body">
          <div className="message-heading">
            <span className="message-author">Agente de viagens</span>
            {task && terminal(task.status) && (
              <button
                className="icon-button"
                onClick={() => onDownload(task)}
                aria-label="Baixar evidência da tarefa"
              >
                <Download size={16} />
              </button>
            )}
          </div>
          {waiting && (
            <div className="chat-waiting">
              <LoaderCircle className="spin" size={16} />
              <span>
                {turn.sending
                  ? "Enviando pedido…"
                  : labels[task!.status] || task!.status}
              </span>
            </div>
          )}
          {task?.resultado?.resposta && (
            <div className="markdown">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                skipHtml
                components={{
                  a: ({ children, href }) => (
                    <a href={href} target="_blank" rel="noopener noreferrer">
                      {children}
                    </a>
                  ),
                  img: () => null,
                }}
              >
                {task.resultado.resposta}
              </ReactMarkdown>
            </div>
          )}
          {task && terminal(task.status) && !task.resultado?.resposta && (
            <p className="warning">
              {task.aviso ||
                "A execução terminou sem uma resposta. Confira os gastos e reservas antes de fazer outro pedido."}
            </p>
          )}
          {turn.error && <p className="message-error">{turn.error}</p>}
          {task && terminal(task.status) && (
            <div className="message-financial">
              <span>
                <CheckCheck size={14} />
                {labels[task.status] || task.status}
              </span>
              {task.orcamento && (
                <span>
                  Gasto: {money(task.orcamento.gasto_confirmado_unidades)} USDC
                  de teste
                </span>
              )}
              {!!task.orcamento?.reservado_unidades && (
                <span>
                  Reservado: {money(task.orcamento.reservado_unidades)}
                </span>
              )}
            </div>
          )}
          {(task?.comprovantes_pagamento?.length ?? 0) > 0 && (
            <details className="message-receipts">
              <summary>
                Comprovantes das consultas <ChevronDown size={13} />
              </summary>
              {task!.comprovantes_pagamento
                ?.filter((proof) => /^0x[0-9a-f]{64}$/i.test(proof.transacao))
                .map((proof) => (
                  <a
                    key={proof.transacao}
                    href={`https://base-sepolia.blockscout.com/tx/${proof.transacao}`}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <Check size={14} />
                    <span>{money(proof.valor_unidades)} USDC de teste</span>
                    <code>
                      {proof.transacao.slice(0, 10)}…{proof.transacao.slice(-6)}
                    </code>
                    <ExternalLink size={13} />
                  </a>
                ))}
            </details>
          )}
          {task && (
            <details className="message-task">
              <summary>Identificador do pedido</summary>
              <code>{task.tarefa_id}</code>
            </details>
          )}
        </div>
      </article>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [view, setView] = useState(initialView);
  const [menu, setMenu] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [cap, setCap] = useState("0.05");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [task, setTask] = useState<Task | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [polling, setPolling] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [error, setError] = useState("");
  const [resumeId, setResumeId] = useState("");
  const [pollCycle, setPollCycle] = useState(0);
  const [showSettings, setShowSettings] = useState(false);
  const [showBudget, setShowBudget] = useState(false);
  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const submitLock = useRef(false);
  const previousUser = useRef("");
  const active = hasUnfinished(turns);
  const frozen = submitting || active || uncertain;
  const totals = conversationTotals(turns);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem(themeKey, theme);
    } catch {
      /* ignore storage errors */
    }
  }, [theme]);

  const toggleTheme = () =>
    setTheme((current) => (current === "light" ? "dark" : "light"));

  useEffect(() => {
    const change = () => {
      setView(initialView());
      setMenu(false);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  function navigate(next: string) {
    setView(next);
    setMenu(false);
    location.hash = next;
  }
  function remember(user: string, id: string) {
    try {
      sessionStorage.setItem(storageKey(user), id);
    } catch {
      /* O armazenamento do identificador é opcional. */
    }
  }
  function expire() {
    setSession(null);
    setPolling(false);
  }
  function updateTask(data: Task) {
    setTask(data);
    setTurns((previous) =>
      previous.map((turn) =>
        turn.task?.tarefa_id === data.tarefa_id
          ? { ...turn, question: turn.question || data.pedido, task: data }
          : turn,
      ),
    );
  }
  function track(id: string, question = "", key?: string) {
    const next: Task = { tarefa_id: id, pedido: question, status: "pendente" };
    setTask(next);
    setResumeId(id);
    setPolling(true);
    setTurns((previous) => {
      if (previous.some((turn) => turn.task?.tarefa_id === id))
        return previous.map((turn) =>
          turn.task?.tarefa_id === id
            ? { ...turn, task: next, error: undefined }
            : turn,
        );
      if (key && previous.some((turn) => turn.key === key))
        return previous.map((turn) =>
          turn.key === key ? { ...turn, task: next, sending: false } : turn,
        );
      return [...previous, { key: id, question, task: next }];
    });
    setPollCycle((value) => value + 1);
  }
  function authenticated(value: Session) {
    const sameUser = previousUser.current === value.user;
    if (!sameUser) {
      setTurns([]);
      setTask(null);
      setUncertain(false);
    }
    previousUser.current = value.user;
    setSession(value);
    setError("");
    navigate("chat");
    let id = "";
    try {
      id = sessionStorage.getItem(storageKey(value.user)) || "";
    } catch {
      /* opcional */
    }
    if (validTaskId(id)) track(id);
  }
  useEffect(() => {
    if (!session) return;
    const timer = setTimeout(expire, Math.max(0, session.expires - Date.now()));
    return () => clearTimeout(timer);
  }, [session]);
  useEffect(() => {
    if (!session || !task?.tarefa_id || terminal(task.status)) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let count = 0;
    setPolling(true);
    async function poll() {
      try {
        const data: Task = await request(
          `/buyer/tarefas/${task!.tarefa_id}`,
          session!.token,
          undefined,
          controller.signal,
        );
        if (controller.signal.aborted) return;
        updateTask(data);
        setError("");
        if (terminal(data.status)) {
          setPolling(false);
          return;
        }
        if (++count >= 220) {
          setPolling(false);
          setError(
            "O pedido ainda não terminou. Continue acompanhando pelo mesmo identificador.",
          );
          return;
        }
        timer = setTimeout(poll, 3000);
      } catch (err) {
        if (controller.signal.aborted) return;
        setPolling(false);
        if (err instanceof ApiError && [401, 403].includes(err.status))
          expire();
        if (err instanceof ApiError && err.status === 404) {
          setTurns((previous) =>
            previous.filter((turn) => turn.task?.tarefa_id !== task!.tarefa_id),
          );
          setTask(null);
          try {
            sessionStorage.removeItem(storageKey(session!.user));
          } catch {
            /* opcional */
          }
        }
        setError(
          err instanceof ApiError
            ? err.message
            : "A conexão foi interrompida. Consulte o mesmo pedido novamente, sem reenviar.",
        );
      }
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [session, task?.tarefa_id, pollCycle]);
  useEffect(() => {
    const node = log.current;
    node?.scrollTo({
      top: node.scrollHeight,
      behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }, [turns.length, turns.at(-1)?.task?.status, view]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (submitLock.current || frozen || !prompt.trim() || !session) return;
    if (session.expires <= Date.now()) {
      expire();
      return;
    }
    const question = prompt.trim();
    const payload = conversationRequest(turns, question);
    const key = crypto.randomUUID();
    submitLock.current = true;
    setSubmitting(true);
    setError("");
    setPrompt("");
    setTask(null);
    setTurns((previous) => [...previous, { key, question, sending: true }]);
    try {
      const data = await request("/buyer/tarefas", session.token, {
        pedido: payload,
        teto: cap,
      });
      if (!validTaskId(data.tarefa_id))
        throw new Error("Identificador ausente.");
      remember(session.user, data.tarefa_id);
      track(data.tarefa_id, question, key);
    } catch (err) {
      if (err instanceof ApiError && [401, 403].includes(err.status)) {
        setTurns((previous) => previous.filter((turn) => turn.key !== key));
        setPrompt(question);
        expire();
        setError(err.message);
      } else if (
        err instanceof ApiError &&
        err.taskId &&
        validTaskId(err.taskId)
      ) {
        remember(session.user, err.taskId);
        track(err.taskId, question, key);
      } else {
        const rejected =
          err instanceof ApiError && err.status >= 400 && err.status < 500;
        const message = rejected
          ? err.message
          : "Não foi possível confirmar o envio. O pedido pode ter sido criado. Verifique com o responsável antes de enviar novamente.";
        setTurns((previous) =>
          previous.map((turn) =>
            turn.key === key
              ? { ...turn, sending: false, error: message }
              : turn,
          ),
        );
        if (!rejected) setUncertain(true);
        else setPrompt(question);
        setError(message);
      }
    } finally {
      setSubmitting(false);
      submitLock.current = false;
    }
  }
  async function logout() {
    const token = session?.token;
    setSession(null);
    setTurns([]);
    setTask(null);
    setPrompt("");
    setError("");
    setResumeId("");
    setPolling(false);
    setUncertain(false);
    previousUser.current = "";
    navigate("chat");
    if (token) {
      try {
        await signOut(token);
      } catch {
        /* A sessão local foi encerrada; o token remoto continua sujeito à expiração. */
      }
    }
  }
  function newConversation() {
    if (frozen) return;
    if (session) {
      try {
        sessionStorage.removeItem(storageKey(session.user));
      } catch {
        /* opcional */
      }
    }
    setTurns([]);
    setTask(null);
    setPrompt("");
    setResumeId("");
    setError("");
    navigate("chat");
    composer.current?.focus();
  }
  function choose(index: number) {
    if (frozen) return;
    setPrompt(suggestions[index].prompt);
    setCap(suggestions[index].budget);
    navigate("chat");
    setTimeout(() => composer.current?.focus(), 0);
  }
  function resume(event: FormEvent) {
    event.preventDefault();
    if (!validTaskId(resumeId)) {
      setError("Informe um identificador de tarefa válido.");
      return;
    }
    if (!session) return;
    remember(session.user, resumeId);
    setUncertain(false);
    setError("");
    navigate("chat");
    track(resumeId);
  }
  function download(value: Task) {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = `viagem-${value.tarefa_id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }
  function keyboard(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  if (!session)
    return (
      <LoginPage
        onSession={authenticated}
        theme={theme}
        onToggleTheme={toggleTheme}
      />
    );

  return (
    <div className={`agent-app ${view === "chat" ? "in-chat" : ""}`}>
      <a className="skip-link" href="#chat-main">
        Ir para a conversa
      </a>
      <header className="cabecalho-fixo chat-topbar">
        <div className="cabecalho-fixo__container">
          <Brand />
          <div className="header-actions">
            <button
              type="button"
              className="icon-button theme-toggle"
              onClick={toggleTheme}
              aria-label={
                theme === "light"
                  ? "Alternar para modo escuro"
                  : "Alternar para modo claro"
              }
              title={theme === "light" ? "Modo escuro" : "Modo claro"}
            >
              {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            {session ? (
              <>
                <span className="user-label" title={session.email}>
                  <span className="dot available-dot" />
                  Conectado
                </span>
                <button
                  className="icon-button"
                  disabled={submitting}
                  onClick={logout}
                  aria-label="Sair da conta"
                >
                  <LogOut size={19} />
                </button>
              </>
            ) : (
              <button
                className="botao login-button"
                aria-label="Entrar com convite"
                onClick={() => navigate("chat")}
              >
                <LockKeyhole size={15} />
                Entrar com convite
              </button>
            )}
            <button
              className="icon-button mobile-menu"
              aria-label={menu ? "Fechar menu" : "Abrir menu"}
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X size={22} /> : <Menu size={22} />}
            </button>
          </div>
        </div>
      </header>
      <div className="chat-workspace">
        <aside
          className={`chat-sidebar ${menu ? "sidebar-open" : ""}`}
          aria-label="Navegação"
        >
          <button
            className="botao new-chat"
            disabled={frozen}
            onClick={newConversation}
          >
            <Plus size={17} />
            Nova conversa
          </button>
          <nav aria-label="Navegação principal">
            <button
              aria-current={view === "chat" ? "page" : undefined}
              onClick={() => navigate("chat")}
            >
              <MessageSquare size={18} />
              Conversa com o agente
            </button>
            <button
              aria-current={view === "destinos" ? "page" : undefined}
              onClick={() => navigate("destinos")}
            >
              <MapPin size={18} />
              Destinos do Vale
            </button>
            <button
              aria-current={view === "sobre" ? "page" : undefined}
              onClick={() => navigate("sobre")}
            >
              <Compass size={18} />
              Sobre o projeto
            </button>
          </nav>
          <div className="sidebar-footer">
            <span className="sidebar-region">Vale do Aço · Minas Gerais</span>
            <a
              href="https://github.com/luisfilipemendesnogueira/scholarship-fde-agentic-payments-desafio2"
              target="_blank"
              rel="noopener noreferrer"
            >
              Repositório <ExternalLink size={13} />
            </a>
            <a href="/creditos.html" target="_blank" rel="noopener noreferrer">
              Créditos das fotos
            </a>
          </div>
        </aside>
        {view === "chat" && (
          <>
            <main id="chat-main" className="chat-column">
              <div className="chat-titlebar">
                <div>
                  <h1>Agente de viagens</h1>
                  <p>Vale do Aço · Minas Gerais</p>
                </div>
                <button
                  className="icon-button budget-toggle"
                  aria-label="Mostrar orçamento"
                  aria-expanded={showBudget}
                  onClick={() => setShowBudget(!showBudget)}
                >
                  <Settings2 size={20} />
                </button>
              </div>
              <div
                className="chat-log"
                ref={log}
                role="log"
                aria-label="Conversa com o agente"
                aria-live="polite"
                aria-relevant="additions text"
              >
                {!turns.length && (
                  <div className="chat-welcome">
                    <h2>Como posso ajudar na sua visita?</h2>
                    <p>
                      Pergunte sobre passeios, horários, ingressos ou trajetos
                      no Vale do Aço.
                    </p>
                    <div className="chat-suggestions">
                      {suggestions.map((idea, index) => {
                        const Icon = [Ticket, Bike, Leaf][index];
                        return (
                          <button
                            key={idea.title}
                            disabled={frozen}
                            onClick={() => choose(index)}
                          >
                            <Icon size={17} />
                            <span>
                              <strong>{idea.title}</strong>
                              <small>{idea.label}</small>
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
                {turns.map((turn) => (
                  <Message key={turn.key} turn={turn} onDownload={download} />
                ))}
              </div>
              <div className="chat-composer-area">
                {error && (
                  <div className="error" role="alert">
                    {error}
                    {active && !polling && (
                      <button
                        className="text-button"
                        onClick={() => setPollCycle((value) => value + 1)}
                      >
                        Consultar o mesmo pedido <ArrowRight size={14} />
                      </button>
                    )}
                  </div>
                )}
                {uncertain && (
                  <p className="warning">
                    Envio bloqueado para evitar compras duplicadas. Se tiver o
                    identificador, use “Acompanhar pedido” nas opções.
                  </p>
                )}
                <form className="chat-composer" onSubmit={submit}>
                  <label className="sr-only" htmlFor="pedido">
                    Seu pedido de viagem
                  </label>
                  <textarea
                    id="pedido"
                    ref={composer}
                    value={prompt}
                    onChange={(event) => setPrompt(event.target.value)}
                    onKeyDown={keyboard}
                    disabled={frozen}
                    maxLength={8000}
                    required
                    rows={2}
                    placeholder={
                      turns.length
                        ? "Continue a conversa…"
                        : "Pergunte sobre um passeio, horário ou trajeto…"
                    }
                  />
                  <div className="chat-composer-toolbar">
                    <div className="chat-cap">
                      <label htmlFor="teto">Teto deste pedido</label>
                      <select
                        id="teto"
                        value={cap}
                        onChange={(event) => setCap(event.target.value)}
                        disabled={frozen}
                      >
                        {["0", "0.01", "0.02", "0.03", "0.04", "0.05"].map(
                          (value) => (
                            <option key={value} value={value}>
                              {money(Number(value) * 1000000)}{" "}
                              {value === "0"
                                ? "· sem compras"
                                : "USDC de teste"}
                            </option>
                          ),
                        )}
                      </select>
                    </div>
                    <button
                      className="botao chat-send"
                      aria-label="Enviar mensagem"
                      disabled={frozen || !prompt.trim()}
                    >
                      {submitting ? (
                        <LoaderCircle className="spin" size={19} />
                      ) : (
                        <Send size={18} />
                      )}
                      <span>Enviar</span>
                    </button>
                  </div>
                </form>
                <p className="chat-composer-note">
                  <span>Cada mensagem cria um pedido com teto próprio.</span>
                  <span className="keyboard-hint">
                    Enter envia · Shift + Enter quebra linha.
                  </span>
                </p>
              </div>
            </main>
            <aside
              className={`chat-budget-sidebar ${showBudget ? "budget-open" : ""}`}
              aria-label="Detalhes das consultas"
            >
              <button
                className="icon-button close-budget"
                aria-label="Fechar orçamento"
                onClick={() => setShowBudget(false)}
              >
                <X size={20} />
              </button>
              <BudgetPanel task={task} cap={cap} working={active} />
              <div className="conversation-total">
                <h3>Total desta conversa</h3>
                <p>
                  <span>Gasto confirmado</span>
                  <strong>{money(totals.spent)} USDC de teste</strong>
                </p>
                <p>
                  <span>Reservas pendentes</span>
                  <strong>{money(totals.reserved)}</strong>
                </p>
                <small>
                  Soma dos pedidos acompanhados nesta conversa, não do saldo da
                  carteira. Ao atualizar a página, apenas o último pedido é
                  recuperado.
                </small>
              </div>
              <details
                className="advanced"
                open={showSettings}
                onToggle={(event) => setShowSettings(event.currentTarget.open)}
              >
                <summary>
                  <Settings2 size={16} />
                  Opções do agente <ChevronDown size={14} />
                </summary>
                <form onSubmit={resume}>
                  <label htmlFor="tarefa">Acompanhar pedido existente</label>
                  <input
                    id="tarefa"
                    value={resumeId}
                    onChange={(event) => setResumeId(event.target.value.trim())}
                    placeholder="Identificador do pedido"
                    required
                  />
                  <button className="botao" disabled={submitting || polling}>
                    Consultar pedido
                  </button>
                  <p>Consulta o mesmo pedido sem repetir uma compra.</p>
                </form>
                <p>
                  Transporte: carro, ônibus, a pé ou bicicleta. Informe sua
                  escolha na mensagem.
                </p>
              </details>
              <p className="chat-cost-note">
                Dados turísticos simulados; consultas não reservam ingressos. Os
                pagamentos usam USDC de teste. O uso do agente gera custo AWS,
                mesmo com teto zero.
              </p>
            </aside>
          </>
        )}
        {view === "destinos" && (
          <main className="chat-content-page">
            <Destinations
              frozen={frozen}
              onChoose={(name, city) => {
                setPrompt(
                  `Quero conhecer ${name}, em ${city}. Conte o que consta no catálogo gratuito, sem consultar vagas, horários ou trajetos.`,
                );
                setCap("0");
                navigate("chat");
              }}
            />
          </main>
        )}
        {view === "sobre" && (
          <main className="chat-content-page about-chat">
            <h1 className="titulo-secao">Sobre o projeto</h1>
            <img
              src="/images/centro-cultural-usiminas.jpg"
              alt="Centro Cultural Usiminas"
            />
            <p>
              Um agente para planejar visitas ao Vale do Aço, com consultas
              pagas por x402 e limite definido na aplicação.
            </p>
            <ul>
              <li>Catálogo de atrações gratuito.</li>
              <li>
                Agenda: 0,01; bilheteria: 0,03; mobilidade: 0,02 USDC de teste.
              </li>
              <li>
                Cada envio é um pedido com teto próprio. A autorização pelo chat
                não altera o teto de um pedido em andamento.
              </li>
              <li>
                As informações são simuladas. Consultas não reservam ingressos.
              </li>
            </ul>
            <button className="botao" onClick={() => navigate("chat")}>
              <MessageSquare size={17} />
              Conversar com o agente
            </button>
          </main>
        )}
      </div>
    </div>
  );
}
