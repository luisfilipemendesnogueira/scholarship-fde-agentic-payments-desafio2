import { describe, expect, it } from "vitest";
import {
  conversationRequest,
  conversationTotals,
  type Turn,
} from "../src/utils/conversation";

const turn: Turn = {
  key: "one",
  question: "Somos quatro pessoas.",
  task: {
    tarefa_id: "one",
    pedido: "Somos quatro pessoas.",
    status: "concluida",
    orcamento: {
      teto_unidades: 50000,
      gasto_confirmado_unidades: 30000,
      reservado_unidades: 0,
      disponivel_unidades: 20000,
    },
    resultado: { resposta: "Há sessão às 16h30. O total é R$ 128." },
  },
};

describe("Contexto e gastos do chat", () => {
  it("o primeiro envio contém somente a pergunta atual", () => {
    expect(conversationRequest([], "Qual sessão?")).toBe("Qual sessão?");
  });
  it("inclui respostas anteriores confirmadas, sem levar configuração do pagamento", () => {
    const pedido = conversationRequest([turn], "E de bicicleta?");
    expect(pedido).toContain("Somos quatro pessoas.");
    expect(pedido).toContain("O total é R$ 128.");
    expect(pedido).toContain("Pedido atual do viajante:\nE de bicicleta?");
    expect(pedido).not.toContain("teto_unidades");
  });
  it("não usa resposta de execução incompleta como contexto", () => {
    expect(
      conversationRequest(
        [{ ...turn, task: { ...turn.task!, status: "interrompida" } }],
        "E de bicicleta?",
      ),
    ).toBe("E de bicicleta?");
  });
  it("preserva a pergunta atual inteira e respeita o limite de 8 mil caracteres", () => {
    const large = {
      ...turn,
      question: "x".repeat(7000),
      task: { ...turn.task!, resultado: { resposta: "y".repeat(10000) } },
    };
    const question = "z".repeat(7500);
    const pedido = conversationRequest([large], question);
    expect(pedido.length).toBeLessThanOrEqual(8000);
    expect(pedido.endsWith(question)).toBe(true);
    expect(conversationRequest([large], "z".repeat(8000))).toBe(
      "z".repeat(8000),
    );
  });
  it("soma pedidos distintos sem duplicar o mesmo identificador", () => {
    const second = {
      ...turn,
      key: "two",
      task: {
        ...turn.task!,
        tarefa_id: "two",
        orcamento: {
          teto_unidades: 20000,
          gasto_confirmado_unidades: 0,
          reservado_unidades: 20000,
          disponivel_unidades: 0,
        },
      },
    };
    expect(conversationTotals([turn, second, turn])).toEqual({
      spent: 30000,
      reserved: 20000,
    });
  });
});
