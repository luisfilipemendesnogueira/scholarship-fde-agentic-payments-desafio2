"""Testa a proteção x402 sem realizar pagamentos reais."""

import base64
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from x402.schemas import (
    PaymentPayload,
    PaymentRequirements,
    SettleResponse,
    SupportedKind,
    SupportedResponse,
    VerifyResponse,
)

from seller.app import criar_app

DESTINATARIO_TESTE = "0x1111111111111111111111111111111111111111"
URL_AGENDA = "/agenda/cotacoes?data=2026-12-20"


class FacilitadorTeste:
    """Simulação que nunca aprova nem liquida pagamentos."""

    def get_supported(self) -> SupportedResponse:
        return SupportedResponse(
            kinds=[
                SupportedKind(
                    x402_version=2,
                    scheme="exact",
                    network="eip155:84532",
                    extra={"assetTransferMethod": "eip3009"},
                )
            ]
        )

    async def verify(
        self,
        payload: PaymentPayload,
        requirements: PaymentRequirements,
    ) -> VerifyResponse:
        return VerifyResponse(
            is_valid=False,
            invalid_reason="Pagamento recusado pelo teste.",
        )

    async def settle(
        self,
        payload: PaymentPayload,
        requirements: PaymentRequirements,
    ) -> SettleResponse:
        raise AssertionError("Este teste não pode liquidar pagamentos.")


def test_agenda_sem_configuracao_permanece_fechada() -> None:
    with TestClient(criar_app()) as client:
        resposta = client.get(URL_AGENDA)

    assert resposta.status_code == 503
    assert "sessoes" not in resposta.json()


def test_sem_pagamento_anuncia_402_sem_consultar_agenda() -> None:
    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=FacilitadorTeste(),
    )

    with patch("seller.app.consultar_agenda") as consultar:
        with TestClient(aplicacao) as client:
            resposta = client.get(URL_AGENDA)

        consultar.assert_not_called()

    assert resposta.status_code == 402
    assert "sessoes" not in resposta.json()

    condicoes = json.loads(base64.b64decode(resposta.headers["payment-required"]))

    assert condicoes["x402Version"] == 2
    assert len(condicoes["accepts"]) == 1

    oferta = condicoes["accepts"][0]

    assert oferta["scheme"] == "exact"
    assert oferta["network"] == "eip155:84532"
    assert oferta["amount"] == "10000"
    assert oferta["payTo"] == DESTINATARIO_TESTE
    assert oferta["asset"].lower() == ("0x036cbd53842c5426634e7929541ec2318f3dcf7e")


def test_cabecalho_de_pagamento_invalido_nao_libera_agenda() -> None:
    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=FacilitadorTeste(),
    )

    with patch("seller.app.consultar_agenda") as consultar:
        with TestClient(aplicacao) as client:
            resposta = client.get(
                URL_AGENDA,
                headers={"PAYMENT-SIGNATURE": "invalido"},
            )

        consultar.assert_not_called()

    assert resposta.status_code == 402
    assert "sessoes" not in resposta.json()


@pytest.mark.parametrize(
    "rota",
    ["/catalogo/atracoes", "/catalogo/ofertas"],
)
def test_catalogos_continuam_gratuitos(rota: str) -> None:
    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=FacilitadorTeste(),
    )

    with TestClient(aplicacao) as client:
        resposta = client.get(rota)

    assert resposta.status_code == 200
