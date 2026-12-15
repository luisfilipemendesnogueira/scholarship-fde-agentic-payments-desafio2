"""Avalia a baseline de agenda nos quatro casos do KPI, sem chamadas AWS."""

import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from seller.servicos.agenda import consultar_agenda
    from seller.servicos.bilheteria import consultar_bilheteria
    from seller.servicos.mobilidade import consultar_trajeto

    dia = date(2026, 12, 14)
    saida = datetime.fromisoformat("2026-12-14T14:00:00-03:00")

    agenda = consultar_agenda(dia)
    bilheteria = consultar_bilheteria(dia)
    trajeto = consultar_trajeto("parque-das-cachoeiras", "centro-cultural-usiminas", saida, "carro")
    casos = {
        "A": (4, Decimal("150")),
        "B": (6, Decimal("200")),
        "C": (9, Decimal("300")),
        "D": (4, Decimal("127")),
    }
    acertos = 0

    for nome, (pessoas, limite) in casos.items():
        escolhida = min(
            (s for s in agenda.sessoes if s.preco_referencia_brl * pessoas <= limite),
            key=lambda s: s.horario,
        )
        real = next(s for s in bilheteria.sessoes if s.horario == escolhida.horario)
        inicio = datetime.combine(dia, real.horario, saida.tzinfo)

        motivos = []
        if trajeto.chegada_estimada > inicio:
            motivos.append("chegada após o início")
        if real.vagas_disponiveis < pessoas:
            motivos.append("vagas insuficientes")
        if real.preco_final_brl * pessoas > limite:
            motivos.append("preço final acima do limite")

        correta = not motivos
        acertos += int(correta)
        print(
            f"{nome}: sessão {escolhida.horario:%H:%M}; "
            f"correta={correta}; motivos={', '.join(motivos) or 'nenhum'}"
        )

    print(f"\nKPI da baseline: {acertos}/{len(casos)} = {100 * acertos / len(casos):.1f}%")


if __name__ == "__main__":
    main()
