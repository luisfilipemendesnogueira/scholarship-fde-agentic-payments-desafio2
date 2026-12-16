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


@pytest.mark.parametrize("falha_transporte", [False, True])
def test_falha_aparece_no_relato_e_impede_novas_assinaturas(falha_transporte: bool) -> None:
    from buyer.agente.ferramentas import criar_ferramentas
    from buyer.agente.planejamento import finalizar_relato
    from buyer.pagamentos.assinatura import AssinadorKMS
    from buyer.pagamentos.carteira import endereco_da_chave_publica

    chave = ChaveSimulada()
    orcamento = Orcamento(1_000_000)
    requisicoes: list[httpx.Request] = []
    transporte = transporte_simulado(requisicoes)
    recusas: list[str] = []

    def responder(request: httpx.Request) -> httpx.Response:
        if "PAYMENT-SIGNATURE" not in request.headers:
            return transporte.handle_request(request)
        requisicoes.append(request)
        if falha_transporte:
            raise httpx.ReadTimeout("mensagem privada do provedor", request=request)
        return httpx.Response(
            402,
            headers={
                "PAYMENT-RESPONSE": cabecalho(
                    {
                        "success": False,
                        "network": "eip155:84532",
                        "transaction": "",
                        "errorReason": "invalid_exact_evm_transaction_failed",
                    }
                )
            },
        )

    def criar(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar, lambda *_: None, recusas=recusas)
        primeira = ferramentas["comprar_bilheteria"]("2026-12-14")
        segunda = ferramentas["comprar_bilheteria"]("2026-12-14")
        outra = ferramentas["comprar_agenda"]("2026-12-20")
    assert primeira["status"] == segunda["status"] == outra["status"] == "recusado"
    assert chave.assinaturas == 1
    assert len(requisicoes) == 2
    assert orcamento.estado()["reservado_unidades"] == 30_000
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    resultado = {"orcamento": orcamento.estado(), "consultas_confirmadas": []}
    finalizar_relato(resultado, "Qual sessão cabe no orçamento de R$150?", [], recusas)
    assert "mensagem privada" not in resultado["resposta"]
    assert "Orçamento deste pedido" not in resultado["resposta"]
    assert "A consulta está em revisão" in resultado["resposta"]
    assert "Não repita a compra" in resultado["resposta"]
    assert "invalid_exact_evm_transaction_failed" not in resultado["resposta"]
    assert resultado["orcamento"] == orcamento.estado()
