"""Testes locais do armazenamento de tarefas."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any
from uuid import UUID

import boto3
import pytest
from botocore.stub import ANY, Stubber

from buyer.tarefas.repositorio import RepositorioTarefas

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


@pytest.fixture
def tabela_simulada() -> Iterator[tuple[Table, Stubber]]:
    dynamodb = boto3.resource(
        "dynamodb",
        region_name="us-east-1",
        aws_access_key_id="teste",
        aws_secret_access_key="teste",
    )
    tabela = dynamodb.Table("tarefas-teste")

    with Stubber(tabela.meta.client) as stub:
        yield tabela, stub
        stub.assert_no_pending_responses()


@pytest.mark.parametrize("teto", [0, 50_000])
def test_cria_tarefa_com_orcamento_inicial(
    tabela_simulada: tuple[Table, Stubber],
    monkeypatch: pytest.MonkeyPatch,
    teto: int,
) -> None:
    tabela, stub = tabela_simulada
    identificador = UUID("11111111-1111-4111-8111-111111111111")
    monkeypatch.setattr("buyer.tarefas.repositorio.uuid4", lambda: identificador)

    stub.add_response(
        "put_item",
        {},
        {
            "TableName": "tarefas-teste",
            "ConditionExpression": "attribute_not_exists(pk)",
            "Item": {
                "pk": "USUARIO#usuario-a",
                "sk": f"TAREFA#{identificador}",
                "usuario_id": "usuario-a",
                "tarefa_id": str(identificador),
                "pedido": "Consultar atrações",
                "status": "pendente",
                "criada_em": ANY,
                "atualizada_em": ANY,
                "teto_unidades": teto,
                "gasto_confirmado_unidades": 0,
                "reservado_unidades": 0,
                "disponivel_unidades": teto,
                "reservas": {},
                "confirmadas": {},
                "comprovantes": {},
                "versao": 0,
            },
        },
    )

    repositorio = RepositorioTarefas(tabela)
    resultado = repositorio.criar("usuario-a", "  Consultar atrações  ", teto)

    assert resultado == str(identificador)


def test_consulta_tarefa_com_leitura_consistente(
    tabela_simulada: tuple[Table, Stubber],
) -> None:
    tabela, stub = tabela_simulada
    stub.add_response(
        "get_item",
        {
            "Item": {
                "usuario_id": {"S": "usuario-a"},
                "tarefa_id": {"S": "tarefa-1"},
                "status": {"S": "pendente"},
                "teto_unidades": {"N": "50000"},
            }
        },
        {
            "TableName": "tarefas-teste",
            "Key": {
                "pk": "USUARIO#usuario-a",
                "sk": "TAREFA#tarefa-1",
            },
            "ConsistentRead": True,
        },
    )

    tarefa = RepositorioTarefas(tabela).obter("usuario-a", "tarefa-1")

    assert tarefa["usuario_id"] == "usuario-a"
    assert tarefa["tarefa_id"] == "tarefa-1"
    assert tarefa["teto_unidades"] == 50_000


def test_consulta_de_outro_usuario_nao_busca_chave_do_dono(
    tabela_simulada: tuple[Table, Stubber],
) -> None:
    tabela, stub = tabela_simulada
    stub.add_response(
        "get_item",
        {},
        {
            "TableName": "tarefas-teste",
            "Key": {
                "pk": "USUARIO#usuario-b",
                "sk": "TAREFA#tarefa-do-usuario-a",
            },
            "ConsistentRead": True,
        },
    )

    with pytest.raises(ValueError, match="Tarefa não encontrada"):
        RepositorioTarefas(tabela).obter("usuario-b", "tarefa-do-usuario-a")


@pytest.mark.parametrize(
    ("usuario", "pedido", "teto"),
    [
        ("", "Consultar atrações", 50_000),
        ("   ", "Consultar atrações", 50_000),
        ("usuario-a", "", 50_000),
        ("usuario-a", "   ", 50_000),
        ("usuario-a", "x" * 8_001, 50_000),
        ("usuario-a", "Consultar atrações", -1),
        ("usuario-a", "Consultar atrações", True),
        ("usuario-a", "Consultar atrações", 0.05),
    ],
)
def test_entrada_invalida_nao_envia_escrita(
    tabela_simulada: tuple[Table, Stubber],
    usuario: str,
    pedido: str,
    teto: Any,
) -> None:
    tabela, _ = tabela_simulada

    # Nenhuma resposta foi configurada: uma chamada ao SDK falharia no teste.
    with pytest.raises(ValueError):
        RepositorioTarefas(tabela).criar(usuario, pedido, teto)
