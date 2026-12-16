import {
  Suspense,
  lazy,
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
  Trash2,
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
  type Chat,
} from "./services/api";
import {
  conversationRequest,
  conversationTotals,
  hasUnfinished,
  type Turn,
} from "./utils/conversation";
import LoginPage from "./pages/LoginPage";
import BudgetPanel from "./components/BudgetPanel";
import WalletPanel from "./components/WalletPanel";
import TaskTrace from "./components/TaskTrace";
import { highlightFacts } from "./utils/highlight";
import { parseCap } from "./utils/budget";
import Destinations from "./components/Destinations";
import { suggestions } from "./data/catalog";

const CarteiraPage = lazy(() => import("./pages/CarteiraPage"));

const storageKey = (user: string) => `vale:tarefa:${user}`;
const themeKey = "vale:theme";
const chatKey = (user: string) => `vale:chat:${user}`;
const pendingKey = (user: string, chat: string) => `vale:envio:${user}:${chat}`;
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
const initialView = () => {
  const hash = location.hash.slice(1);
  if (["chat", "destinos", "sobre", "carteira"].includes(hash)) return hash;
  return location.pathname === "/carteira.html" ? "carteira" : "chat";
};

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
                  p: ({ children }) => <p>{highlightFacts(children)}</p>,
                  li: ({ children }) => <li>{highlightFacts(children)}</li>,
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
          {task && <TaskTrace task={task} />}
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
  const activeSession = useRef<Session | null>(null);
  activeSession.current = session;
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
  const [chats, setChats] = useState<Chat[]>([]);
  const [chatId, setChatId] = useState("");
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [chatMutation, setChatMutation] = useState(false);
  const chatIdRef = useRef("");
  const historyAbort = useRef<AbortController | null>(null);
  const optionsDialog = useRef<HTMLDialogElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const submitLock = useRef(false);
  const previousUser = useRef("");
  const active = hasUnfinished(turns);
  const frozen =
    submitting ||
    active ||
    uncertain ||
    historyLoading ||
    chatMutation ||
    !!historyError;
  const totals = conversationTotals(turns);
  const parsedCap = parseCap(cap);

  useEffect(() => {
    const dialog = optionsDialog.current;
    if (showSettings && session) dialog?.showModal();
    else if (dialog?.open) dialog.close();
  }, [showSettings, session]);

  useEffect(() => {
    if (!session) return;
    const controller = new AbortController();
    setHistoryLoading(true);
    setHistoryError("");
    async function load() {
      let opened = false;
      try {
        const data = await request(
          "/buyer/conversas",
          session!.token,
          undefined,
          controller.signal,
        );
        if (controller.signal.aborted) return;
        const list: Chat[] = data.conversas;
        setChats(list);
        let remembered = "";
        try {
          remembered = sessionStorage.getItem(chatKey(session!.user)) || "";
        } catch {
          /* opcional */
        }
        const selected =
          list.find(
            (chat) => chat.conversa_id === remembered && !chat.excluindo,
          ) || list.find((chat) => !chat.excluindo);
        if (selected) {
          opened = true;
          await openChat(selected.conversa_id, initialView() === "carteira");
        } else {
          let legacy = "";
          try {
            legacy = sessionStorage.getItem(storageKey(session!.user)) || "";
          } catch {
            /* opcional */
          }
          if (validTaskId(legacy)) {
            let old: Task;
            try {
              old = await request(
                `/buyer/tarefas/${legacy}`,
                session!.token,
                undefined,
                controller.signal,
              );
            } catch (err) {
              if (err instanceof ApiError && err.status === 404) {
                sessionStorage.removeItem(storageKey(session!.user));
                selectChatId("");
                setTurns([]);
                setTask(null);
                setError(
                  "Tarefa não encontrada. Você pode iniciar outra conversa.",
                );
                return;
              }
              throw err;
            }
            if (controller.signal.aborted) return;
            const chat = await createChat("Pedido acompanhado");
            await request(
              `/buyer/conversas/${chat.conversa_id}/mensagens`,
              session!.token,
              { tarefa_id: old.tarefa_id },
            );
            opened = true;
            await openChat(chat.conversa_id);
          } else {
            setTurns([]);
            setTask(null);
            setChatId("");
            chatIdRef.current = "";
          }
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        if (err instanceof ApiError && [401, 403].includes(err.status))
          expire();
        else
          setHistoryError(
            "Não foi possível carregar suas conversas. Tente entrar novamente.",
          );
      } finally {
        if (!controller.signal.aborted && !opened) setHistoryLoading(false);
      }
    }
    void load();
    return () => {
      controller.abort();
      historyAbort.current?.abort();
    };
  }, [session?.user, session?.token]);

  function selectChatId(id: string) {
    chatIdRef.current = id;
    setChatId(id);
    try {
      if (id && session) sessionStorage.setItem(chatKey(session.user), id);
      else if (session) sessionStorage.removeItem(chatKey(session.user));
    } catch {
      /* O histórico fica no servidor. */
    }
  }
  async function createChat(title = "Nova conversa"): Promise<Chat> {
    const chat: Chat = await request("/buyer/conversas", session!.token, {
      titulo: title.slice(0, 80),
    });
    setChats((previous) => [
      chat,
      ...previous.filter((item) => item.conversa_id !== chat.conversa_id),
    ]);
    return chat;
  }
  async function openChat(id: string, keepView = false) {
    historyAbort.current?.abort();
    const controller = new AbortController();
    historyAbort.current = controller;
    selectChatId(id);
    setHistoryLoading(true);
    setHistoryError("");
    setError("");
    setTask(null);
    setTurns([]);
    setPolling(false);
    setUncertain(false);
    setPrompt("");
    if (!keepView) navigate("chat");
    try {
      let next = "";
      const loaded: Turn[] = [];
      do {
        const data = await request(
          `/buyer/conversas/${id}${next ? `?apos=${encodeURIComponent(next)}` : ""}`,
          session!.token,
          undefined,
          controller.signal,
        );
        loaded.push(...data.mensagens);
        next = data.proxima || "";
      } while (next && !controller.signal.aborted);
      if (controller.signal.aborted || chatIdRef.current !== id) return;
      let pending = "";
      try {
        pending = sessionStorage.getItem(pendingKey(session!.user, id)) || "";
      } catch {
        /* opcional */
      }
      if (pending && loaded.some((turn) => turn.key === pending)) {
        sessionStorage.removeItem(pendingKey(session!.user, id));
        pending = "";
      }
      setTurns(loaded);
      const current =
        loaded.findLast((turn) => turn.task && !terminal(turn.task.status))
          ?.task ||
        loaded.at(-1)?.task ||
        null;
      setTask(current);
      setResumeId(current?.tarefa_id || "");
      if (pending) {
        setUncertain(true);
        setError(
          "Há um envio sem confirmação nesta conversa. Reabra para verificar se a tarefa foi registrada; não repita a compra sem revisão.",
        );
      }
    } catch (err) {
      if (controller.signal.aborted) return;
      if (err instanceof ApiError && [401, 403].includes(err.status)) expire();
      else
        setHistoryError(
          "Não foi possível abrir esta conversa. Selecione-a novamente para tentar.",
        );
    } finally {
      if (!controller.signal.aborted) setHistoryLoading(false);
    }
  }
  async function deleteChat(chat: Chat) {
    if (submitting || chatMutation) return;
    setChatMutation(true);
    try {
      await request(
        `/buyer/conversas/${chat.conversa_id}`,
        session!.token,
        undefined,
        undefined,
        "DELETE",
      );
      setChats((previous) =>
        previous.filter((item) => item.conversa_id !== chat.conversa_id),
      );
      try {
        sessionStorage.removeItem(pendingKey(session!.user, chat.conversa_id));
      } catch {
        /* opcional */
      }
      if (chatIdRef.current === chat.conversa_id) {
        historyAbort.current?.abort();
        setHistoryLoading(false);
        selectChatId("");
        setTask(null);
        setTurns([]);
        setError("");
        setHistoryError("");
        setPrompt("");
        setUncertain(false);
        setPolling(false);
        setResumeId("");
        sessionStorage.removeItem(storageKey(session!.user));
      }
    } catch (err) {
      if (err instanceof ApiError && [401, 403].includes(err.status)) expire();
      else
        setError(
          "Não foi possível concluir a exclusão. Tente novamente pela lixeira.",
        );
    } finally {
      setChatMutation(false);
    }
  }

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
      setChats([]);
      selectChatId("");
      setHistoryError("");
    }
    previousUser.current = value.user;
    setSession(value);
    setError("");
    navigate(view === "carteira" ? "carteira" : "chat");
  }
  useEffect(() => {
    if (!session) return;
    const timer = setTimeout(expire, Math.max(0, session.expires - Date.now()));
    return () => clearTimeout(timer);
  }, [session]);
  useEffect(() => {
    if (!session || !task?.tarefa_id || terminal(task.status)) return;
    const controller = new AbortController();
    const expectedChat = chatIdRef.current;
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
        if (controller.signal.aborted || expectedChat !== chatIdRef.current)
          return;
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
        if (controller.signal.aborted || expectedChat !== chatIdRef.current)
          return;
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
  }, [session, task?.tarefa_id, pollCycle, chatId]);
  useEffect(() => {
    if (!task || !terminal(task.status)) return;
    const next = turns.find(
      (turn) => turn.task && !terminal(turn.task.status),
    )?.task;
    if (next) setTask(next);
  }, [task?.status, turns]);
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
    if (
      submitLock.current ||
      frozen ||
      !prompt.trim() ||
      !session ||
      !parsedCap
    )
      return;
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
    let taskSent = false;
    let destination = chatIdRef.current;
    try {
      if (!destination) {
        const chat = await createChat(question);
        destination = chat.conversa_id;
        selectChatId(destination);
      }
      sessionStorage.setItem(pendingKey(session.user, destination), key);
      taskSent = true;
      const data = await request("/buyer/tarefas", session.token, {
        pedido: payload,
        teto: parsedCap.value,
        conversa_id: destination,
        pergunta: question,
        requisicao_id: key,
      });
      if (!validTaskId(data.tarefa_id))
        throw new Error("Identificador ausente.");
      remember(session.user, data.tarefa_id);
      sessionStorage.removeItem(pendingKey(session.user, destination));
      setChats((previous) =>
        previous.map((chat) =>
          chat.conversa_id === destination
            ? {
                ...chat,
                titulo:
                  chat.titulo === "Nova conversa"
                    ? question.slice(0, 80)
                    : chat.titulo,
                atualizada_em: new Date().toISOString(),
              }
            : chat,
        ),
      );
      track(data.tarefa_id, question, key);
    } catch (err) {
      if (!taskSent) {
        setTurns((previous) => previous.filter((turn) => turn.key !== key));
        setPrompt(question);
        if (err instanceof ApiError && [401, 403].includes(err.status))
          expire();
        else
          setError(
            "Não foi possível preparar a conversa para salvar este pedido. Tente novamente.",
          );
        return;
      }
      if (err instanceof ApiError && [401, 403].includes(err.status)) {
        sessionStorage.removeItem(pendingKey(session.user, destination));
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
        sessionStorage.removeItem(pendingKey(session.user, destination));
        track(err.taskId, question, key);
      } else {
        const rejected =
          err instanceof ApiError && err.status >= 400 && err.status < 500;
        if (rejected)
          sessionStorage.removeItem(pendingKey(session.user, destination));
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
    setChats([]);
    selectChatId("");
    setHistoryError("");
    setHistoryLoading(false);
    setShowSettings(false);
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
  async function newConversation() {
    if (submitting || chatMutation || historyLoading || !session) return;
    setChatMutation(true);
    try {
      const chat = await createChat();
      historyAbort.current?.abort();
      selectChatId(chat.conversa_id);
      sessionStorage.removeItem(storageKey(session.user));
      setTurns([]);
      setTask(null);
      setPrompt("");
      setResumeId("");
      setError("");
      setHistoryError("");
      setUncertain(false);
      setPolling(false);
      navigate("chat");
      composer.current?.focus();
    } catch (err) {
      if (err instanceof ApiError && [401, 403].includes(err.status)) expire();
      else setError("Não foi possível criar a conversa. Tente novamente.");
    } finally {
      setChatMutation(false);
    }
  }
  function choose(index: number) {
    if (frozen) return;
    setPrompt(suggestions[index].prompt);
    setCap(suggestions[index].budget);
    navigate("chat");
    setTimeout(() => composer.current?.focus(), 0);
  }
  async function resume(event: FormEvent) {
    event.preventDefault();
    if (!validTaskId(resumeId)) {
      setError("Informe um identificador de tarefa válido.");
      return;
    }
    if (!session) return;
    setChatMutation(true);
    try {
      let destination = chatIdRef.current;
      if (!destination) {
        const chat = await createChat("Pedido acompanhado");
        destination = chat.conversa_id;
        selectChatId(destination);
      }
      await request(
        `/buyer/conversas/${destination}/mensagens`,
        session.token,
        { tarefa_id: resumeId },
      );
      remember(session.user, resumeId);
      setUncertain(false);
      setError("");
      navigate("chat");
      track(resumeId);
      setShowSettings(false);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Não foi possível acompanhar este pedido.",
      );
    } finally {
      setChatMutation(false);
    }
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
            disabled={submitting || chatMutation || historyLoading}
            onClick={newConversation}
          >
            <Plus size={17} />
            Nova conversa
          </button>
          <button
            className="human-entry"
            onClick={() => navigate("carteira")}
            aria-current={view === "carteira" ? "page" : undefined}
          >
            Consultar com minha MetaMask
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
          <section className="saved-chats" aria-label="Histórico de conversas">
            <h2>Conversas</h2>
            <p className="history-note">
              Apagar um chat não cancela pedidos nem apaga comprovantes
              financeiros.
            </p>
            {historyLoading && <p role="status">Carregando histórico…</p>}
            {!chats.length && !historyLoading && (
              <p>Seus chats ficam salvos aqui.</p>
            )}
            {chats.map((chat) => (
              <div className="saved-chat-row" key={chat.conversa_id}>
                <button
                  className="saved-chat-tab"
                  aria-current={
                    chatId === chat.conversa_id && view === "chat"
                      ? "page"
                      : undefined
                  }
                  disabled={submitting || chatMutation || chat.excluindo}
                  title={chat.titulo}
                  onClick={() => void openChat(chat.conversa_id)}
                >
                  <MessageSquare size={15} />
                  <span>
                    {chat.excluindo ? "Exclusão incompleta" : chat.titulo}
                  </span>
                </button>
                <button
                  className="icon-button delete-chat"
                  aria-label={`Excluir conversa: ${chat.titulo}`}
                  title="Excluir chat e histórico. Não cancela tarefas nem apaga comprovantes financeiros."
                  disabled={submitting || chatMutation}
                  onClick={() => void deleteChat(chat)}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </section>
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
                <div className="chat-title-actions">
                  <button
                    className="icon-button"
                    aria-label="Opções do agente"
                    onClick={() => setShowSettings(true)}
                  >
                    <Settings2 size={19} />
                  </button>
                  <button
                    className="icon-button budget-toggle"
                    aria-label="Mostrar orçamento"
                    aria-expanded={showBudget}
                    onClick={() => setShowBudget(!showBudget)}
                  >
                    <Settings2 size={20} />
                  </button>
                </div>
              </div>
              <div
                className="chat-log"
                ref={log}
                role="log"
                aria-label="Conversa com o agente"
                aria-live="polite"
                aria-relevant="additions text"
              >
                {historyError && (
                  <p className="message-error" role="alert">
                    {historyError}
                  </p>
                )}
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
                      <input
                        id="teto"
                        type="text"
                        inputMode="decimal"
                        value={cap}
                        onChange={(event) => setCap(event.target.value)}
                        disabled={frozen}
                        placeholder="0,05"
                        maxLength={14}
                        aria-invalid={!parsedCap}
                        aria-describedby="teto-ajuda"
                      />
                      <span className="cap-unit">USDC de teste</span>
                    </div>
                    <button
                      className="botao chat-send"
                      aria-label="Enviar mensagem"
                      disabled={frozen || !prompt.trim() || !parsedCap}
                    >
                      {submitting ? (
                        <LoaderCircle className="spin" size={19} />
                      ) : (
                        <Send size={18} />
                      )}
                      <span>Enviar</span>
                    </button>
                  </div>
                  <p
                    id="teto-ajuda"
                    className={`cap-help ${!parsedCap ? "warning" : ""}`}
                  >
                    Digite de 0 a 0,05, com até seis casas decimais. Zero
                    desativa compras.
                  </p>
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
              <WalletPanel
                key={session.user}
                token={session.token}
                completedTaskId={
                  task && terminal(task.status) ? task.tarefa_id : ""
                }
              />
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
                  Soma dos pedidos deste chat, separada do saldo da carteira.
                </small>
              </div>
              <p className="chat-cost-note">
                Dados turísticos simulados; consultas não reservam ingressos. Os
                pagamentos usam USDC de teste. O uso do agente gera custo AWS,
                mesmo com teto zero.
              </p>
            </aside>
          </>
        )}
        {view === "carteira" && (
          <main className="chat-content-page wallet-content">
            <Suspense fallback={<p role="status">Carregando carteira…</p>}>
              <CarteiraPage
                embedded
                onBack={() => navigate("chat")}
                sessionValid={() =>
                  activeSession.current === session &&
                  Date.now() < session.expires
                }
              />
            </Suspense>
          </main>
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
      <dialog
        className="agent-options"
        ref={optionsDialog}
        aria-label="Opções do agente"
        onCancel={() => setShowSettings(false)}
      >
        <header>
          <h2>Opções do agente</h2>
          <button
            type="button"
            className="icon-button"
            aria-label="Fechar opções do agente"
            onClick={() => setShowSettings(false)}
          >
            <X size={18} />
          </button>
        </header>
        <form onSubmit={resume}>
          <label htmlFor="tarefa">Acompanhar pedido existente</label>
          <input
            id="tarefa"
            value={resumeId}
            onChange={(event) => setResumeId(event.target.value.trim())}
            placeholder="Identificador do pedido"
            required
          />
          <button
            className="botao"
            disabled={submitting || polling || chatMutation}
          >
            Consultar pedido
          </button>
          <p>Consulta o mesmo pedido sem repetir uma compra.</p>
        </form>
        <p>
          Transporte: carro, ônibus, a pé ou bicicleta. Informe sua escolha na
          mensagem.
        </p>
      </dialog>
    </div>
  );
}
