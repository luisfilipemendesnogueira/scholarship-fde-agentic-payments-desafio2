"""Decisões a partir de agendas confirmadas, sem nova consulta ou valores do modelo."""

from datetime import date
from typing import Any

import pytest

from buyer.agente.comparacao_agenda import comparar_agendas
from buyer.agente.planejamento import finalizar_relato
from buyer.tests.agente.test_planejamento import base
from seller.servicos.agenda import consultar_agenda

PEDIDO = (
    "Quero ouvir música e posso ir em 21 ou 23 de dezembro de 2026. "
    "Compare a programação e os preços de referência. Qual opção cabe em R$30 por pessoa? "
    "Não preciso confirmar vagas nem preço final."
)


def agendas(*dias: int) -> list[dict[str, Any]]:
    return [
        {
            "servico": "agenda",
            "dados_recebidos": consultar_agenda(date(2026, 12, dia)).model_dump(mode="json"),
        }
        for dia in dias
    ]


def test_conclusao_compara_as_datas_filtra_interesse_e_preserva_gasto() -> None:
    resultado = base(agendas(23, 21))
    resultado["orcamento"].update(gasto_confirmado_unidades=20000, disponivel_unidades=30000)
    resultado["resposta"] = "Compre a música brasileira, por R$20 finais, com vagas garantidas."
    finalizar_relato(resultado, PEDIDO, [])
    texto = resultado["resposta"]
    assert texto.startswith(
        "Pelo preço de referência, a opção que atende ao seu pedido é **Apresentação musical acústica**"
    )
    assert "18h30 ou 20h" in texto
    assert "23/12/2026" in texto
    assert "R$ 25,00" in texto
    assert "R$ 45,00" in texto
    assert "R$ 15,00 acima" in texto
    assert "música brasileira" in texto
    assert "cinema" not in texto
    assert "Oficina" not in texto
    assert "vagas garantidas" not in texto
    assert "não confirmam preço final nem vagas" in texto
    assert "Gasto confirmado" not in texto
    assert resultado["orcamento"]["gasto_confirmado_unidades"] == 20000


def test_nao_inventa_opcao_ou_sessao_de_data_nao_consultada() -> None:
    texto = comparar_agendas(agendas(21), PEDIDO)
    assert texto is not None
    assert texto.startswith("Nenhuma opção musical nas agendas consultadas cabe")
    assert "23/12/2026" not in texto
    assert "acústica" not in texto


def test_usa_precos_recebidos_em_vez_de_codificar_a_resposta_da_demo() -> None:
    dados = agendas(23)
    for sessao in dados[0]["dados_recebidos"]["sessoes"]:
        if "musical" in sessao["atividade"]:
            sessao["preco_referencia_brl"] = "35.00"
    texto = comparar_agendas(dados, PEDIDO)
    assert texto is not None
    assert texto.startswith("Nenhuma opção musical")
    assert "R$ 5,00 acima" in texto
    assert "R$ 25,00" not in texto


@pytest.mark.parametrize(
    "pedido",
    [
        "Compare a programação por R$30 por pessoa.",
        "Não quero ouvir música. Tenho R$30 por pessoa.",
        "Quero ouvir música. Tenho R$120 para todos.",
        "Quero ouvir música. Tenho R$30 por pessoa ou R$40 por pessoa.",
        "Viajante: Quero ouvir música por R$30 por pessoa.\nAgente: OK.\n\nPedido atual do viajante:\nQuero cinema.",
    ],
)
def test_nao_adivinha_interesse_ou_limite_ambiguo(pedido: str) -> None:
    assert comparar_agendas(agendas(21, 23), pedido) is None


def test_agenda_vazia_nao_afirma_que_o_local_fechou() -> None:
    texto = comparar_agendas(agendas(25), PEDIDO)
    assert texto is not None
    assert "não há sessão musical identificada" in texto
    assert "fechado" not in texto
