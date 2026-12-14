import pytest
from x402 import x402ClientSync
from x402.mechanisms.evm.exact import register_exact_evm_client
from x402.schemas import PaymentRequired, PaymentRequirements

from buyer.orcamento.memoria import Orcamento, OrcamentoDaTarefa
from buyer.pagamentos.assinatura import (
    REDE,
    SELLER,
    USDC,
    AssinadorKMS,
    validar_oferta,
)
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada


def solicitar_assinatura(
    chave: ChaveSimulada,
    orcamento: OrcamentoDaTarefa,
    servico: ServicoPago,
    valor_anunciado: str,
) -> AssinadorKMS:
    assinador = AssinadorKMS(
        chave,
        orcamento,
        endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
        servico=servico,
    )

    oferta = PaymentRequirements(
        scheme="exact",
        network=REDE,
        asset=USDC,
        amount=valor_anunciado,
        pay_to=SELLER,
        max_timeout_seconds=300,
        extra={"name": "USDC", "version": "2"},
    )

    cliente = x402ClientSync()
    register_exact_evm_client(cliente, assinador, networks=REDE)
    cliente.create_payment_payload(PaymentRequired(accepts=[oferta]))

    return assinador


@pytest.mark.parametrize(
    ("teto", "assinaturas_esperadas", "gasto_esperado"),
    [
        (50_000, 2, 50_000),
        (30_000, 1, 30_000),
    ],
)
def test_mesma_tarefa_compra_bilheteria_e_respeita_teto_na_mobilidade(
    teto: int,
    assinaturas_esperadas: int,
    gasto_esperado: int,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(teto)

    bilheteria = solicitar_assinatura(
        chave,
        orcamento,
        ServicoPago.BILHETERIA,
        "30000",
    )

    assert bilheteria.reserva is not None
    orcamento.confirmar(bilheteria.reserva)

    if teto == 30_000:
        with pytest.raises(ValueError, match="Teto insuficiente"):
            solicitar_assinatura(
                chave,
                orcamento,
                ServicoPago.MOBILIDADE,
                "20000",
            )
    else:
        mobilidade = solicitar_assinatura(
            chave,
            orcamento,
            ServicoPago.MOBILIDADE,
            "20000",
        )

        assert mobilidade.reserva is not None
        orcamento.confirmar(mobilidade.reserva)

    assert chave.assinaturas == assinaturas_esperadas
    assert orcamento.estado()["gasto_confirmado_unidades"] == gasto_esperado
    assert orcamento.estado()["reservado_unidades"] == 0
    assert orcamento.estado()["disponivel_unidades"] == 0


def test_reserva_pendente_bloqueia_outra_assinatura() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(30_000)

    solicitar_assinatura(
        chave,
        orcamento,
        ServicoPago.BILHETERIA,
        "30000",
    )

    with pytest.raises(ValueError, match="Teto insuficiente"):
        solicitar_assinatura(
            chave,
            orcamento,
            ServicoPago.MOBILIDADE,
            "20000",
        )

    assert chave.assinaturas == 1
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    assert orcamento.estado()["reservado_unidades"] == 30_000


def test_teto_zero_nao_permite_assinatura() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(0)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        solicitar_assinatura(
            chave,
            orcamento,
            ServicoPago.AGENDA,
            "10000",
        )

    assert chave.assinaturas == 0


def test_assinador_rejeita_valor_diferente_do_servico_escolhido() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)

    with pytest.raises(ValueError, match="valor não autorizado"):
        solicitar_assinatura(
            chave,
            orcamento,
            ServicoPago.MOBILIDADE,
            "30000",
        )

    assert chave.assinaturas == 0
    assert orcamento.estado()["reservado_unidades"] == 0


@pytest.mark.parametrize("servico", list(ServicoPago))
def test_validacao_de_oferta_aceita_preco_fixo_do_servico(
    servico: ServicoPago,
) -> None:
    oferta = PaymentRequirements(
        scheme="exact",
        network=REDE,
        asset=USDC,
        amount=str(servico.preco_unidades),
        pay_to=SELLER,
        max_timeout_seconds=300,
        extra={"name": "USDC", "version": "2"},
    )

    validar_oferta(oferta, servico)
