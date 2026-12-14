"""Valida meios de transporte e sua integração com a rota paga."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from seller.app import criar_app
from seller.servicos.mobilidade import MeioTransporte, consultar_trajeto
from seller.tests.test_pagamentos import (
    DESTINATARIO_TESTE,
    FacilitadorAprovador,
    pagamento_simulado,
)


@pytest.mark.parametrize(
    ("meio", "minutos", "minutos_pico"),
    [
        ("carro", 45, 60),
        ("onibus", 75, 95),
        ("a_pe", 180, 180),
        ("bicicleta", 65, 65),
    ],
)
def test_duracao_e_chegada_consideram_meio_e_horario(
    meio: MeioTransporte,
    minutos: int,
    minutos_pico: int,
) -> None:
    for hora, esperado in ((14, minutos), (17, minutos_pico)):
        saida = datetime.fromisoformat(f"2026-12-14T{hora}:00:00-03:00")
        resultado = consultar_trajeto(
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            saida,
            meio,
        )

        assert resultado.meio == meio
        assert resultado.duracao_minutos == esperado
        assert resultado.chegada_estimada == saida + timedelta(minutes=esperado)
        assert resultado.dados_simulados is True


@pytest.mark.parametrize("meio", ["carro", "onibus", "a_pe", "bicicleta"])
def test_rota_paga_entrega_meio_solicitado_pelo_mesmo_preco(meio: str) -> None:
    facilitador = FacilitadorAprovador()
    app = criar_app(DESTINATARIO_TESTE, facilitador)
    url = (
        "/mobilidade/tempo-de-trajeto"
        "?origem=parque-das-cachoeiras&destino=centro-cultural-usiminas"
        f"&saida=2026-12-14T14:00:00-03:00&meio={meio}"
    )

    with TestClient(app) as client:
        pagamento = pagamento_simulado(client, url)
        resposta = client.get(url, headers={"PAYMENT-SIGNATURE": pagamento})

    assert resposta.status_code == 200
    assert resposta.json()["meio"] == meio
    assert facilitador.liquidacoes == ["20000"]


def test_transporte_invalido_nao_liquida_pagamento() -> None:
    facilitador = FacilitadorAprovador()
    app = criar_app(DESTINATARIO_TESTE, facilitador)
    url = (
        "/mobilidade/tempo-de-trajeto"
        "?origem=parque-ipanema&destino=centro-cultural-usiminas"
        "&saida=2026-12-14T14:00:00-03:00&meio=helicoptero"
    )

    with TestClient(app) as client:
        pagamento = pagamento_simulado(client, url)
        resposta = client.get(url, headers={"PAYMENT-SIGNATURE": pagamento})

    assert resposta.status_code == 422
    assert facilitador.liquidacoes == []


def test_caminhada_pode_tornar_as_duas_sessoes_inviaveis() -> None:
    chegada = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T14:00:00-03:00"),
        "a_pe",
    ).chegada_estimada

    assert chegada == datetime.fromisoformat("2026-12-14T17:00:00-03:00")
    assert chegada > datetime.fromisoformat("2026-12-14T16:30:00-03:00")
