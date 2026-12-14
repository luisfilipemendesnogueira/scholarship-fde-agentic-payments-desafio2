from datetime import datetime

import pytest

from seller.servicos.mobilidade import consultar_trajeto


def test_trajeto_impede_chegar_a_sessao_das_1430() -> None:
    resultado = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T14:00:00-03:00"),
    )

    assert resultado.duracao_minutos == 45
    assert resultado.chegada_estimada == datetime.fromisoformat("2026-12-14T14:45:00-03:00")
    assert resultado.dados_simulados is True
    assert resultado.meio == "carro"


def test_horario_de_pico_aumenta_o_tempo_estimado() -> None:
    resultado = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T17:00:00-03:00"),
    )

    assert resultado.duracao_minutos == 60
    assert resultado.chegada_estimada == datetime.fromisoformat("2026-12-14T18:00:00-03:00")


def test_horario_utc_e_convertido_antes_de_aplicar_regra() -> None:
    resultado = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T20:00:00+00:00"),
    )

    assert resultado.saida.hour == 17
    assert resultado.duracao_minutos == 60


def test_trajeto_inverso_tambem_esta_disponivel() -> None:
    resultado = consultar_trajeto(
        "centro-cultural-usiminas",
        "parque-ipanema",
        datetime.fromisoformat("2026-12-14T14:00:00-03:00"),
    )

    assert resultado.duracao_minutos == 15


def test_mesma_atracao_nao_exige_deslocamento() -> None:
    resultado = consultar_trajeto(
        "parque-ipanema",
        "parque-ipanema",
        datetime.fromisoformat("2026-12-14T17:00:00-03:00"),
    )

    assert resultado.duracao_minutos == 0
    assert resultado.chegada_estimada == resultado.saida


@pytest.mark.parametrize(
    ("origem", "destino", "mensagem"),
    [
        (
            "local-inexistente",
            "parque-ipanema",
            "Atração não cadastrada",
        ),
        (
            "parque-ipanema",
            "pico-ana-moura",
            "Trajeto não cadastrado",
        ),
    ],
)
def test_rejeita_locais_ou_trajetos_sem_cobertura(
    origem: str,
    destino: str,
    mensagem: str,
) -> None:
    with pytest.raises(ValueError, match=mensagem):
        consultar_trajeto(
            origem,
            destino,
            datetime.fromisoformat("2026-12-14T14:00:00-03:00"),
        )


def test_rejeita_horario_sem_fuso() -> None:
    with pytest.raises(ValueError, match="com fuso"):
        consultar_trajeto(
            "parque-ipanema",
            "centro-cultural-usiminas",
            datetime(2026, 12, 14, 14, 0),
        )
