import { useState, type FormEvent } from "react";
import { ArrowRight, LoaderCircle, LockKeyhole } from "lucide-react";
import {
  ApiError,
  changePassword,
  login,
  type Challenge,
  type Session,
} from "./api";

export default function LoginPage({
  onExplore,
  onSession,
}: {
  onExplore: () => void;
  onSession: (value: Session) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (challenge && password !== confirm) {
      setError("As senhas precisam ser iguais.");
      return;
    }
    if (
      challenge &&
      (!/[A-Z]/.test(password) ||
        !/[a-z]/.test(password) ||
        !/\d/.test(password) ||
        !/[^A-Za-z0-9]/.test(password) ||
        password.length < 12)
    ) {
      setError(
        "Use ao menos 12 caracteres, com maiúscula, minúscula, número e símbolo.",
      );
      return;
    }
    setBusy(true);
    try {
      const result = challenge
        ? await changePassword(challenge, password, email.trim())
        : await login(email.trim(), password);
      setPassword("");
      setConfirm("");
      if ("token" in result) onSession(result);
      else setChallenge(result);
    } catch (err) {
      setPassword("");
      setConfirm("");
      setError(
        err instanceof ApiError
          ? err.message
          : "Não foi possível conectar. Confira sua conexão e tente novamente.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="secao-login login-page" aria-labelledby="login-title">
      <header className="login-page-header">
        <a href="#login" aria-label="Viagens no Vale do Aço">
          <img src="/logo-vale.svg" alt="Viagens no Vale do Aço" />
        </a>
        <button className="login-explore" onClick={onExplore}>
          Conhecer os destinos <ArrowRight size={17} />
        </button>
      </header>
      <div className="login-wrapper">
        <div className="login-container login-screen-card">
          <div className="login-logo">
            <img src="/logo-vale.svg" alt="Viagens no Vale do Aço" />
          </div>
          <div className="login-tabs">
            <span className="tab ativo">Login</span>
          </div>
          <h2 id="login-title">
            {challenge ? "Prepare seu acesso." : "Bem-vindo ao Vale do Aço"}
          </h2>
          <p>
            {challenge
              ? "Troque a senha temporária do convite por uma senha sua."
              : "Entre com o e-mail que recebeu o convite para planejar sua visita."}
          </p>
          <form onSubmit={submit}>
            <label htmlFor="email">E-mail do convite</label>
            <input
              autoFocus
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              disabled={busy || !!challenge}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="voce@exemplo.com"
            />
            <label htmlFor="password">
              {challenge ? "Nova senha" : "Senha"}
            </label>
            <input
              id="password"
              type="password"
              autoComplete={challenge ? "new-password" : "current-password"}
              required
              value={password}
              disabled={busy}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={
                challenge
                  ? "Ao menos 12 caracteres"
                  : "Sua senha ou a senha temporária"
              }
            />
            {challenge && (
              <>
                <p className="field-hint">
                  12 caracteres ou mais, com maiúscula, minúscula, número e
                  símbolo.
                </p>
                <label htmlFor="confirm">Confirme a nova senha</label>
                <input
                  id="confirm"
                  type="password"
                  autoComplete="new-password"
                  required
                  value={confirm}
                  disabled={busy}
                  onChange={(e) => setConfirm(e.target.value)}
                />
              </>
            )}
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button className="botao-login" disabled={busy}>
              {busy ? (
                <LoaderCircle className="spin" size={18} />
              ) : (
                <ArrowRight size={18} />
              )}
              {busy
                ? "Conectando…"
                : challenge
                  ? "Definir senha e entrar"
                  : "Entrar no chat"}
            </button>
          </form>
          <div className="login-note">
            <LockKeyhole size={15} />
            <span>
              Acesso somente por convite. Sua sessão fica nesta aba; ao
              atualizar, entre novamente.
            </span>
          </div>
        </div>
        <p className="login-page-footer">
          Viagens no Vale do Aço · Agentic Payments com x402
        </p>
      </div>
    </main>
  );
}
