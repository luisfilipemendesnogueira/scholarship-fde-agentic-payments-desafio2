import logging

import httpx
import pytest

from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.compra import comprar_recurso
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada


def test_timeout_registra_etapa_sem_expor_mensagem(
    caplog: pytest.LogCaptureFixture,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    assinador = AssinadorKMS(
        chave,
        orcamento,
        endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
    )
    verificacoes: list[tuple[str, int]] = []

    def responder(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("segredo-ficticio-na-mensagem", request=request)

    with caplog.at_level(logging.WARNING, logger="buyer.pagamentos.compra"):
        with httpx.Client(transport=httpx.MockTransport(responder)) as http:
            with pytest.raises(httpx.ReadTimeout):
                comprar_recurso(
                    http,
                    assinador,
                    orcamento,
                    {"data": "2026-12-20"},
                    lambda transacao, valor: verificacoes.append((transacao, valor)),
                )

    assert "fase=oferta_http tipo=ReadTimeout" in caplog.text
    assert "segredo-ficticio-na-mensagem" not in caplog.text
    assert verificacoes == []
    assert assinador.reserva is None
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    assert orcamento.estado()["reservado_unidades"] == 0


def test_falha_na_verificacao_preserva_reserva_sem_repetir_pagamento(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from buyer.tests.pagamentos.test_compras_por_tarefa import transporte_simulado

    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    assinador = AssinadorKMS(
        chave,
        orcamento,
        endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
    )
    requisicoes: list[httpx.Request] = []
    verificacoes: list[tuple[str, int]] = []

    def verificar(transacao: str, valor: int) -> None:
        verificacoes.append((transacao, valor))
        raise ValueError("detalhe-ficticio-que-nao-deve-ir-ao-log")

    with caplog.at_level(logging.WARNING, logger="buyer.pagamentos.compra"):
        with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
            with pytest.raises(ValueError):
                comprar_recurso(
                    http,
                    assinador,
                    orcamento,
                    {"data": "2026-12-14"},
                    verificar,
                )

    assert len(requisicoes) == 2
    assert len(verificacoes) == 1
    assert "fase=verificacao_transferencia tipo=ValueError" in caplog.text
    assert "pagamento_transacao_observada" in caplog.text
    assert "detalhe-ficticio-que-nao-deve-ir-ao-log" not in caplog.text
    assert assinador.reserva is not None
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    assert orcamento.estado()["reservado_unidades"] == 10_000
