import logging

import httpx
import pytest
from x402 import x402ClientSync
from x402.http.x402_http_client import x402HTTPClientSync
from x402.schemas import PaymentRequired

from buyer.pagamentos.assinatura import REDE
from buyer.pagamentos.diagnostico_pagamento import diagnosticar_recusa
from buyer.tests.pagamentos.test_pagamento import cabecalho, oferta_agenda


@pytest.mark.parametrize(
    ("headers", "fase", "codigo"),
    [
        (
            {
                "PAYMENT-REQUIRED": cabecalho(
                    PaymentRequired(
                        accepts=[oferta_agenda()],
                        error="invalid_exact_evm_payload_signature",
                    ).model_dump(by_alias=True, exclude_none=True)
                )
            },
            "verificacao",
            "invalid_exact_evm_payload_signature",
        ),
        (
            {
                "PAYMENT-RESPONSE": cabecalho(
                    {
                        "success": False,
                        "errorReason": "nonce_already_used",
                        "transaction": "",
                        "network": REDE,
                    }
                )
            },
            "liquidacao",
            "nonce_already_used",
        ),
        (
            {"PAYMENT-REQUIRED": "cabecalho-invalido"},
            "resposta_invalida",
            "motivo_nao_classificado",
        ),
        ({}, "resposta_http", "motivo_nao_classificado"),
    ],
)
def test_diagnostica_sem_expor_cabecalhos(
    caplog: pytest.LogCaptureFixture,
    headers: dict[str, str],
    fase: str,
    codigo: str,
) -> None:
    resposta = httpx.Response(
        402,
        headers={
            **headers,
            "PAYMENT-SIGNATURE": "assinatura_teste_nao_publicar",
            "Authorization": "Bearer token-teste-nao-publicar",
        },
    )
    with caplog.at_level(logging.WARNING):
        erro = diagnosticar_recusa(resposta, x402HTTPClientSync(x402ClientSync()), "mobilidade")
    assert f"fase={fase}" in str(erro)
    assert f"codigo={codigo}" in str(erro)
    assert "reserva permanece pendente" in str(erro)
    for texto in (str(erro), caplog.text):
        assert "assinatura_teste_nao_publicar" not in texto
        assert "token-teste-nao-publicar" not in texto


def test_mensagem_livre_nao_e_publicada(caplog: pytest.LogCaptureFixture) -> None:
    mensagem = "Mensagem livre contendo dados que não devem ser publicados."
    exigencia = PaymentRequired(accepts=[oferta_agenda()], error=mensagem)
    resposta = httpx.Response(
        402,
        headers={
            "PAYMENT-REQUIRED": cabecalho(
                exigencia.model_dump(by_alias=True, exclude_none=True),
            )
        },
    )
    with caplog.at_level(logging.WARNING):
        erro = diagnosticar_recusa(resposta, x402HTTPClientSync(x402ClientSync()), "mobilidade")
    assert "motivo_nao_classificado" in str(erro)
    assert mensagem not in str(erro)
    assert mensagem not in caplog.text
