"""Economia de consultas sem impedir um trajeto desejado independentemente."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx
import pytest

from buyer.agente.ferramentas import criar_ferramentas
from buyer.agente.planejamento import finalizar_relato
from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_compras_por_tarefa import transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada


@contextmanager
def ambiente(
    pedido: str,
) -> Iterator[
    tuple[
        dict[str, Any],
        Orcamento,
        list[ServicoPago],
        list[httpx.Request],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]
]:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    assinadores: list[ServicoPago] = []
    requisicoes: list[httpx.Request] = []
    consultas: list[dict[str, Any]] = []
    bloqueios: list[dict[str, Any]] = []

    def criar(servico: ServicoPago) -> AssinadorKMS:
        assinadores.append(servico)
        return AssinadorKMS(
            chave,
            orcamento,
            servico=servico,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
        )

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(
            http,
            orcamento,
            criar,
            lambda *_: None,
            pedido=pedido,
            consultas=consultas,
            bloqueios=bloqueios,
        )
        yield ferramentas, orcamento, assinadores, requisicoes, consultas, bloqueios


def mobilidade(ferramentas: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    retorno: dict[str, Any] = ferramentas["comprar_mobilidade"](
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        "2026-12-14T14:00:00-03:00",
        meio="carro",
        **kwargs,
    )
    return retorno


@pytest.mark.parametrize(
    "pedido", ["Somos nove pessoas, limite R$ 300.", "Somos quatro pessoas, limite R$ 127."]
)
def test_descartar_sessoes_economiza_mobilidade_antes_do_assinador(pedido: str) -> None:
    with ambiente(pedido) as (
        ferramentas,
        orcamento,
        assinadores,
        requisicoes,
        consultas,
        bloqueios,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        for _ in range(2):
            retorno = mobilidade(ferramentas, finalidade="sessao")
            assert retorno["status"] == "dados_ja_suficientes"
            assert retorno["gasto_nesta_chamada_usdc"] == "0.00"
        assert assinadores == [ServicoPago.BILHETERIA]
        assert len(requisicoes) == 2
        assert bloqueios == []
        assert orcamento.estado() == {
            "teto_unidades": 50_000,
            "gasto_confirmado_unidades": 30_000,
            "reservado_unidades": 0,
            "disponivel_unidades": 20_000,
        }
        resultado = {
            "resposta": "Recomendo 16h30.",
            "orcamento": orcamento.estado(),
            "consultas_confirmadas": consultas,
        }
        finalizar_relato(resultado, pedido, [])
        assert "Nenhuma das sessões consultadas atende" in resultado["resposta"]
        assert "Gasto confirmado" not in resultado["resposta"]
        assert resultado["orcamento"] == orcamento.estado()


def test_uma_sessao_candidata_ainda_permite_comprar_trajeto() -> None:
    with ambiente("Somos quatro pessoas, limite R$ 150.") as (
        ferramentas,
        orcamento,
        assinadores,
        requisicoes,
        _,
        _,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        retorno = mobilidade(ferramentas, finalidade="sessao")
        assert retorno["status"] == "compra_confirmada"
        assert assinadores == [ServicoPago.BILHETERIA, ServicoPago.MOBILIDADE]
        assert len(requisicoes) == 4
        assert orcamento.estado()["gasto_confirmado_unidades"] == 50_000
        assert all("finalidade" not in r.url.params for r in requisicoes)


def test_trajeto_independente_continua_disponivel_sem_vagas() -> None:
    with ambiente("Somos nove pessoas, limite R$ 300. Quero o trajeto mesmo sem vagas.") as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        _,
        _,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        retorno = mobilidade(ferramentas, finalidade="trajeto")
        assert retorno["status"] == "compra_confirmada"
        assert assinadores == [ServicoPago.BILHETERIA, ServicoPago.MOBILIDADE]
        assert orcamento.estado()["gasto_confirmado_unidades"] == 50_000


@pytest.mark.parametrize("data_bilheteria", [None, "2026-12-20"])
def test_sessao_exige_bilheteria_da_data_correta_antes_de_assinar(
    data_bilheteria: str | None,
) -> None:
    with ambiente("Somos quatro pessoas, limite R$ 150.") as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        _,
        bloqueios,
    ):
        if data_bilheteria:
            ferramentas["comprar_bilheteria"](data_bilheteria)
        retorno = mobilidade(ferramentas, finalidade="sessao")
        assert retorno["status"] == "consulta_previa_necessaria"
        assert ServicoPago.MOBILIDADE not in assinadores
        assert orcamento.estado()["reservado_unidades"] == 0
        assert bloqueios == []


def test_sem_tamanho_de_grupo_nao_conclui_que_faltam_vagas() -> None:
    with ambiente("Qual sessão posso escolher?") as (ferramentas, _, assinadores, _, _, _):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        assert mobilidade(ferramentas, finalidade="sessao")["status"] == "compra_confirmada"
        assert ServicoPago.MOBILIDADE in assinadores


def test_finalidade_invalida_nao_acessa_pagamento() -> None:
    with ambiente("Trajeto de carro") as (ferramentas, orcamento, assinadores, requisicoes, _, _):
        assert mobilidade(ferramentas, finalidade="outra")["status"] == "recusado"
        assert assinadores == []
        assert requisicoes == []
        assert orcamento.estado()["reservado_unidades"] == 0


def test_agente_reordena_consultas_e_nao_compra_mobilidade_inutil() -> None:
    from datetime import date

    from buyer.agente.loop import criar_agente, executar_agente
    from buyer.agente.relato import aplicar_restricoes
    from buyer.tests.suporte.modelo_simulado import ModeloSimulado

    pedido = "Somos nove pessoas, limite R$ 300. Qual sessão devemos escolher?"
    argumentos = {
        "origem": "parque-das-cachoeiras",
        "destino": "centro-cultural-usiminas",
        "saida": "2026-12-14T14:00:00-03:00",
        "finalidade": "sessao",
    }
    modelo = ModeloSimulado(
        [
            {"ferramenta": "comprar_mobilidade", "argumentos": argumentos},
            {"ferramenta": "comprar_bilheteria", "argumentos": {"data_visita": "2026-12-14"}},
            {"ferramenta": "comprar_mobilidade", "argumentos": argumentos},
            {"texto": "Recomendo a sessão das 16h30 para nove pessoas."},
        ]
    )
    with ambiente(pedido) as (
        ferramentas,
        orcamento,
        assinadores,
        requisicoes,
        consultas,
        bloqueios,
    ):
        agente = criar_agente(modelo, ferramentas, date(2026, 12, 14))
        resultado = executar_agente(agente, pedido, orcamento)
        aplicar_restricoes(resultado, bloqueios, consultas)
        finalizar_relato(resultado, pedido, [])
        assert resultado["status"] == "concluida"
        assert assinadores == [ServicoPago.BILHETERIA]
        assert len(requisicoes) == 2
        assert "Nenhuma das sessões consultadas atende" in resultado["resposta"]
        assert resultado["gasto_usdc_teste"] == "0.030000"
        assert resultado["reservado_usdc_teste"] == "0.000000"


@pytest.mark.parametrize("finalidade", [None, "trajeto", "sessao"])
def test_pedido_de_sessao_impede_contornar_descarte_com_finalidade(
    finalidade: str | None,
) -> None:
    pedido = "Somos nove pessoas, limite R$ 300. Qual sessão devemos escolher?"
    with ambiente(pedido) as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        _,
        _,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        argumentos = {} if finalidade is None else {"finalidade": finalidade}
        retorno = mobilidade(ferramentas, **argumentos)

        assert retorno["status"] == "dados_ja_suficientes"
        assert assinadores == [ServicoPago.BILHETERIA]
        assert orcamento.estado()["gasto_confirmado_unidades"] == 30_000
        assert orcamento.estado()["reservado_unidades"] == 0


def test_finalidade_trajeto_nao_dispensa_bilheteria_em_pedido_de_sessao() -> None:
    with ambiente("Somos quatro pessoas. Qual sessão devemos escolher?") as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        _,
        _,
    ):
        retorno = mobilidade(ferramentas, finalidade="trajeto")
        assert retorno["status"] == "consulta_previa_necessaria"
        assert assinadores == []
        assert orcamento.estado()["reservado_unidades"] == 0


def test_pedido_de_sessao_preserva_trajeto_explicitamente_independente() -> None:
    pedido = (
        "Somos nove pessoas, limite R$ 300. Qual sessão devemos escolher? "
        "Quero o trajeto mesmo sem vagas."
    )
    with ambiente(pedido) as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        _,
        _,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        retorno = mobilidade(ferramentas, finalidade="trajeto")

        assert retorno["status"] == "compra_confirmada"
        assert assinadores == [ServicoPago.BILHETERIA, ServicoPago.MOBILIDADE]
        assert orcamento.estado()["gasto_confirmado_unidades"] == 50_000


@pytest.mark.parametrize("finalidade", [None, "trajeto", "sessao"])
def test_programacao_vazia_nao_assina_mobilidade(
    monkeypatch: pytest.MonkeyPatch,
    finalidade: str | None,
) -> None:
    import sys

    transporte_original = transporte_simulado

    def transporte_sem_programacao(
        requisicoes: list[httpx.Request],
    ) -> httpx.MockTransport:
        base = transporte_original(requisicoes)

        def responder(request: httpx.Request) -> httpx.Response:
            resposta = base.handle_request(request)
            if request.url.path == "/bilheteria/cotacoes" and resposta.status_code == 200:
                dados = resposta.json()
                dados["sessoes"] = []
                cabecalhos = {
                    nome: valor
                    for nome, valor in resposta.headers.items()
                    if nome.lower() not in {"content-length", "content-encoding"}
                }
                return httpx.Response(
                    200,
                    headers=cabecalhos,
                    json=dados,
                    request=request,
                )
            return resposta

        return httpx.MockTransport(responder)

    monkeypatch.setattr(
        sys.modules[__name__],
        "transporte_simulado",
        transporte_sem_programacao,
    )

    pedido = "Somos quatro pessoas, limite R$ 150. Qual sessão devemos escolher?"
    with ambiente(pedido) as (
        ferramentas,
        orcamento,
        assinadores,
        _,
        consultas,
        _,
    ):
        ferramentas["comprar_bilheteria"]("2026-12-14")
        assert consultas[0]["dados_recebidos"]["sessoes"] == []

        argumentos = {} if finalidade is None else {"finalidade": finalidade}
        retorno = mobilidade(ferramentas, **argumentos)

        assert retorno["status"] == "dados_ja_suficientes"
        assert assinadores == [ServicoPago.BILHETERIA]
        assert orcamento.estado()["gasto_confirmado_unidades"] == 30_000
        assert orcamento.estado()["reservado_unidades"] == 0
