from collections.abc import Callable
from typing import Any

import httpx
import pytest
from x402.schemas import PaymentRequired, PaymentRequirements

from buyer.orcamento.memoria import Orcamento, OrcamentoDaTarefa
from buyer.pagamentos.assinatura import REDE, SELLER, USDC, AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.compra import comprar_recurso
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada, cabecalho


def parametros_do_servico(servico: ServicoPago) -> dict[str, str]:
    if servico is ServicoPago.MOBILIDADE:
        return {
            "origem": "parque-das-cachoeiras",
            "destino": "centro-cultural-usiminas",
            "saida": "2026-12-14T14:00:00-03:00",
            "meio": "carro",
        }

    return {"data": "2026-12-14"}


def executar_compra(
    http: httpx.Client,
    chave: ChaveSimulada,
    orcamento: OrcamentoDaTarefa,
    servico: ServicoPago,
    verificar: Callable[[str, int], None],
) -> dict[str, Any]:
    assinador = AssinadorKMS(
        chave,
        orcamento,
        endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
        servico=servico,
    )

    return comprar_recurso(
        http,
        assinador,
        orcamento,
        parametros_do_servico(servico),
        verificar,
    )


def transporte_simulado(
    requisicoes: list[httpx.Request],
) -> httpx.MockTransport:
    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/catalogo/ofertas":
            from seller.catalogos.ofertas import OFERTAS

            return httpx.Response(
                200, json={"ofertas": [o.model_dump(mode="json") for o in OFERTAS]}
            )
        if request.url.path == "/catalogo/atracoes":
            return httpx.Response(
                200,
                json={
                    "atracoes": [
                        {"id": "parque-ipanema", "nome": "Parque Ipanema"},
                        {
                            "id": "parque-das-cachoeiras",
                            "nome": "Parque das Cachoeiras",
                        },
                        {
                            "id": "centro-cultural-usiminas",
                            "nome": "Centro Cultural Usiminas",
                        },
                    ]
                },
            )

        # Esta lista conta somente as requisições das compras pagas.
        requisicoes.append(request)

        servico = next(item for item in ServicoPago if item.rota == request.url.path)

        if "PAYMENT-SIGNATURE" not in request.headers:
            oferta = PaymentRequirements(
                scheme="exact",
                network=REDE,
                asset=USDC,
                amount=str(servico.preco_unidades),
                pay_to=SELLER,
                max_timeout_seconds=300,
                extra={"name": "USDC", "version": "2"},
            )

            exigencia = PaymentRequired(accepts=[oferta])

            return httpx.Response(
                402,
                headers={
                    "PAYMENT-REQUIRED": cabecalho(
                        exigencia.model_dump(
                            by_alias=True,
                            exclude_none=True,
                        )
                    )
                },
            )

        identificador = {
            ServicoPago.AGENDA: "11",
            ServicoPago.BILHETERIA: "22",
            ServicoPago.MOBILIDADE: "33",
        }[servico]

        from datetime import date, datetime

        from seller.servicos.agenda import consultar_agenda
        from seller.servicos.bilheteria import consultar_bilheteria
        from seller.servicos.mobilidade import consultar_trajeto

        if servico is ServicoPago.MOBILIDADE:
            dados = consultar_trajeto(
                request.url.params["origem"],
                request.url.params["destino"],
                datetime.fromisoformat(request.url.params["saida"]),
                request.url.params.get("meio", "carro"),
            ).model_dump(mode="json")
        elif servico is ServicoPago.AGENDA:
            dados = consultar_agenda(date.fromisoformat(request.url.params["data"])).model_dump(
                mode="json"
            )
        else:
            dados = consultar_bilheteria(date.fromisoformat(request.url.params["data"])).model_dump(
                mode="json"
            )

        return httpx.Response(
            200,
            headers={
                "PAYMENT-RESPONSE": cabecalho(
                    {
                        "success": True,
                        "network": REDE,
                        "transaction": "0x" + identificador * 32,
                    }
                )
            },
            json={
                **dados,
                "servico": servico.name.lower(),
                "dados_simulados": True,
            },
        )

    return httpx.MockTransport(responder)


@pytest.mark.parametrize("servico", list(ServicoPago))
def test_cliente_compra_servico_pelo_preco_autorizado(
    servico: ServicoPago,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []
    verificacoes: list[int] = []

    def verificar(transacao: str, valor: int) -> None:
        verificacoes.append(valor)

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        resultado = executar_compra(
            http,
            chave,
            orcamento,
            servico,
            verificar,
        )

    assert resultado["dados_recebidos"]["servico"] == servico.name.lower()
    assert verificacoes == [servico.preco_unidades]
    assert orcamento.estado()["gasto_confirmado_unidades"] == servico.preco_unidades
    assert orcamento.estado()["reservado_unidades"] == 0
    assert len(requisicoes) == 2
    assert chave.assinaturas == 1


@pytest.mark.parametrize(
    ("teto", "compras_esperadas", "gasto_esperado"),
    [
        (50_000, 2, 50_000),
        (30_000, 1, 30_000),
    ],
)
def test_duas_compras_http_respeitam_o_teto_da_tarefa(
    teto: int,
    compras_esperadas: int,
    gasto_esperado: int,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(teto)
    requisicoes: list[httpx.Request] = []
    verificacoes: list[int] = []

    def verificar(transacao: str, valor: int) -> None:
        verificacoes.append(valor)

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        executar_compra(
            http,
            chave,
            orcamento,
            ServicoPago.BILHETERIA,
            verificar,
        )

        if teto == 30_000:
            with pytest.raises(ValueError, match="Teto insuficiente"):
                executar_compra(
                    http,
                    chave,
                    orcamento,
                    ServicoPago.MOBILIDADE,
                    verificar,
                )
        else:
            executar_compra(
                http,
                chave,
                orcamento,
                ServicoPago.MOBILIDADE,
                verificar,
            )

    assert chave.assinaturas == compras_esperadas
    assert len(requisicoes) == compras_esperadas * 2
    assert len(verificacoes) == compras_esperadas
    assert orcamento.estado()["gasto_confirmado_unidades"] == gasto_esperado
    assert orcamento.estado()["reservado_unidades"] == 0


def test_teto_zero_nao_envia_requisicao_nem_assina() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(0)
    requisicoes: list[httpx.Request] = []

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Não deveria existir pagamento.")

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        with pytest.raises(ValueError, match="Teto insuficiente"):
            executar_compra(
                http,
                chave,
                orcamento,
                ServicoPago.AGENDA,
                verificar,
            )

    assert requisicoes == []
    assert chave.assinaturas == 0


def test_orcamentos_diferentes_sao_rejeitados() -> None:
    chave = ChaveSimulada()
    orcamento_do_assinador = Orcamento(50_000)
    outro_orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []

    assinador = AssinadorKMS(
        chave,
        orcamento_do_assinador,
        endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
    )

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Não deveria existir pagamento.")

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        with pytest.raises(ValueError, match="mesmo orçamento"):
            comprar_recurso(
                http,
                assinador,
                outro_orcamento,
                {"data": "2026-12-14"},
                verificar,
            )

    assert requisicoes == []
    assert chave.assinaturas == 0
