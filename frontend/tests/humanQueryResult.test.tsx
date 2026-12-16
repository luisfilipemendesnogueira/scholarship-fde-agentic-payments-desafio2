import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import HumanQueryResult, {
  type DisplayedQuery,
} from "../src/components/HumanQueryResult";

const names = {
  "centro-cultural-usiminas": "Centro Cultural Usiminas",
  usipa: "Usipa",
};
const row = {
  atracao_id: "centro-cultural-usiminas",
  atividade: "Cinema infantil — demonstração fictícia",
  horario: "14:00:00",
  duracao_minutos: 100,
  preco_referencia_brl: "18.00",
};
const result = (
  data: unknown,
  service: DisplayedQuery["service"] = "agenda",
): DisplayedQuery => ({
  service,
  data,
  transaction: `0x${"a".repeat(64)}`,
  amount:
    service === "bilheteria"
      ? "30000"
      : service === "mobilidade"
        ? "20000"
        : "10000",
});

it("agrupa agenda por local e atividade sem alterar o recurso recebido", () => {
  const data = {
    data: "2026-12-23",
    dados_simulados: true,
    sessoes: [
      row,
      { ...row, horario: "17:00:00" },
      {
        ...row,
        atracao_id: "usipa",
        atividade:
          "Oficina de tecnologia — inspirada na Expo Usipa — demonstração fictícia",
        horario: "10:00:00",
        duracao_minutos: 60,
        preco_referencia_brl: "10.00",
      },
    ],
  };
  const original = structuredClone(data);
  render(<HumanQueryResult result={result(data)} names={names} />);
  expect(
    screen.getByRole("heading", { name: "Agenda de 23/12/2026" }),
  ).toBeInTheDocument();
  expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(2);
  expect(
    screen.getByRole("heading", { name: "Cinema infantil" }),
  ).toBeInTheDocument();
  expect(screen.getByText("14h e 17h")).toBeInTheDocument();
  expect(screen.getByText(/R\$\s*18,00/)).toBeInTheDocument();
  expect(
    screen.getByRole("heading", {
      name: "Oficina de tecnologia — inspirada na Expo Usipa",
    }),
  ).toBeInTheDocument();
  expect(
    screen.getByText(/vagas e preço final não foram confirmados/),
  ).toBeInTheDocument();
  const technical = screen.getByText("Ver dados técnicos").closest("details")!;
  expect(technical).not.toHaveAttribute("open");
  expect(technical.querySelector("pre")?.textContent).toBe(
    JSON.stringify(original, null, 2),
  );
  expect(
    screen.getByText("Pagamento e comprovante").closest("details"),
  ).not.toHaveAttribute("open");
  expect(data).toEqual(original);
});

it("bilheteria mostra preço final e a capacidade de cada sessão, inclusive esgotada", () => {
  const session = { ...row, preco_final_brl: "20.00", vagas_disponiveis: 0 };
  render(
    <HumanQueryResult
      result={result(
        {
          data: "2026-12-23",
          sessoes: [
            session,
            { ...session, horario: "17:00:00", vagas_disponiveis: 12 },
          ],
        },
        "bilheteria",
      )}
      names={names}
    />,
  );
  expect(
    screen.getByRole("heading", {
      name: "Vagas e preços finais de 23/12/2026",
    }),
  ).toBeInTheDocument();
  expect(screen.getByText(/R\$\s*20,00/)).toBeInTheDocument();
  const slots = screen.getAllByRole("listitem");
  expect(within(slots[0]!).getByText("Esgotada")).toBeInTheDocument();
  expect(
    within(slots[1]!).getByText("12 vagas informadas"),
  ).toBeInTheDocument();
  expect(screen.queryByText(/Preços de referência/)).not.toBeInTheDocument();
});

it("trajeto preserva o instante UTC e apresenta a mudança de dia em Brasília", () => {
  render(
    <HumanQueryResult
      result={result(
        {
          origem: "usipa",
          destino: "centro-cultural-usiminas",
          meio: "bicicleta",
          saida: "2026-12-24T02:30:00Z",
          chegada_estimada: "2026-12-24T03:35:00Z",
          duracao_minutos: 65,
        },
        "mobilidade",
      )}
      names={names}
    />,
  );
  expect(
    screen.getByRole("heading", { name: "Trajeto de bicicleta" }),
  ).toBeInTheDocument();
  expect(screen.getByText("1h05")).toBeInTheDocument();
  expect(screen.getByText("23/12/2026, 23:30")).toBeInTheDocument();
  expect(screen.getByText("24/12/2026, 00:35")).toBeInTheDocument();
  expect(screen.getByText(/Estimativa simulada/)).toBeInTheDocument();
});

it("agenda vazia informa ausência de programação sem afirmar fechamento", () => {
  render(
    <HumanQueryResult
      result={result({ data: "2026-12-25", sessoes: [] })}
      names={names}
    />,
  );
  expect(
    screen.getByText(
      /Não há programação cadastrada.*não significa que os locais estejam fechados/,
    ),
  ).toBeInTheDocument();
});

it("dados inesperados ficam disponíveis sem inventar programação ou tratar como lista vazia", () => {
  render(
    <HumanQueryResult
      result={result({
        data: "2026-12-23",
        sessoes: [{ ...row, preco_referencia_brl: "preço indisponível" }],
      })}
      names={names}
    />,
  );
  expect(screen.getByText(/Não foi possível organizar/)).toBeInTheDocument();
  expect(
    screen.queryByText(/Não há programação cadastrada/),
  ).not.toBeInTheDocument();
  expect(
    screen
      .getByText("Ver dados técnicos")
      .closest("details")
      ?.querySelector("pre")?.textContent,
  ).toContain("preço indisponível");
});

it("atividade gratuita continua mostrando vagas limitadas", () => {
  render(
    <HumanQueryResult
      result={result(
        {
          data: "2026-12-24",
          sessoes: [{ ...row, preco_final_brl: "0.00", vagas_disponiveis: 6 }],
        },
        "bilheteria",
      )}
      names={names}
    />,
  );
  expect(screen.getByText("Gratuito")).toBeInTheDocument();
  expect(screen.getByText("6 vagas informadas")).toBeInTheDocument();
});
