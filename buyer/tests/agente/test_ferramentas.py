from typing import Any

import httpx
import pytest

from buyer.agente.ferramentas import criar_ferramentas
from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.servicos import ServicoPago
from buyer.tests.pagamentos.test_compras_por_tarefa import transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada


@pytest.mark.parametrize(
    "par",
    [("parque-ipanema", "parque-das-cachoeiras"), ("parque-das-cachoeiras", "parque-ipanema")],
)
def test_par_sem_cobertura_nao_assina_nem_reserva(par: tuple[str, str]) -> None:
    orcamento = Orcamento(50000)
    requisicoes: list[httpx.Request] = []

    def proibido(*args: Any) -> Any:
        raise AssertionError("Não pode acessar pagamento fora da cobertura.")

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, proibido, proibido)
        retorno = ferramentas["comprar_mobilidade"](*par, "2026-12-14T14:00:00-03:00", "carro")
    assert retorno["status"] == "recusado"
    assert "sem cobertura" in retorno["motivo"]
    assert orcamento.estado()["reservado_unidades"] == 0
    assert requisicoes == []


def test_ferramenta_recusa_fuso_alterado_antes_de_acessar_http_ou_kms() -> None:
    def proibido(*args: Any) -> Any:
        raise AssertionError("Não deveria assinar.")

    with httpx.Client() as http:
        ferramentas = criar_ferramentas(
            http, Orcamento(20000), proibido, proibido, pedido="Saída em 2026-12-14T17:00:00Z"
        )
        resultado = ferramentas["comprar_mobilidade"](
            "parque-ipanema", "centro-cultural-usiminas", "2026-12-14T17:00:00-03:00"
        )
    assert resultado["status"] == "recusado"
    assert "14:00:00-03:00" in resultado["motivo"]


def test_comparacao_corrige_explicacao_anterior_sem_pagamento() -> None:
    from buyer.agente.planejamento import finalizar_relato

    def proibido(*args: Any) -> Any:
        raise AssertionError("Não deveria pagar.")

    comparacoes: list[str] = []
    orcamento = Orcamento(0)
    with httpx.Client() as http:
        ferramentas = criar_ferramentas(
            http, orcamento, proibido, proibido, comparacoes=comparacoes
        )
        comparacao = ferramentas["comparar_horarios"](
            "2026-12-14T14:45:00-03:00", "2026-12-14T14:30:00-03:00"
        )
    resultado = {"resposta": "Chegará 15 minutos antes.", "orcamento": orcamento.estado()}
    finalizar_relato(resultado, "Por que descartou 14h30?", comparacoes)
    assert comparacao["antecedencia_minutos"] == -15
    assert "15 minutos de atraso" in resultado["resposta"]
    assert "15 minutos antes" not in resultado["resposta"]


def test_utc_e_horario_local_equivalente_usam_uma_unica_compra() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(20000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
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
            criar_assinador,
            lambda *_: None,
            pedido="Saída em 2026-12-14T17:00:00Z",
        )
        comprar = ferramentas["comprar_mobilidade"]
        primeira = comprar(
            "parque-das-cachoeiras", "centro-cultural-usiminas", "2026-12-14T17:00:00Z"
        )
        segunda = comprar(
            "parque-das-cachoeiras", "centro-cultural-usiminas", "2026-12-14T14:00:00-03:00"
        )
    assert primeira["dados_recebidos"]["duracao_minutos"] == 45
    assert primeira["dados_recebidos"]["chegada_estimada"] == "2026-12-14T14:45:00-03:00"
    assert segunda["reutilizado"] is True
    assert chave.assinaturas == 1
    assert len(requisicoes) == 2


def test_recusa_de_cobertura_nao_vira_falha_de_pagamento_na_resposta() -> None:
    from buyer.agente.planejamento import finalizar_relato

    def proibido(*args: Any) -> Any:
        raise AssertionError("Não deveria pagar.")

    orcamento = Orcamento(50000)
    recusas: list[str] = []
    with httpx.Client(transport=transporte_simulado([])) as http:
        ferramentas = criar_ferramentas(http, orcamento, proibido, proibido, recusas=recusas)
        ferramentas["comprar_mobilidade"](
            "parque-ipanema", "parque-das-cachoeiras", "2026-12-14T14:00:00-03:00"
        )
    resultado = {
        "resposta": "Houve erro no pagamento, tente de novo.",
        "orcamento": orcamento.estado(),
    }
    finalizar_relato(resultado, "Quanto tempo leva?", [], recusas)
    assert "sem cobertura" in resultado["resposta"]
    assert "Houve erro" not in resultado["resposta"]
    assert orcamento.estado()["reservado_unidades"] == 0


@pytest.mark.parametrize(
    ("origem", "destino"),
    [
        ("Parque das Cachoeiras", "Centro Cultural Usiminas"),
        ("parque-das-cachoeiras", "centro-cultural-usiminas"),
        ("  PARQUE DAS CACHOEIRAS  ", "centro cultural usiminas"),
    ],
)
def test_atracoes_sao_resolvidas_antes_de_comprar_trajeto(
    origem: str,
    destino: str,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(20_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        assert valor == 20_000

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        resultado = ferramentas["comprar_mobilidade"](
            origem,
            destino,
            "2026-12-14T14:00:00-03:00",
            meio="bicicleta",
        )

    assert resultado["status"] == "compra_confirmada"
    assert chave.assinaturas == 1
    assert len(requisicoes) == 2
    assert orcamento.estado()["gasto_confirmado_unidades"] == 20_000
    for request in requisicoes:
        assert request.url.params["origem"] == "parque-das-cachoeiras"
        assert request.url.params["destino"] == "centro-cultural-usiminas"
        assert request.url.params["meio"] == "bicicleta"


def test_atracao_desconhecida_nao_acessa_carteira() -> None:
    orcamento = Orcamento(20_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Não deveria acessar a carteira.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Não deveria existir pagamento.")

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        resultado = ferramentas["comprar_mobilidade"](
            "Lugar inexistente",
            "Centro Cultural Usiminas",
            "2026-12-14T14:00:00-03:00",
            meio="bicicleta",
        )

    assert resultado["status"] == "recusado"
    assert requisicoes == []
    assert orcamento.estado()["reservado_unidades"] == 0


@pytest.mark.parametrize("meio", ["carro", "onibus", "a_pe", "bicicleta"])
def test_ferramenta_envia_o_transporte_escolhido(meio: str) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        assert valor == 20_000

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        resultado = ferramentas["comprar_mobilidade"](
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
            meio=meio,
        )

    assert resultado["status"] == "compra_confirmada"
    assert len(requisicoes) == 2
    assert all(request.url.params["meio"] == meio for request in requisicoes)
    assert chave.assinaturas == 1
    assert orcamento.estado()["gasto_confirmado_unidades"] == 20_000


def test_cache_distingue_transportes_e_reutiliza_mesmo_meio() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        assert valor == 20_000

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        ferramenta = ferramentas["comprar_mobilidade"]
        carro = ferramenta(
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
            meio="carro",
        )
        bicicleta = ferramenta(
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
            meio="bicicleta",
        )
        repetida = ferramenta(
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
            meio="bicicleta",
        )

    assert carro["reutilizado"] is False
    assert bicicleta["reutilizado"] is False
    assert repetida["reutilizado"] is True
    assert repetida["gasto_nesta_chamada_usdc"] == "0.00"
    assert chave.assinaturas == 2
    assert len(requisicoes) == 4
    assert orcamento.estado()["gasto_confirmado_unidades"] == 40_000


def test_transporte_invalido_nao_acessa_carteira() -> None:
    orcamento = Orcamento(50_000)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Transporte inválido não pode acessar a carteira.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Transporte inválido não pode ter pagamento.")

    with httpx.Client() as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)
        resultado = ferramentas["comprar_mobilidade"](
            "parque-ipanema",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
            meio="helicoptero",
        )

    assert resultado["status"] == "recusado"
    assert orcamento.estado()["disponivel_unidades"] == 50_000


def test_catalogos_gratuitos_nao_criam_assinador() -> None:
    orcamento = Orcamento(50_000)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Consulta gratuita não deve acessar a carteira.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Consulta gratuita não deve ter pagamento.")

    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/catalogo/atracoes":
            return httpx.Response(
                200,
                json={"atracoes": [{"id": "parque-ipanema"}]},
            )

        return httpx.Response(
            200,
            json={"ofertas": [{"id": "agenda", "preco_usdc": "0.01"}]},
        )

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)

        resultado = ferramentas["consultar_catalogos"]()

    assert resultado["atracoes"][0]["id"] == "parque-ipanema"
    assert resultado["gasto_nesta_chamada_usdc"] == "0.00"
    assert orcamento.estado()["disponivel_unidades"] == 50_000


def test_modelo_nao_recebe_argumentos_de_configuracao_do_pagamento() -> None:
    orcamento = Orcamento(50_000)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Este teste não realiza compras.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Este teste não realiza pagamentos.")

    with httpx.Client() as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)

        proibidos = {
            "teto",
            "orcamento",
            "preco",
            "chave",
            "destinatario",
            "rede",
        }

        for ferramenta in ferramentas.values():
            propriedades = ferramenta.tool_spec["inputSchema"]["json"].get("properties", {})

            assert proibidos.isdisjoint(propriedades)


def test_teto_zero_bloqueia_antes_de_criar_assinador() -> None:
    orcamento = Orcamento(0)

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("Teto zero não deve acessar a carteira.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("Teto zero não deve ter pagamento.")

    with httpx.Client() as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)

        resultado = ferramentas["comprar_bilheteria"]("2026-12-14")

    assert resultado["status"] == "bloqueado"
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0


@pytest.mark.parametrize(
    ("teto", "status_mobilidade", "assinaturas"),
    [
        (50_000, "compra_confirmada", 2),
        (30_000, "bloqueado", 1),
    ],
)
def test_ferramentas_compartilham_orcamento_da_tarefa(
    teto: int,
    status_mobilidade: str,
    assinaturas: int,
) -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(teto)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        pass

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)

        bilheteria = ferramentas["comprar_bilheteria"]("2026-12-14")
        mobilidade = ferramentas["comprar_mobilidade"](
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
        )

    assert bilheteria["status"] == "compra_confirmada"
    assert mobilidade["status"] == status_mobilidade
    assert chave.assinaturas == assinaturas
    assert orcamento.estado()["gasto_confirmado_unidades"] == teto


def test_consulta_repetida_reutiliza_dado_sem_comprar_novamente() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        pass

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(http, orcamento, criar_assinador, verificar)

        primeira = ferramentas["comprar_agenda"]("2026-12-14")
        segunda = ferramentas["comprar_agenda"]("2026-12-14")

    assert primeira["reutilizado"] is False
    assert segunda["reutilizado"] is True
    assert segunda["gasto_nesta_chamada_usdc"] == "0.00"
    assert primeira["orcamento"]["gasto_confirmado_usdc"] == "0.010000"
    assert segunda["orcamento"]["gasto_confirmado_usdc"] == "0.010000"
    assert chave.assinaturas == 1
    assert len(requisicoes) == 2
    assert orcamento.estado()["gasto_confirmado_unidades"] == 10_000


def test_agenda_apos_bilheteria_preserva_saldo_para_mobilidade() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(50_000)
    requisicoes: list[httpx.Request] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        pass

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(
            http,
            orcamento,
            criar_assinador,
            verificar,
        )

        bilheteria = ferramentas["comprar_bilheteria"]("2026-12-14")
        agenda = ferramentas["comprar_agenda"]("2026-12-14")

        assert agenda["status"] == "dados_ja_disponiveis"
        assert agenda["fonte"] == "bilheteria"
        assert agenda["dados_recebidos"] == bilheteria["dados_recebidos"]
        assert agenda["gasto_nesta_chamada_usdc"] == "0.00"
        assert orcamento.estado()["disponivel_unidades"] == 20_000

        mobilidade = ferramentas["comprar_mobilidade"](
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
        )

    assert mobilidade["status"] == "compra_confirmada"
    assert chave.assinaturas == 2
    assert len(requisicoes) == 4
    assert orcamento.estado()["gasto_confirmado_unidades"] == 50_000


def test_registra_bloqueio_da_mobilidade_antes_de_criar_assinador() -> None:
    chave = ChaveSimulada()
    orcamento = Orcamento(30_000)
    requisicoes: list[httpx.Request] = []
    criacoes: list[ServicoPago] = []
    bloqueios: list[dict[str, object]] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        criacoes.append(servico)

        return AssinadorKMS(
            chave,
            orcamento,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
            servico=servico,
        )

    def verificar(transacao: str, valor: int) -> None:
        pass

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        ferramentas = criar_ferramentas(
            http,
            orcamento,
            criar_assinador,
            verificar,
            bloqueios=bloqueios,
        )

        ferramentas["comprar_bilheteria"]("2026-12-14")

        resultado = ferramentas["comprar_mobilidade"](
            "parque-das-cachoeiras",
            "centro-cultural-usiminas",
            "2026-12-14T14:00:00-03:00",
        )

    assert resultado["status"] == "bloqueado"
    assert criacoes == [ServicoPago.BILHETERIA]
    assert chave.assinaturas == 1
    assert len(bloqueios) == 1
    assert bloqueios[0]["servico"] == "mobilidade"
    assert bloqueios[0]["valor_solicitado_unidades"] == 20_000
    assert bloqueios[0]["assinatura_solicitada"] is False


def test_orcamento_para_modelo_preserva_precisao_gasto_e_reserva() -> None:
    orcamento = Orcamento(40_001)
    confirmada = orcamento.reservar(10_000)
    orcamento.confirmar(confirmada)
    orcamento.reservar(20_000)
    estado_original = orcamento.estado()
    bloqueios: list[dict[str, object]] = []

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        raise AssertionError("O bloqueio não deve acessar o assinador.")

    def verificar(transacao: str, valor: int) -> None:
        raise AssertionError("O bloqueio não deve verificar transferência.")

    with httpx.Client(transport=transporte_simulado([])) as http:
        ferramentas = criar_ferramentas(
            http, orcamento, criar_assinador, verificar, bloqueios=bloqueios
        )
        estado = ferramentas["consultar_orcamento"]()
        bloqueio = ferramentas["comprar_bilheteria"]("2026-12-14")

    for campo, valor in {
        "teto_usdc": "0.040001",
        "gasto_confirmado_usdc": "0.010000",
        "reservado_usdc": "0.020000",
        "disponivel_usdc": "0.010001",
    }.items():
        assert estado[campo] == valor
        assert bloqueio["orcamento"][campo] == valor
    assert bloqueio["status"] == "recusado"
    assert "pagamento sem confirmação" in bloqueio["motivo"]
    assert orcamento.estado() == estado_original
    assert bloqueios == []
    for campo, valor_unidades in estado_original.items():
        assert estado[campo] == valor_unidades
