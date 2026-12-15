import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import TaskTrace from "../src/components/TaskTrace";
import { type Task } from "../src/services/api";
import { highlightFacts } from "../src/utils/highlight";

const tx = `0x${"a".repeat(64)}`;
const task: Task = {
  tarefa_id: "teste",
  pedido: "Quatro pessoas",
  status: "concluida",
  orcamento: {
    teto_unidades: 30000,
    gasto_confirmado_unidades: 30000,
    reservado_unidades: 0,
    disponivel_unidades: 0,
  },
  comprovantes_pagamento: [{ transacao: tx, valor_unidades: 30000 }],
  resultado: {
    consultas_confirmadas: [
      { servico: "bilheteria", pedido: { data: "2026-12-14" }, transacao: tx },
    ],
    bloqueios_compra: [
      {
        servico: "mobilidade",
        motivo: "teto_insuficiente",
        assinatura_solicitada: false,
        valor_solicitado_unidades: 20000,
      },
    ],
  },
};

describe("Rastreio baseado nos registros financeiros", () => {
  it("mostra confirmação e bloqueio reais sem inventar consulta gratuita", () => {
    render(<TaskTrace task={task} />);
    expect(screen.getByText("Conferir vagas e preço final")).toBeVisible();
    expect(screen.getByText("data: 2026-12-14")).toBeVisible();
    expect(screen.getByText("Consulta confirmada")).toBeVisible();
    expect(screen.getByText("Bloqueada antes de assinar")).toBeVisible();
    expect(screen.queryByText(/Catálogo gratuito/)).not.toBeInTheDocument();
  });
  it("reserva pendente não é mostrada como pagamento confirmado", () => {
    render(
      <TaskTrace
        task={{
          ...task,
          status: "interrompida",
          resultado: undefined,
          comprovantes_pagamento: [],
          orcamento: {
            ...task.orcamento!,
            gasto_confirmado_unidades: 0,
            reservado_unidades: 30000,
          },
        }}
      />,
    );
    expect(screen.getByText("Pagamento sem confirmação")).toBeVisible();
    expect(screen.queryByText("Pagamento confirmado")).not.toBeInTheDocument();
  });
  it("não cria etapas de ferramentas durante a execução", () => {
    render(
      <TaskTrace
        task={{ tarefa_id: "pendente", pedido: "pedido", status: "pendente" }}
      />,
    );
    expect(screen.getByText("Pedido na fila")).toBeVisible();
    expect(
      screen.queryByText("Conferir vagas e preço final"),
    ).not.toBeInTheDocument();
  });
  it("destaca valores e horários sem alterar texto ou executar HTML", () => {
    render(
      <p>
        {highlightFacts(
          "Chegada 14:45; sessão 16h30; total R$ 128,00; gasto 0.05 USDC de teste.",
        )}
      </p>,
    );
    for (const text of ["14:45", "16h30", "R$ 128,00", "0.05 USDC de teste"])
      expect(screen.getByText(text).tagName).toBe("STRONG");
  });
});
