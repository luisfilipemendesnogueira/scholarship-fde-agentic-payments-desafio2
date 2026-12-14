"""Integração local com DynamoDB emulado, sem recursos ou credenciais reais."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

import boto3
import httpx
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from moto import mock_aws

from buyer.orcamento.dynamodb import ConflitoDeOrcamento, OrcamentoDynamoDB
from buyer.pagamentos.servicos import ServicoPago
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.pagamentos.test_assinaturas_por_tarefa import solicitar_assinatura
from buyer.tests.pagamentos.test_compras_por_tarefa import executar_compra, transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


@pytest.fixture
def tabela_local() -> Iterator[Table]:
    with mock_aws():
        recurso = boto3.resource(
            "dynamodb",
            region_name="us-east-1",
            aws_access_key_id="teste",
            aws_secret_access_key="teste",
        )
        yield recurso.create_table(
            TableName="tarefas-teste",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )


def novo(tabela: Table, teto: int = 50_000) -> tuple[str, OrcamentoDynamoDB]:
    tarefa = RepositorioTarefas(tabela).criar("usuario-a", "Consultar atrações", teto)
    return tarefa, OrcamentoDynamoDB(tabela, "usuario-a", tarefa)


def test_recupera_reservas_e_gastos_em_outra_instancia(tabela_local: Table) -> None:
    tarefa, primeiro = novo(tabela_local)
    reserva = primeiro.reservar(30_000)
    segundo = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    assert segundo.estado()["reservado_unidades"] == 30_000
    segundo.confirmar(reserva)
    terceiro = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    terceiro.confirmar(reserva)
    assert terceiro.estado() == {
        "teto_unidades": 50_000,
        "gasto_confirmado_unidades": 30_000,
        "reservado_unidades": 0,
        "disponivel_unidades": 20_000,
    }


@pytest.mark.parametrize("teto", [0, 9_999])
def test_teto_bloqueia_antes_da_assinatura(tabela_local: Table, teto: int) -> None:
    _, orcamento = novo(tabela_local, teto)
    chave = ChaveSimulada()
    with pytest.raises(ValueError, match="Teto insuficiente"):
        solicitar_assinatura(chave, orcamento, ServicoPago.AGENDA, "10000")
    assert chave.assinaturas == 0
    assert orcamento.estado()["reservado_unidades"] == 0


@pytest.mark.parametrize("valor", [0, -1, True, 0.01])
def test_reserva_invalida_nao_altera_saldo(tabela_local: Table, valor: Any) -> None:
    _, orcamento = novo(tabela_local)
    with pytest.raises(ValueError, match="inteiro positivo"):
        orcamento.reservar(valor)
    assert orcamento.estado()["disponivel_unidades"] == 50_000


def test_reserva_desconhecida_nao_altera_saldo(tabela_local: Table) -> None:
    _, orcamento = novo(tabela_local)
    with pytest.raises(ValueError, match="Reserva não encontrada"):
        orcamento.confirmar("desconhecida")
    assert orcamento.estado()["gasto_confirmado_unidades"] == 0


def test_usuario_diferente_nao_acessa_orcamento(tabela_local: Table) -> None:
    tarefa, _ = novo(tabela_local)
    intruso = OrcamentoDynamoDB(tabela_local, "usuario-b", tarefa)
    with pytest.raises(ValueError, match="Tarefa não encontrada"):
        intruso.reservar(10_000)
    with pytest.raises(ValueError, match="Tarefa não encontrada"):
        intruso.estado()


def test_tarefas_do_mesmo_usuario_tem_tetos_independentes(tabela_local: Table) -> None:
    _, primeiro = novo(tabela_local, 30_000)
    _, segundo = novo(tabela_local, 30_000)
    primeiro.reservar(30_000)
    assert segundo.estado()["disponivel_unidades"] == 30_000


@pytest.mark.parametrize("valor_concorrente", [20_000, 30_000])
def test_reserva_concorrente_entre_leitura_e_escrita_respeita_teto(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
    valor_concorrente: int,
) -> None:
    tarefa, primeiro = novo(tabela_local)
    concorrente = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    salvar_original = tabela_local.update_item
    intercalou = False

    def intercalar(**kwargs: Any) -> Any:
        nonlocal intercalou
        if not intercalou:
            intercalou = True
            # A segunda instância escreve depois da leitura da primeira.
            concorrente.reservar(valor_concorrente)
        return salvar_original(**kwargs)

    monkeypatch.setattr(tabela_local, "update_item", intercalar)
    if valor_concorrente == 30_000:
        with pytest.raises(ValueError, match="Teto insuficiente"):
            primeiro.reservar(30_000)
        assert primeiro.estado()["reservado_unidades"] == 30_000
    else:
        primeiro.reservar(30_000)
        assert primeiro.estado()["reservado_unidades"] == 50_000
    assert intercalou
    assert primeiro.estado()["disponivel_unidades"] >= 0


def test_confirmacoes_concorrentes_nao_duplicam_gasto(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tarefa, primeiro = novo(tabela_local)
    reserva = primeiro.reservar(30_000)
    concorrente = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    salvar_original = tabela_local.update_item
    intercalou = False

    def intercalar(**kwargs: Any) -> Any:
        nonlocal intercalou
        if not intercalou:
            intercalou = True
            concorrente.confirmar(reserva)
        return salvar_original(**kwargs)

    monkeypatch.setattr(tabela_local, "update_item", intercalar)
    primeiro.confirmar(reserva)
    assert primeiro.estado()["gasto_confirmado_unidades"] == 30_000
    assert primeiro.estado()["reservado_unidades"] == 0


def test_conflito_persistente_interrompe_antes_da_assinatura(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, orcamento = novo(tabela_local)
    tentativas = 0

    def conflitar(**kwargs: Any) -> Any:
        nonlocal tentativas
        tentativas += 1
        raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "UpdateItem")

    monkeypatch.setattr(tabela_local, "update_item", conflitar)
    chave = ChaveSimulada()
    with pytest.raises(ConflitoDeOrcamento):
        solicitar_assinatura(chave, orcamento, ServicoPago.AGENDA, "10000")
    assert tentativas == 8
    assert chave.assinaturas == 0


def test_erro_de_permissao_nao_e_repetido_nem_vira_falta_de_saldo(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, orcamento = novo(tabela_local)
    tentativas = 0

    def negar(**kwargs: Any) -> Any:
        nonlocal tentativas
        tentativas += 1
        raise ClientError({"Error": {"Code": "AccessDeniedException"}}, "UpdateItem")

    monkeypatch.setattr(tabela_local, "update_item", negar)
    with pytest.raises(ClientError, match="AccessDeniedException"):
        orcamento.reservar(10_000)
    assert tentativas == 1


def test_resposta_perdida_mantem_reserva_e_bloqueia_nova_compra(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tarefa, primeiro = novo(tabela_local, 30_000)
    salvar_original = tabela_local.update_item

    def salvar_sem_resposta(**kwargs: Any) -> Any:
        salvar_original(**kwargs)
        raise EndpointConnectionError(endpoint_url="https://dynamodb.invalid")

    with monkeypatch.context() as contexto:
        contexto.setattr(tabela_local, "update_item", salvar_sem_resposta)
        with pytest.raises(EndpointConnectionError):
            primeiro.reservar(30_000)

    segundo = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    assert segundo.estado()["reservado_unidades"] == 30_000
    with pytest.raises(ValueError, match="Teto insuficiente"):
        segundo.reservar(10_000)


def test_confirmacao_pode_ser_repetida_apos_perda_da_resposta(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tarefa, primeiro = novo(tabela_local)
    reserva = primeiro.reservar(30_000)
    salvar_original = tabela_local.update_item

    def salvar_sem_resposta(**kwargs: Any) -> Any:
        salvar_original(**kwargs)
        raise EndpointConnectionError(endpoint_url="https://dynamodb.invalid")

    with monkeypatch.context() as contexto:
        contexto.setattr(tabela_local, "update_item", salvar_sem_resposta)
        with pytest.raises(EndpointConnectionError):
            primeiro.confirmar(reserva)

    segundo = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    segundo.confirmar(reserva)
    assert segundo.estado()["gasto_confirmado_unidades"] == 30_000
    assert segundo.estado()["reservado_unidades"] == 0


def test_estado_corrompido_bloqueia_antes_da_assinatura(tabela_local: Table) -> None:
    tarefa, orcamento = novo(tabela_local)
    tabela_local.update_item(
        Key=RepositorioTarefas.chave("usuario-a", tarefa),
        UpdateExpression="SET disponivel_unidades = :valor",
        ExpressionAttributeValues={":valor": 100_000},
    )
    chave = ChaveSimulada()
    with pytest.raises(ValueError, match="Estado persistido"):
        solicitar_assinatura(chave, orcamento, ServicoPago.AGENDA, "10000")
    assert chave.assinaturas == 0


@pytest.mark.parametrize("servico", list(ServicoPago))
def test_compra_http_usa_orcamento_persistente(tabela_local: Table, servico: ServicoPago) -> None:
    tarefa, orcamento = novo(tabela_local)
    chave = ChaveSimulada()
    requisicoes: list[httpx.Request] = []
    verificacoes: list[int] = []

    def verificar(transacao: str, valor: int) -> None:
        verificacoes.append(valor)

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        resultado = executar_compra(http, chave, orcamento, servico, verificar)
    recuperado = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    assert resultado["status"] == "compra_confirmada"
    assert recuperado.estado()["gasto_confirmado_unidades"] == servico.preco_unidades
    assert recuperado.estado()["reservado_unidades"] == 0
    assert verificacoes == [servico.preco_unidades]
    assert chave.assinaturas == 1


def test_transferencia_nao_comprovada_mantem_reserva_apos_recriar_objeto(
    tabela_local: Table,
) -> None:
    tarefa, orcamento = novo(tabela_local, 30_000)
    chave = ChaveSimulada()

    def verificar(transacao: str, valor: int) -> None:
        raise ValueError("Transferência não comprovada.")

    with httpx.Client(transport=transporte_simulado([])) as http:
        with pytest.raises(ValueError, match="Transferência não comprovada"):
            executar_compra(http, chave, orcamento, ServicoPago.BILHETERIA, verificar)
    recuperado = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    assert recuperado.estado()["gasto_confirmado_unidades"] == 0
    assert recuperado.estado()["reservado_unidades"] == 30_000
    with pytest.raises(ValueError, match="Teto insuficiente"):
        solicitar_assinatura(chave, recuperado, ServicoPago.AGENDA, "10000")
    assert chave.assinaturas == 1


@pytest.mark.parametrize("teto", [30_000, 50_000])
def test_compras_compartilham_teto_apos_recriar_orcamento(tabela_local: Table, teto: int) -> None:
    tarefa, primeiro = novo(tabela_local, teto)
    chave = ChaveSimulada()
    requisicoes: list[httpx.Request] = []

    def verificar(transacao: str, valor: int) -> None:
        pass

    with httpx.Client(transport=transporte_simulado(requisicoes)) as http:
        executar_compra(http, chave, primeiro, ServicoPago.BILHETERIA, verificar)
        segundo = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
        if teto == 30_000:
            with pytest.raises(ValueError, match="Teto insuficiente"):
                executar_compra(http, chave, segundo, ServicoPago.MOBILIDADE, verificar)
        else:
            executar_compra(http, chave, segundo, ServicoPago.MOBILIDADE, verificar)

    assert segundo.estado()["gasto_confirmado_unidades"] == teto
    assert segundo.estado()["disponivel_unidades"] == 0
    assert chave.assinaturas == (1 if teto == 30_000 else 2)
    assert len(requisicoes) == chave.assinaturas * 2
