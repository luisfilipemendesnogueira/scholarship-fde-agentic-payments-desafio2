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


CASOS = [
    (
        "/agenda/cotacoes?data=2026-12-20",
        "seller.app.consultar_agenda",
        "10000",
        "sessoes",
    ),
    (
        "/bilheteria/cotacoes?data=2026-12-20",
        "seller.app.consultar_bilheteria",
        "30000",
        "sessoes",
    ),
    (
        "/mobilidade/tempo-de-trajeto"
        "?origem=parque-das-cachoeiras"
        "&destino=centro-cultural-usiminas"
        "&saida=2026-12-20T14:00:00-03:00"
        "&meio=carro",
        "seller.app.consultar_trajeto",
        "20000",
        "duracao_minutos",
    ),
]


class FacilitadorAprovador(FacilitadorTeste):
    """Aprovação fictícia usada exclusivamente pelos testes."""

    def __init__(self, liquidacao_aprovada: bool = True) -> None:
        self.liquidacao_aprovada = liquidacao_aprovada
        self.liquidacoes: list[str] = []

    async def verify(
        self,
        payload: PaymentPayload,
        requirements: PaymentRequirements,
    ) -> VerifyResponse:
        return VerifyResponse(is_valid=True)

    async def settle(
        self,
        payload: PaymentPayload,
        requirements: PaymentRequirements,
    ) -> SettleResponse:
        self.liquidacoes.append(requirements.amount)

        return SettleResponse(
            success=self.liquidacao_aprovada,
            error_reason=None if self.liquidacao_aprovada else "recusado_no_teste",
            transaction="0x" + "12" * 32,
            network=requirements.network,
        )


def pagamento_simulado(client: TestClient, url: str) -> str:
    resposta = client.get(url)
    assert resposta.status_code == 402

    anuncio = json.loads(base64.b64decode(resposta.headers["payment-required"]))

    oferta = PaymentRequirements.model_validate(anuncio["accepts"][0])

    pagamento = PaymentPayload(
        x402_version=2,
        accepted=oferta,
        payload={
            "signature": "0x" + "11" * 65,
            "authorization": {
                "from": DESTINATARIO_TESTE,
                "to": DESTINATARIO_TESTE,
                "value": oferta.amount,
                "validAfter": "0",
                "validBefore": "2000000000",
                "nonce": "0x" + "22" * 32,
            },
        },
    )

    return base64.b64encode(pagamento.model_dump_json(by_alias=True).encode()).decode()


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_rota_sem_configuracao_permanece_fechada(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    with patch(funcao) as consultar:
        with TestClient(criar_app()) as client:
            resposta = client.get(url)

        consultar.assert_not_called()

    assert resposta.status_code == 503
    assert campo not in resposta.json()


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_sem_pagamento_anuncia_preco_correto_sem_entregar_dados(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=FacilitadorTeste(),
    )

    with patch(funcao) as consultar:
        with TestClient(aplicacao) as client:
            resposta = client.get(url)

        consultar.assert_not_called()

    assert resposta.status_code == 402
    assert campo not in resposta.json()

    condicoes = json.loads(base64.b64decode(resposta.headers["payment-required"]))

    assert condicoes["x402Version"] == 2
    assert len(condicoes["accepts"]) == 1

    oferta = condicoes["accepts"][0]

    assert oferta["scheme"] == "exact"
    assert oferta["network"] == "eip155:84532"
    assert oferta["amount"] == preco
    assert oferta["payTo"] == DESTINATARIO_TESTE
    assert oferta["asset"].lower() == ("0x036cbd53842c5426634e7929541ec2318f3dcf7e")


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_pagamento_invalido_nao_libera_dados(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=FacilitadorTeste(),
    )

    with patch(funcao) as consultar:
        with TestClient(aplicacao) as client:
            resposta = client.get(
                url,
                headers={"PAYMENT-SIGNATURE": "invalido"},
            )

        consultar.assert_not_called()

    assert resposta.status_code == 402
    assert campo not in resposta.json()


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_pagamento_aprovado_entrega_recurso_e_liquida_preco_correto(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    facilitador = FacilitadorAprovador()

    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=facilitador,
    )

    with TestClient(aplicacao) as client:
        cabecalho = pagamento_simulado(client, url)
        resposta = client.get(
            url,
            headers={"PAYMENT-SIGNATURE": cabecalho},
        )

    assert resposta.status_code == 200
    assert campo in resposta.json()
    assert resposta.json()["dados_simulados"] is True
    assert "payment-response" in resposta.headers
    assert facilitador.liquidacoes == [preco]


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_liquidacao_recusada_nao_entrega_recurso(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    facilitador = FacilitadorAprovador(liquidacao_aprovada=False)

    aplicacao = criar_app(
        destinatario=DESTINATARIO_TESTE,
        facilitador=facilitador,
    )

    with TestClient(aplicacao) as client:
        cabecalho = pagamento_simulado(client, url)
        resposta = client.get(
            url,
            headers={"PAYMENT-SIGNATURE": cabecalho},
        )

    assert resposta.status_code == 402
    assert campo not in resposta.json()
    assert facilitador.liquidacoes == [preco]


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
