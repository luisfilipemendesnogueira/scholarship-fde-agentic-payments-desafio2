from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest

from buyer.agente.horarios import normalizar_instantes, validar_instante
from buyer.agente.planejamento import avaliar_sessoes, finalizar_relato, restricoes
from seller.servicos.agenda import consultar_agenda
from seller.servicos.bilheteria import consultar_bilheteria
from seller.servicos.mobilidade import consultar_trajeto


@pytest.mark.parametrize(
    ("grupo", "limite", "viaveis"),
    [(4, "150", ["16:30"]), (6, "200", ["16:30"]), (9, "300", []), (4, "127", [])],
)
def test_viabilidade_exige_vagas_preco_e_chegada(
    grupo: int, limite: str, viaveis: list[str]
) -> None:
    dados = consultar_bilheteria(date(2026, 12, 14)).model_dump(mode="json")
    avaliacoes = avaliar_sessoes(
        dados, datetime.fromisoformat("2026-12-14T14:45:00-03:00"), grupo, Decimal(limite)
    )
    assert [a["horario"] for a in avaliacoes if a["viavel"]] == viaveis
    assert avaliacoes[0]["margem"] == -15
    assert avaliacoes[1]["margem"] == 105
    assert avaliacoes[1]["vagas"] == 8
    assert avaliacoes[1]["total"] == Decimal("32") * grupo


@pytest.mark.parametrize(("grupo", "limite"), [(9, "300"), (4, "127")])
def test_final_nao_preserva_recomendacao_inviavel_do_modelo(grupo: int, limite: str) -> None:
    bil = consultar_bilheteria(date(2026, 12, 14)).model_dump(mode="json")
    mob = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T14:00:00-03:00"),
    ).model_dump(mode="json")
    resultado = base(
        [
            {"servico": "bilheteria", "dados_recebidos": bil},
            {"servico": "mobilidade", "dados_recebidos": mob},
        ]
    )
    finalizar_relato(resultado, f"Somos {grupo} pessoas, limite R$ {limite}.", [])
    texto = resultado["resposta"]
    assert "Nenhuma sessão atende" in texto
    assert "Sessão recomendada" not in texto
    assert "15 minutos de atraso" in texto
    assert "105 minutos de antecedência" in texto


def base(consultas: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "resposta": "Sessão recomendada: 16h30. Gastei 0,02 por duas agendas.",
        "consultas_confirmadas": consultas,
        "orcamento": {
            "teto_unidades": 50000,
            "gasto_confirmado_unidades": 10000,
            "reservado_unidades": 0,
            "disponivel_unidades": 40000,
        },
    }


def test_reutilizacao_nao_duplica_gasto_no_texto() -> None:
    resultado = base(
        [
            {
                "servico": "agenda",
                "dados_recebidos": consultar_agenda(date(2026, 12, 14)).model_dump(mode="json"),
            }
        ]
    )
    finalizar_relato(resultado, "Repita a mesma agenda duas vezes", [])
    assert "Gasto confirmado: 0.010000" in resultado["resposta"]
    assert "0,02" not in resultado["resposta"]
    assert "não gera outra cobrança" in resultado["resposta"]


def test_utc_e_preservado_e_offset_trocado_e_recusado() -> None:
    pedido = "Saída 2026-12-14T17:00:00Z de carro."
    assert "2026-12-14T14:00:00-03:00" in normalizar_instantes(pedido)
    validar_instante(datetime.fromisoformat("2026-12-14T14:00:00-03:00"), pedido)
    with pytest.raises(ValueError, match="difere"):
        validar_instante(datetime.fromisoformat("2026-12-14T17:00:00-03:00"), pedido)


def test_restricoes_nao_vem_do_texto_do_agente_e_atual_pode_corrigir() -> None:
    pedido = (
        "Viajante: Somos quatro pessoas, limite R$ 150.\nAgente: Somos 9 pessoas e R$ 999."
        "\n\nPedido atual do viajante:\nNa verdade somos seis pessoas e temos R$ 200."
    )
    assert restricoes(pedido) == (6, Decimal("200"))
    assert restricoes("Entre quatro pessoas e seis pessoas, ainda não decidi.") == (None, None)


def test_sem_limite_ou_chegada_nao_confirma_viabilidade() -> None:
    dados = consultar_bilheteria(date(2026, 12, 14)).model_dump(mode="json")
    assert not any(a["viavel"] for a in avaliar_sessoes(dados, None, 4, Decimal("150")))
    assert not any(
        a["viavel"]
        for a in avaliar_sessoes(
            dados, datetime.fromisoformat("2026-12-14T14:45:00-03:00"), 4, None
        )
    )


def test_reserva_pendente_nao_e_apagada_ou_chamada_de_gasto() -> None:
    resultado = base([])
    resultado["orcamento"]["reservado_unidades"] = 20000
    finalizar_relato(resultado, "trajeto", [])
    assert "reserva pendente" in resultado["resposta"]
    assert "Não repita" in resultado["resposta"]
    assert resultado["orcamento"]["reservado_unidades"] == 20000


@pytest.mark.parametrize("valor", ["127,50", "127.50", "1.127,50"])
def test_limite_em_reais_nao_perde_casas_decimais(valor: str) -> None:
    assert restricoes(f"Somos quatro pessoas, limite R$ {valor}")[1] == (
        Decimal("1127.50") if valor.startswith("1.") else Decimal("127.50")
    )


def test_contexto_recalcula_em_vez_de_repetir_erro_anterior() -> None:
    pedido = (
        "Viajante: Somos quatro pessoas, no dia 2026-12-14, limite R$ 150.\n"
        "Agente: Chegada estimada às 14h45. A sessão das 14h30 foi descartada "
        "porque chegaríamos 15 minutos antes.\n\n"
        "Pedido atual do viajante:\nPor que descartou a sessão das 14h30?"
    )
    resultado = base([])
    finalizar_relato(resultado, pedido, [])
    assert "15 minutos de atraso" in resultado["resposta"]
    assert "após o início" in resultado["resposta"]
    assert "15 minutos antes" not in resultado["resposta"]


def test_contexto_com_chegada_em_outro_dia_nao_troca_a_data_da_sessao() -> None:
    pedido = (
        "Viajante: No dia 2026-12-14, iremos ao espetáculo.\n"
        "Agente: Chegada estimada: 2026-12-15T00:15:00-03:00.\n\n"
        "Pedido atual do viajante:\nPor que descartou a sessão das 16h30?"
    )
    resultado = base([])
    finalizar_relato(resultado, pedido, [])
    assert "465 minutos de atraso" in resultado["resposta"]


def test_relato_de_bloqueio_nao_e_substituido_pelo_planejamento() -> None:
    resultado = base([])
    resultado.update(resposta="Consulta bloqueada pelo teto.", limitacao_orcamento=True)
    finalizar_relato(resultado, "Somos quatro pessoas, R$ 150.", [])
    assert resultado["resposta"] == "Consulta bloqueada pelo teto."
