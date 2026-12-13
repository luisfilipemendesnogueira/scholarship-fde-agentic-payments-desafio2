import { Wallet, ShieldCheck } from "lucide-react";
import { money, type Task } from "./api";

export default function BudgetPanel({
  task,
  cap,
  working,
}: {
  task: Task | null;
  cap: string;
  working: boolean;
}) {
  const budget = task?.orcamento;
  const waiting = !!task && !budget;
  const total = budget?.teto_unidades ?? Math.round(Number(cap) * 1_000_000);
  const spent = budget?.gasto_confirmado_unidades ?? 0;
  const reserved = budget?.reservado_unidades ?? 0;
  const available = budget?.disponivel_unidades ?? total;
  return (
    <aside className="budget panel" aria-label="Orçamento das consultas">
      <div className="panel-title">
        <span className="icon-box">
          <Wallet size={20} />
        </span>
        <h3>Orçamento do pedido</h3>
      </div>
      <p>O limite vale para um pedido por vez.</p>
      <div className="budget-total">
        <span>{task ? "Teto do último pedido" : "Teto selecionado"}</span>
        <strong>
          {waiting ? "—" : money(total)} <small>USDC de teste</small>
        </strong>
      </div>
      <div className="budget-track" aria-hidden="true">
        <span style={{ width: `${total ? (spent / total) * 100 : 0}%` }} />
        <span
          className="reserved-bar"
          style={{ width: `${total ? (reserved / total) * 100 : 0}%` }}
        />
      </div>
      <dl className="budget-lines">
        <div>
          <dt>
            <i className="dot gold-dot" />
            Gasto confirmado
          </dt>
          <dd>{waiting ? "—" : money(spent)}</dd>
        </div>
        <div>
          <dt>
            <i className="dot reserved-dot" />
            Reservado
          </dt>
          <dd>{waiting ? "—" : money(reserved)}</dd>
        </div>
        <div>
          <dt>
            <i className="dot available-dot" />
            Disponível
          </dt>
          <dd>{waiting ? "—" : money(available)}</dd>
        </div>
      </dl>
      {waiting && (
        <p role="status">Aguardando o orçamento confirmado pelo servidor.</p>
      )}
      <div className="budget-note">
        <ShieldCheck size={18} />
        <p>
          O agente não pode aumentar seu teto. Autorizações no pedido também não
          o alteram.
        </p>
      </div>
      {reserved > 0 && (
        <p className="warning" role="status">
          {working
            ? "Há uma consulta em processamento."
            : "Há uma reserva pendente. Revise a tarefa antes de tentar novas compras."}
        </p>
      )}
      <span className="network-label">
        <span className="dot blue-dot" /> Base Sepolia · rede de teste
      </span>
    </aside>
  );
}
