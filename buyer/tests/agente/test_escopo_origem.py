from copy import deepcopy
from decimal import Decimal
from typing import Any

from buyer.agente.escopo import filtrar_consultas
from buyer.agente.planejamento import bilheteria_descarta_todas, resposta_consultas


def consulta_bilheteria() -> dict[str, Any]:
    return {
        "servico": "bilheteria",
        "dados_recebidos": {
            "data": "2026-12-23",
            "sessoes": [
                {
                    "atracao_id": "centro-cultural-usiminas",
                    "atividade": "Cinema",
                    "horario": "14:00:00",
                    "preco_final_brl": "20.00",
                    "vagas_disponiveis": 6,
                },
                {
                    "atracao_id": "usipa",
                    "atividade": "Oficina",
                    "horario": "15:00:00",
                    "preco_final_brl": "12.00",
                    "vagas_disponiveis": 12,
                },
            ],
        },
    }


def test_origem_nao_vira_alternativa_ao_destino() -> None:
    consulta = consulta_bilheteria()
    original = deepcopy(consulta)
    pedido = (
        "Somos 4 pessoas. Sairemos de Usipa às 13:00, de carro, "
        "e queremos uma atividade em Centro Cultural Usiminas. "
        "Temos R$ 75 para ingressos. Qual sessão permite chegar a tempo?"
    )

    filtradas = filtrar_consultas([consulta], pedido)

    assert [sessao["atracao_id"] for sessao in filtradas[0]["dados_recebidos"]["sessoes"]] == [
        "centro-cultural-usiminas"
    ]
    assert consulta == original

    resposta = resposta_consultas([consulta], pedido)
    assert "Nenhuma das sessões consultadas atende ao pedido" in resposta
    assert "Falta verificar o trajeto" not in resposta
    assert "Oficina" not in resposta


def test_sem_programacao_dispensa_mobilidade_sem_precisar_do_grupo() -> None:
    assert bilheteria_descarta_todas(
        {"data": "2026-12-25", "sessoes": []},
        "centro-cultural-usiminas",
        None,
        None,
    )


def test_resposta_sem_campo_sessoes_nao_comprova_ausencia() -> None:
    assert not bilheteria_descarta_todas(
        {"data": "2026-12-25"},
        "centro-cultural-usiminas",
        4,
        Decimal("150"),
    )


def test_mencao_direta_sem_origem_preserva_destinos() -> None:
    filtradas = filtrar_consultas(
        [consulta_bilheteria()],
        "Compare atividades em Usipa e Centro Cultural Usiminas.",
    )
    assert len(filtradas[0]["dados_recebidos"]["sessoes"]) == 2
