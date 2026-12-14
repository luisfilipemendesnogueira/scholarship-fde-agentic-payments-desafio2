import httpx
import pytest
from x402.schemas import PaymentRequired

from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_compras_por_tarefa import executar_compra, transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada, cabecalho, oferta_agenda


def test_recusa_preserva_reserva_sem_repetir_compra() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []
    transporte = transporte_simulado(requisicoes)
    recusa = PaymentRequired(
        accepts=[oferta_agenda().model_copy(update={"amount": "20000"})],
        error="invalid_exact_evm_payload_signature",
    )

    def responder(request: httpx.Request) -> httpx.Response:
        if "PAYMENT-SIGNATURE" not in request.headers:
            return transporte.handle_request(request)
        requisicoes.append(request)
        return httpx.Response(
            402,
            headers={
                "PAYMENT-REQUIRED": cabecalho(
                    recusa.model_dump(by_alias=True, exclude_none=True),
                )
            },
        )

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Pagamento recusado não deve ser confirmado.")

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        with pytest.raises(ValueError, match="invalid_exact_evm_payload_signature"):
            executar_compra(http, chave, orcamento, ServicoPago.MOBILIDADE, verificar)
    assert len(requisicoes) == 2
    assert chave.assinaturas == 1
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    assert orcamento.estado()["reservado_unidades"] == 20_000
    assert orcamento.estado()["disponivel_unidades"] == 30_000
