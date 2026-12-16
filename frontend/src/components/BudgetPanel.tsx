import { Wallet, ShieldCheck } from "lucide-react";
import { money, type Task } from "../services/api";
import { parseCap } from "../utils/budget";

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
  const parsedCap = parseCap(cap);
  const unknown = waiting || (!budget && !parsedCap);
  const total = budget?.teto_unidades ?? parsedCap?.units ?? 0;
  const spent = budget?.gasto_confirmado_unidades ?? 0;
  const reserved = budget?.reservado_unidades ?? 0;
  const available = budget?.disponivel_unidades ?? total;
  return (
    <aside className="budget panel" aria-label="Orçamento das consultas">
      <div className="panel-title">
        <span className="icon-box">
          <Wallet size={18} />
        </span>
        <h3>Orçamento do pedido</h3>
      </div>
      <div className="budget-total">
        <span>{task ? "Teto do último pedido" : "Teto digitado"}</span>
        <strong>
          {unknown ? "—" : money(total)} <small>USDC de teste</small>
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
          <dd>{unknown ? "—" : money(spent)}</dd>
        </div>
        <div>
          <dt>
            <i className="dot reserved-dot" />
            Reservado
          </dt>
          <dd>{unknown ? "—" : money(reserved)}</dd>
        </div>
        <div>
          <dt>
            <i className="dot available-dot" />
            Disponível
          </dt>
          <dd>{unknown ? "—" : money(available)}</dd>
        </div>
      </dl>
      {waiting && (
        <p role="status">Aguardando o orçamento confirmado pelo servidor.</p>
      )}
      <div className="budget-note">
        <ShieldCheck size={16} />
        <p>
          O teto deste pedido é fixo. Autorizações pelo chat não o aumentam.
        </p>
      </div>
      {reserved > 0 && (
        <p className="warning" role="status">
          {working
            ? "Há uma consulta em processamento."
            : "Este pedido tem uma reserva pendente. Revise o pagamento antes de repetir a compra."}
        </p>
      )}
      <span className="network-label">
        <span className="dot blue-dot" /> Base Sepolia · rede de teste
      </span>
    </aside>
  );
}
