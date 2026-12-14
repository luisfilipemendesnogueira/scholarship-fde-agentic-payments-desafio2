from datetime import date, time
from decimal import Decimal

import pytest
from pydantic import ValidationError

from seller.servicos.bilheteria import SessaoBilheteria, consultar_bilheteria


def test_bilheteria_respeita_data_e_identifica_simulacao() -> None:
    data_visita = date(2026, 12, 14)

    resultado = consultar_bilheteria(data_visita)

    assert resultado.data == data_visita
    assert resultado.dados_simulados is True
    assert resultado.consultado_em.utcoffset() is not None


def test_grupo_de_quatro_cabe_nas_duas_sessoes() -> None:
    resultado = consultar_bilheteria(date(2026, 12, 14))

    horarios = [sessao.horario for sessao in resultado.sessoes if sessao.vagas_disponiveis >= 4]

    assert horarios == [time(14, 30), time(16, 30)]


def test_grupo_de_seis_cabe_somente_na_segunda_sessao() -> None:
    resultado = consultar_bilheteria(date(2026, 12, 14))

    horarios = [sessao.horario for sessao in resultado.sessoes if sessao.vagas_disponiveis >= 6]

    assert horarios == [time(16, 30)]


@pytest.mark.parametrize(
    ("preco", "vagas"),
    [
        (Decimal("-1.00"), 4),
        (Decimal("32.00"), -1),
    ],
)
def test_sessao_rejeita_preco_ou_vagas_negativos(
    preco: Decimal,
    vagas: int,
) -> None:
    with pytest.raises(ValidationError):
        SessaoBilheteria(
            sessao_id="sessao-teste",
            atracao_id="centro-cultural-usiminas",
            atividade="Demonstração",
            horario=time(14, 30),
            duracao_minutos=90,
            preco_final_brl=preco,
            vagas_disponiveis=vagas,
        )
