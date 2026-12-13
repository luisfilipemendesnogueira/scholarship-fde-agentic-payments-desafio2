"""Testa o adaptador Lambda sem publicar ou pagar consultas."""

import base64
import json
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlsplit

import pytest

from seller.app import criar_app
from seller.lambda_handler import criar_handler
from seller.tests.test_pagamentos import (
    CASOS,
    DESTINATARIO_TESTE,
    FacilitadorTeste,
)


def evento_http(url: str) -> dict[str, Any]:
    partes = urlsplit(url)

    return {
        "version": "2.0",
        "routeKey": "GET /{proxy+}",
        "rawPath": partes.path,
        "rawQueryString": partes.query,
        "headers": {
            "host": "seller.example",
        },
        "requestContext": {
            "requestId": "teste-local",
            "domainName": "seller.example",
            "stage": "$default",
            "http": {
                "method": "GET",
                "path": partes.path,
                "sourceIp": "127.0.0.1",
                "protocol": "HTTP/1.1",
            },
        },
        "isBase64Encoded": False,
    }


def contexto_lambda() -> Any:
    return SimpleNamespace(aws_request_id="teste-local")


@pytest.mark.parametrize(
    "rota",
    ["/health", "/catalogo/atracoes", "/catalogo/ofertas"],
)
def test_lambda_mantem_rotas_gratuitas(rota: str) -> None:
    handler = criar_handler(criar_app())

    resposta = handler(evento_http(rota), contexto_lambda())

    assert resposta["statusCode"] == 200
    assert isinstance(json.loads(resposta["body"]), dict)


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_lambda_sem_configuracao_mantem_rota_fechada(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    handler = criar_handler(criar_app())

    resposta = handler(evento_http(url), contexto_lambda())

    assert resposta["statusCode"] == 503


@pytest.mark.parametrize(("url", "funcao", "preco", "campo"), CASOS)
def test_lambda_anuncia_pagamento_sem_entregar_recurso(
    url: str,
    funcao: str,
    preco: str,
    campo: str,
) -> None:
    handler = criar_handler(
        criar_app(
            destinatario=DESTINATARIO_TESTE,
            facilitador=FacilitadorTeste(),
        )
    )

    resposta = handler(evento_http(url), contexto_lambda())

    assert resposta["statusCode"] == 402

    headers = {nome.lower(): valor for nome, valor in resposta["headers"].items()}
    anuncio = json.loads(base64.b64decode(headers["payment-required"]))

    assert anuncio["accepts"][0]["amount"] == preco
    assert campo not in json.loads(resposta["body"])
