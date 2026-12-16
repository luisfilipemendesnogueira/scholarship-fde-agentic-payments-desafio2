"""Verifica as decisões possibilitadas pela programação fictícia de dezembro."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest

from seller.catalogos.atracoes import ATRACOES
from seller.servicos.agenda import consultar_agenda
from seller.servicos.bilheteria import consultar_bilheteria
from seller.servicos.mobilidade import consultar_trajeto


@pytest.mark.parametrize("dia", [20, 21, 22, 23, 24, 26])
def test_fornecedores_usam_mesma_programacao_sem_expor_vagas_na_agenda(dia: int) -> None:
    agenda = consultar_agenda(date(2026, 12, dia))
    bilheteria = consultar_bilheteria(agenda.data)
    assert len(agenda.sessoes) == len(bilheteria.sessoes) == 6
    assert {s.atracao_id for s in agenda.sessoes} == {
        "centro-cultural-usiminas",
        "centro-cultural-aperam",
        "usipa",
    }
    for referencia, final in zip(agenda.sessoes, bilheteria.sessoes, strict=True):
        assert (
            referencia.atracao_id,
            referencia.atividade,
            referencia.horario,
            referencia.duracao_minutos,
        ) == (final.atracao_id, final.atividade, final.horario, final.duracao_minutos)
        assert referencia.preco_referencia_brl <= final.preco_final_brl
        assert "vagas_disponiveis" not in referencia.model_dump()
        assert "preco_final_brl" not in referencia.model_dump()


@pytest.mark.parametrize(
    "data_visita", [date(2026, 12, 25), date(2026, 12, 19), date(2026, 12, 27), date(2027, 12, 20)]
)
def test_datas_sem_cadastro_nao_repetem_eventos(data_visita: date) -> None:
    assert consultar_agenda(data_visita).sessoes == ()
    assert consultar_bilheteria(data_visita).sessoes == ()


def test_musica_de_23_cabe_em_trinta_reais_e_musica_de_21_nao() -> None:
    for dia, cabe in ((21, False), (23, True)):
        sessoes = consultar_bilheteria(date(2026, 12, dia)).sessoes
        musica = [
            s for s in sessoes if "músic" in s.atividade.lower() or "musical" in s.atividade.lower()
        ]
        assert musica
        assert all((s.preco_final_brl <= Decimal("30")) is cabe for s in musica)
    musica_21 = [
        s
        for s in consultar_bilheteria(date(2026, 12, 21)).sessoes
        if s.atracao_id == "centro-cultural-usiminas"
    ]
    assert [s.vagas_disponiveis for s in musica_21] == [0, 10]


def test_grupo_de_seis_no_infantil_e_no_zoologico() -> None:
    sessoes = consultar_bilheteria(date(2026, 12, 20)).sessoes
    for local, horario in (("centro-cultural-usiminas", time(16, 30)), ("usipa", time(11))):
        assert [
            s.horario for s in sessoes if s.atracao_id == local and s.vagas_disponiveis >= 6
        ] == [horario]


def test_oficina_e_atividades_gratuitas_tem_limite_de_participantes() -> None:
    oficina = [
        s
        for s in consultar_bilheteria(date(2026, 12, 22)).sessoes
        if s.atracao_id == "centro-cultural-aperam"
    ]
    assert [s.vagas_disponiveis for s in oficina] == [3, 8]
    gratuitas = consultar_bilheteria(date(2026, 12, 24)).sessoes
    assert all(s.preco_final_brl == 0 for s in gratuitas)
    assert any(s.vagas_disponiveis < 8 for s in gratuitas)
    assert any(s.vagas_disponiveis >= 8 for s in gratuitas)


def test_sessoes_tem_identificadores_unicos_entre_datas() -> None:
    sessoes = [
        s
        for dia in (14, 20, 21, 22, 23, 24, 26)
        for s in consultar_bilheteria(date(2026, 12, dia)).sessoes
    ]
    assert len({s.sessao_id for s in sessoes}) == len(sessoes)
    assert {s.atracao_id for s in sessoes} <= {a.id for a in ATRACOES}


@pytest.mark.parametrize("inverter", [False, True])
def test_usipa_tem_trajetos_cadastrados_nos_dois_sentidos(inverter: bool) -> None:
    for destino in ("centro-cultural-usiminas", "centro-cultural-aperam", "parque-ipanema"):
        par = (destino, "usipa") if inverter else ("usipa", destino)
        trajeto = consultar_trajeto(*par, datetime.fromisoformat("2026-12-26T11:00:00-03:00"))
        assert trajeto.duracao_minutos > 0
        assert trajeto.dados_simulados


def test_musical_das_15_nao_permite_chegar_a_comedia_das_17_de_carro() -> None:
    sessoes = consultar_bilheteria(date(2026, 12, 26)).sessoes
    musical = next(
        s for s in sessoes if s.atracao_id == "centro-cultural-usiminas" and s.horario == time(15)
    )
    fim = datetime.combine(date(2026, 12, 26), musical.horario).replace(
        tzinfo=datetime.fromisoformat("2026-12-26T00:00:00-03:00").tzinfo
    ) + timedelta(minutes=musical.duracao_minutos)
    trajeto = consultar_trajeto("centro-cultural-usiminas", "centro-cultural-aperam", fim)
    assert trajeto.chegada_estimada == datetime.fromisoformat("2026-12-26T17:25:00-03:00")
