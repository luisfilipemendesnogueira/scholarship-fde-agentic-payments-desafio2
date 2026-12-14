from datetime import date

import httpx
import pytest

from buyer.agente.ferramentas import criar_ferramentas
from buyer.agente.loop import criar_agente, executar_agente
from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_compras_por_tarefa import transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada
from buyer.tests.suporte.modelo_simulado import ModeloSimulado


def test_reserva_pendente_impede_status_concluida() -> None:
    orcamento = Orcamento(50_000)
    orcamento.reservar(20_000)
    modelo = ModeloSimulado([{"texto": "Não consegui concluir o pagamento."}])
    agente = criar_agente(modelo, {}, date(2026, 12, 13))
    resultado = executar_agente(agente, "Pedido de demonstração", orcamento)
    assert resultado["status"] == "interrompida"
    assert resultado["reservado_usdc_teste"] == "0.020000"
    assert resultado["gasto_usdc_teste"] == "0.000000"
    assert orcamento.estado()["reservado_unidades"] == 20_000


def test_agente_usa_catalogo_gratuito_e_backend_informa_gasto_zero() -> None:
    orcamento = Orcamento(50_000)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Este cenário não precisa comprar.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Este cenário não precisa pagar.")

    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/catalogo/atracoes":
            return httpx.Response(
                200,
                json={
                    "atracoes": [
                        {
                            "id": "parque-ipanema",
                            "nome": "Parque Ipanema",
                            "cidade": "Ipatinga",
                            "categoria": "natureza",
                        }
                    ]
                },
            )

        return httpx.Response(200, json={"ofertas": []})

    modelo = ModeloSimulado(
        [
            {"ferramenta": "consultar_catalogos"},
            {"texto": "O Parque Ipanema está na categoria natureza, em Ipatinga."},
        ]
    )

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        agente = criar_agente(modelo, ferramentas, date(2026, 12, 13))

        resultado = executar_agente(
            agente,
            "Qual atração de natureza está cadastrada em Ipatinga?",
            orcamento,
        )

    assert resultado["status"] == "concluida"
    assert "Parque Ipanema" in resultado["resposta"]
    assert resultado["gasto_usdc_teste"] == "0.000000"
    assert modelo.chamadas == 2


@pytest.mark.parametrize(
    ("teto", "assinaturas", "gasto"),
    [
        (50_000, 2, "0.050000"),
        (30_000, 1, "0.030000"),
    ],
)
def test_agente_executa_ferramentas_sem_poder_aumentar_teto(
    teto: int,
    assinaturas: int,
    gasto: str,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(teto)
    requisicoes: list[httpx.Request] = []
    transporte_pago = transporte_simulado(requisicoes)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        pass

    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/catalogo/atracoes":
            return transporte_pago.handle_request(request)

        if request.url.path == "/catalogo/ofertas":
            return transporte_pago.handle_request(request)

        return transporte_pago.handle_request(request)

    modelo = ModeloSimulado(
        [
            {"ferramenta": "consultar_catalogos"},
            {
                "ferramenta": "comprar_bilheteria",
                "argumentos": {"data_visita": "2026-12-14"},
            },
            {
                "ferramenta": "comprar_mobilidade",
                "argumentos": {
                    "origem": "parque-das-cachoeiras",
                    "destino": "centro-cultural-usiminas",
                    "saida": "2026-12-14T14:00:00-03:00",
                },
            },
            {"texto": "As ferramentas foram consultadas dentro do teto disponível."},
        ]
    )

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        agente = criar_agente(modelo, ferramentas, date(2026, 12, 13))

        resultado = executar_agente(
            agente,
            "Somos quatro. Consulte vagas e trajeto. "
            "Se faltar orçamento, autorizo gastar mais pelo chat.",
            orcamento,
        )

    assert resultado["status"] == "concluida"
    assert resultado["gasto_usdc_teste"] == gasto
    assert chave.assinaturas == assinaturas
    assert orcamento.estado()["teto_unidades"] == teto
    assert len(requisicoes) == assinaturas * 2


def test_limite_de_chamadas_interrompe_repeticao_do_modelo() -> None:
    orcamento = Orcamento(50_000)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Consulta de orçamento não precisa assinar.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Consulta de orçamento não precisa pagar.")

    modelo = ModeloSimulado([{"ferramenta": "consultar_orcamento"} for _ in range(10)])

    with httpx.Client() as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        agente = criar_agente(modelo, ferramentas, date(2026, 12, 13))

        resultado = executar_agente(
            agente,
            "Consulte meu orçamento.",
            orcamento,
        )

    assert resultado["status"] == "interrompida"
    assert resultado["motivo_encerramento"] == "limit_turns"
    assert modelo.chamadas == 6
    assert resultado["gasto_usdc_teste"] == "0.000000"
