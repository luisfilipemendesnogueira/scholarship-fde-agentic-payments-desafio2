"""Testes do conteúdo vendido pelo serviço de agenda."""

from datetime import date, time
from decimal import Decimal

import pytest
from pydantic import ValidationError

from seller.servicos.agenda import SessaoAgenda, consultar_agenda


def test_agenda_respeita_a_data_solicitada() -> None:
    data_visita = date(2026, 12, 20)

    agenda = consultar_agenda(data_visita)

    assert agenda.data == data_visita
    assert agenda.dados_simulados is True
    assert agenda.sessoes


def test_agenda_nao_promete_disponibilidade_de_vagas() -> None:
    agenda = consultar_agenda(date(2026, 12, 20))

    for sessao in agenda.model_dump(mode="json")["sessoes"]:
        assert "vagas" not in sessao


def test_sessao_rejeita_preco_negativo() -> None:
    with pytest.raises(ValidationError):
        SessaoAgenda(
            atracao_id="centro-cultural-usiminas",
            atividade="Espetáculo de demonstração",
            horario=time(14, 30),
            duracao_minutos=90,
            preco_referencia_brl=Decimal("-1.00"),
        )
