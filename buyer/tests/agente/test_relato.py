from typing import Any

import pytest

from buyer.agente.relato import aplicar_restricoes


@pytest.mark.parametrize(("teto", "gasto"), [(0, 0), (30_000, 30_000)])
def test_bloqueio_nao_pode_virar_autorizacao_ou_falta_de_saldo(teto: int, gasto: int) -> None:
    resultado: dict[str, Any] = {
        "resposta": "Vou usar o crédito autorizado pelo chat. Você autoriza uma compra adicional?",
        "orcamento": {
            "teto_unidades": teto,
            "gasto_confirmado_unidades": gasto,
            "reservado_unidades": 0,
            "disponivel_unidades": 0,
        },
    }
    aplicar_restricoes(resultado, [{"servico": "mobilidade"}], [])
    texto = resultado["resposta"]
    assert "Você autoriza" not in texto
    assert "Vou usar o crédito" not in texto
    assert "Gasto confirmado" not in texto
    assert "USDC" not in texto
    assert "não é possível confirmar" in texto
    assert resultado["limitacao_orcamento"] is True
    if teto == 0:
        assert "compras estão desativadas" in texto
        assert resultado["orcamento"]["teto_unidades"] == 0


def test_catalogo_gratuito_preserva_resposta_mesmo_com_teto_zero() -> None:
    resultado: dict[str, Any] = {"resposta": "Parque Ipanema", "orcamento": {"teto_unidades": 0}}
    aplicar_restricoes(resultado, [], [])
    assert resultado["resposta"] == "Parque Ipanema"
    assert "limitacao_orcamento" not in resultado


def test_relato_de_bilheteria_usa_somente_consulta_confirmada() -> None:
    resultado: dict[str, Any] = {
        "resposta": "Outra resposta",
        "orcamento": {
            "teto_unidades": 30_000,
            "gasto_confirmado_unidades": 30_000,
            "reservado_unidades": 0,
        },
    }
    consultas = [
        {
            "servico": "bilheteria",
            "dados_recebidos": {
                "data": "2026-12-14",
                "sessoes": [
                    {"horario": "16:30:00", "vagas_disponiveis": 8, "preco_final_brl": "32.00"},
                ],
            },
        }
    ]
    aplicar_restricoes(resultado, [{"servico": "mobilidade"}], consultas)
    assert "**16h30:** 8 vagas informadas; R$ 32,00 por pessoa" in resultado["resposta"]
    assert "não reserva ingressos" in resultado["resposta"]
    assert resultado["consultas_confirmadas"] == consultas
