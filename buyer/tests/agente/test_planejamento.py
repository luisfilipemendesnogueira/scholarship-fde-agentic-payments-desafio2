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
    assert "Nenhuma das sessões consultadas atende" in texto
    assert "Sessão recomendada" not in texto
    assert "15 minutos após o início" in texto
    assert "não recomendo" in texto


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
    assert "Gasto confirmado" not in resultado["resposta"]
    assert "0,02" not in resultado["resposta"]
    assert resultado["orcamento"]["gasto_confirmado_unidades"] == 10000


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
    assert "A consulta está em revisão" in resultado["resposta"]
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


@pytest.mark.parametrize("servico", ["agenda", "bilheteria"])
def test_relato_sem_programacao_nao_inventa_eventos_nem_fechamento(servico: str) -> None:
    consulta = consultar_agenda if servico == "agenda" else consultar_bilheteria
    resultado = base(
        [
            {
                "servico": servico,
                "dados_recebidos": consulta(date(2026, 12, 25)).model_dump(mode="json"),
            }
        ]
    )
    finalizar_relato(resultado, "Somos oito pessoas, limite R$ 200.", [])
    assert "Não há programação cadastrada" in resultado["resposta"]
    assert "Isso não significa que os locais estejam fechados" in resultado["resposta"]
    assert "Nenhuma das sessões consultadas atende" not in resultado["resposta"]


def test_chegada_a_um_local_nao_confirma_chegada_aos_demais() -> None:
    from buyer.agente.planejamento import resposta_consultas

    bil = consultar_bilheteria(date(2026, 12, 20)).model_dump(mode="json")
    mob = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-20T08:00:00-03:00"),
    ).model_dump(mode="json")
    texto = resposta_consultas(
        [
            {"servico": "bilheteria", "dados_recebidos": bil},
            {"servico": "mobilidade", "dados_recebidos": mob},
        ],
        "Somos quatro pessoas, limite R$ 200.",
    )
    recomendacoes = next(
        linha for linha in texto.splitlines() if linha.startswith("Recomendo a sessão")
    )
    assert "Centro Cultural Usiminas" in recomendacoes
    assert "Usipa" not in recomendacoes
    assert "Centro Cultural Aperam" not in recomendacoes


def test_descarte_por_vagas_filtra_o_destino_com_varios_locais() -> None:
    from buyer.agente.planejamento import bilheteria_descarta_todas

    bil = consultar_bilheteria(date(2026, 12, 20)).model_dump(mode="json")
    assert bilheteria_descarta_todas(bil, "centro-cultural-usiminas", 9, Decimal("1000"))
    assert not bilheteria_descarta_todas(bil, "usipa", 9, Decimal("1000"))


@pytest.mark.parametrize(
    ("pedido", "dia", "local", "hora", "total"),
    [
        (
            "Somos seis pessoas e queremos assistir ao espetáculo infantil do Centro Cultural Usiminas no dia 20/12/2026. Temos R$200 para todos os ingressos. Qual sessão comporta o grupo? Não precisamos consultar deslocamento.",
            20,
            "centro-cultural-usiminas",
            "16:30",
            "R$ 192,00",
        ),
        (
            "Somos seis pessoas e queremos fazer a visita guiada ao zoológico da Usipa no dia 20/12/2026. Temos R$150 para os ingressos. Confira qual sessão comporta todos e informe o preço final por pessoa e o total.",
            20,
            "usipa",
            "11:00",
            "R$ 132,00",
        ),
        (
            "Quero participar da oficina sobre biodiversidade na Usipa em 24/12/2026. Somos oito pessoas. A atividade é gratuita, mas preciso conferir qual sessão tem vagas para todos. Não consulte deslocamento.",
            24,
            "usipa",
            "11:00",
            "R$ 0,00",
        ),
    ],
)
def test_recomenda_sessao_pedida_sem_exigir_deslocamento_opcional(
    pedido: str,
    dia: int,
    local: str,
    hora: str,
    total: str,
) -> None:
    from copy import deepcopy

    consulta = {
        "servico": "bilheteria",
        "dados_recebidos": consultar_bilheteria(date(2026, 12, dia)).model_dump(mode="json"),
    }
    original = deepcopy(consulta)
    resultado = base([consulta])
    finalizar_relato(resultado, pedido, [])
    texto = resultado["resposta"]
    assert texto.startswith("Recomendo a sessão")
    conclusao = texto.splitlines()[0]
    from buyer.agente.apresentacao import hora_legivel

    assert hora_legivel(hora) in conclusao and total in texto
    assert "chegada" not in conclusao
    assert "Ainda não consigo" not in texto
    assert "Chegada estimada" not in texto
    outros = {"centro-cultural-usiminas", "centro-cultural-aperam", "usipa"} - {local}
    assert not any(outro in texto for outro in outros)
    assert consulta == original
    assert len(resultado["consultas_confirmadas"][0]["dados_recebidos"]["sessoes"]) == 6


def test_nao_confirma_chegada_quando_deslocamento_solicitado_nao_foi_consultado() -> None:
    consulta = {
        "servico": "bilheteria",
        "dados_recebidos": consultar_bilheteria(date(2026, 12, 20)).model_dump(mode="json"),
    }
    resultado = base([consulta])
    finalizar_relato(
        resultado,
        "Somos quatro pessoas, limite R$150. Sairemos do Parque das Cachoeiras para chegar ao Centro Cultural Usiminas. Confira deslocamento de carro e vagas.",
        [],
    )
    assert "não foi possível confirmar a chegada" in resultado["resposta"]
    assert "Recomendo a sessão" not in resultado["resposta"]


def test_escopo_do_pedido_atual_nao_herda_o_local_da_resposta_anterior() -> None:
    from buyer.agente.escopo import filtrar_consultas

    consulta = {
        "servico": "bilheteria",
        "dados_recebidos": consultar_bilheteria(date(2026, 12, 20)).model_dump(mode="json"),
    }
    filtradas = filtrar_consultas(
        [consulta],
        "Viajante: Quero Centro Cultural Usiminas.\nAgente: Centro Cultural Aperam.\n\nPedido atual do viajante:\nAgora quero visitar o zoológico da Usipa.",
    )
    assert {s["atracao_id"] for s in filtradas[0]["dados_recebidos"]["sessoes"]} == {"usipa"}


def test_resposta_para_cliente_recomenda_e_justifica_sem_alterar_registros() -> None:
    from copy import deepcopy

    consultas = [
        {
            "servico": "bilheteria",
            "dados_recebidos": consultar_bilheteria(date(2026, 12, 20)).model_dump(mode="json"),
        },
        {
            "servico": "mobilidade",
            "dados_recebidos": consultar_trajeto(
                "parque-das-cachoeiras",
                "centro-cultural-usiminas",
                datetime.fromisoformat("2026-12-20T14:00:00-03:00"),
            ).model_dump(mode="json"),
        },
    ]
    resultado = base(consultas)
    resultado["comprovantes"] = {"transacao": "comprovante-preservado"}
    original = deepcopy(resultado)
    finalizar_relato(
        resultado,
        "Somos quatro pessoas, limite R$150. Sairemos do Parque das Cachoeiras às 14h "
        "de carro para o espetáculo do Centro Cultural Usiminas no dia 2026-12-20.",
        [],
    )
    texto = resultado["resposta"]
    recomendacao = texto.splitlines()[0]
    assert recomendacao.startswith("Recomendo")
    assert "16h30" in recomendacao and "14h30" not in recomendacao
    assert "R$ 128,00 no total" in texto
    assert "4 pessoas" in texto and "R$ 150,00" in texto
    assert "15 minutos após o início" in texto and "1h45 de antecedência" in texto
    assert "14h45 de 20/12/2026" in texto
    for tecnico in (
        "USDC",
        "Gasto confirmado",
        "Reserva pendente",
        "2026-12-20T",
        "centro-cultural",
    ):
        assert tecnico not in texto
    assert len(texto.split()) < 150
    assert {k: v for k, v in resultado.items() if k != "resposta"} == {
        k: v for k, v in original.items() if k != "resposta"
    }


def test_trajeto_apresenta_mudanca_de_dia_e_contexto_preserva_a_chegada() -> None:
    mobilidade = consultar_trajeto(
        "parque-das-cachoeiras",
        "centro-cultural-usiminas",
        datetime.fromisoformat("2026-12-14T23:30:00-03:00"),
        "bicicleta",
    ).model_dump(mode="json")
    resultado = base([{"servico": "mobilidade", "dados_recebidos": mobilidade}])
    finalizar_relato(resultado, "Quanto tempo leva de bicicleta?", [])
    texto = resultado["resposta"]
    assert "1h05" in texto
    assert "0h35 de 15/12/2026" in texto
    assert "parque-das-cachoeiras" not in texto
    contexto = (
        "Viajante: No dia 2026-12-14, iremos ao espetáculo.\nAgente: "
        + texto
        + "\n\nPedido atual do viajante:\nPor que descartou a sessão das 16h30?"
    )
    explicacao = base([])
    finalizar_relato(explicacao, contexto, [])
    assert "485 minutos de atraso" in explicacao["resposta"]


def test_esclarecimento_nao_vira_relatorio_de_orcamento() -> None:
    resultado = base([])
    resultado["resposta"] = (
        "Para verificar a chegada, preciso saber: vocês vão de carro, ônibus, bicicleta ou a pé?"
    )
    original = resultado["resposta"]
    finalizar_relato(resultado, "Somos quatro pessoas e temos orçamento de R$150. Qual sessão?", [])
    assert resultado["resposta"] == original


def test_agenda_padronizada_distingue_referencia_de_preco_final() -> None:
    resultado = base(
        [
            {
                "servico": "agenda",
                "dados_recebidos": consultar_agenda(date(2026, 12, 14)).model_dump(mode="json"),
            }
        ]
    )
    finalizar_relato(resultado, "Programação do Centro Cultural Usiminas em 14/12/2026", [])
    texto = resultado["resposta"]
    assert texto.startswith("Para **14/12/2026**")
    assert "14h30" in texto and "16h30" in texto
    assert "R$ 30,00 por pessoa" in texto
    assert "referência" in texto and "ainda precisam ser confirmados" in texto
    assert texto.endswith("*Programação simulada.*")
    assert "Gasto confirmado" not in texto and "USDC" not in texto
