import { Check, CircleMinus, Clock3 } from "lucide-react";
import { money, terminal, type Task } from "../services/api";

const names: Record<string, string> = {
  agenda: "Consultar agenda",
  bilheteria: "Conferir vagas e preço final",
  mobilidade: "Consultar tempo do trajeto",
};

export default function TaskTrace({ task }: { task: Task }) {
  const budget = task.orcamento;
  const confirmed = task.resultado?.consultas_confirmadas || [];
  const blocked = task.resultado?.bloqueios_compra || [];
  const receipts = task.comprovantes_pagamento || [];
  const done = terminal(task.status);
  return (
    <section className="task-trace" aria-label="Rastreio das consultas">
      <header>
        <div>
          <span className="trace-eyebrow">Pedido</span>
          <code>{task.tarefa_id.slice(0, 8)}</code>
        </div>
        {budget && (
          <div className="trace-budget">
            <strong>{money(budget.gasto_confirmado_unidades)}</strong>
            <span>de {money(budget.teto_unidades)} USDC de teste</span>
          </div>
        )}
      </header>
      {budget && (
        <div
          className="trace-meter"
          aria-label={`Gasto ${money(budget.gasto_confirmado_unidades)} de ${money(budget.teto_unidades)} USDC de teste`}
        >
          <span
            style={{
              width: `${budget.teto_unidades ? Math.min(100, (budget.gasto_confirmado_unidades / budget.teto_unidades) * 100) : 0}%`,
            }}
          />
        </div>
      )}
      <ol>
        {confirmed.map((entry, index) => {
          const receipt = receipts.find(
            (item) => item.transacao === entry.transacao,
          );
          return (
            <li key={`confirmed-${index}`} className="trace-confirmed">
              <span className="trace-icon">
                <Check size={13} />
              </span>
              <div className="trace-content">
                <div className="trace-title">
                  <strong>{names[entry.servico] || entry.servico}</strong>
                  {receipt && <span>{money(receipt.valor_unidades)} USDC</span>}
                </div>
                <div className="trace-parameters">
                  {Object.entries(entry.pedido || {}).map(([key, value]) => (
                    <code key={key}>
                      {key}: {String(value)}
                    </code>
                  ))}
                </div>
                <span className="trace-badge">Consulta confirmada</span>
              </div>
            </li>
          );
        })}
        {!confirmed.length &&
          receipts.map((receipt, index) => (
            <li key={`receipt-${index}`} className="trace-confirmed">
              <span className="trace-icon">
                <Check size={13} />
              </span>
              <div className="trace-content">
                <div className="trace-title">
                  <strong>Pagamento confirmado</strong>
                  <span>{money(receipt.valor_unidades)} USDC</span>
                </div>
                <span className="trace-badge">Comprovante registrado</span>
              </div>
            </li>
          ))}
        {blocked.map((entry, index) => (
          <li key={`blocked-${index}`} className="trace-blocked">
            <span className="trace-icon">
              <CircleMinus size={15} />
            </span>
            <div className="trace-content">
              <div className="trace-title">
                <strong>{names[entry.servico] || entry.servico}</strong>
                {typeof entry.valor_solicitado_unidades === "number" && (
                  <span>{money(entry.valor_solicitado_unidades)} USDC</span>
                )}
              </div>
              <span className="trace-badge">
                {entry.assinatura_solicitada === false
                  ? "Bloqueada antes de assinar"
                  : "Compra bloqueada"}
              </span>
              <p>
                {entry.motivo === "teto_insuficiente"
                  ? "O teto deste pedido não cobre a consulta."
                  : "Consulta não autorizada pelo backend."}
              </p>
            </div>
          </li>
        ))}
        {!!budget?.reservado_unidades && (
          <li className="trace-pending">
            <span className="trace-icon">
              <Clock3 size={14} />
            </span>
            <div className="trace-content">
              <strong>Pagamento sem confirmação</strong>
              <p>
                {money(budget.reservado_unidades)} USDC de teste reservados. Não
                repita a compra sem revisão.
              </p>
            </div>
          </li>
        )}
        {!done && (
          <li className="trace-pending">
            <span className="trace-icon">
              <Clock3 size={14} />
            </span>
            <div className="trace-content">
              <strong>
                {task.status === "pendente"
                  ? "Pedido na fila"
                  : "Pedido em andamento"}
              </strong>
              <p>
                As consultas confirmadas aparecerão quando o backend devolver o
                resultado.
              </p>
            </div>
          </li>
        )}
        {done &&
          !confirmed.length &&
          !receipts.length &&
          !blocked.length &&
          !budget?.reservado_unidades && (
            <li className="trace-neutral">
              <span className="trace-icon">
                <Check size={13} />
              </span>
              <div className="trace-content">
                <strong>Sem compras registradas</strong>
                <p>
                  {budget?.gasto_confirmado_unidades === 0
                    ? "Nenhum gasto confirmado neste pedido."
                    : "Não há detalhes de consulta neste registro."}
                </p>
              </div>
            </li>
          )}
      </ol>
      <small>
        Resumo dos registros do backend. Não representa reserva de ingressos.
      </small>
    </section>
  );
}
