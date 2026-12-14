from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from buyer.orcamento.dynamodb import OrcamentoDynamoDB
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.orcamento.test_orcamento_dynamodb import tabela_local as tabela_local

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


def test_somente_uma_execucao_assume_a_tarefa(tabela_local: Table) -> None:
    primeiro = RepositorioTarefas(tabela_local)
    tarefa = primeiro.criar("usuario-a", "Consultar atrações", 50_000)

    execucao = primeiro.iniciar("usuario-a", tarefa)
    segundo = RepositorioTarefas(tabela_local)

    assert execucao is not None
    assert segundo.iniciar("usuario-a", tarefa) is None
    assert segundo.obter("usuario-a", tarefa)["execucao_id"] == execucao


def test_outro_usuario_nao_assume_tarefa(tabela_local: Table) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tarefa = repositorio.criar("usuario-a", "Consultar atrações", 50_000)

    assert repositorio.iniciar("usuario-b", tarefa) is None
    assert repositorio.obter("usuario-a", tarefa)["status"] == "pendente"


@pytest.mark.parametrize("status", ["concluida", "interrompida", "falhou"])
def test_finaliza_sem_liberar_reserva_pendente(
    tabela_local: Table,
    status: str,
) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tarefa = repositorio.criar("usuario-a", "Consultar atrações", 50_000)
    execucao = repositorio.iniciar("usuario-a", tarefa)
    assert execucao is not None

    orcamento = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    orcamento.reservar(30_000)

    resultado = {"resposta": "Resultado da demonstração", "medida": 1.5}

    assert repositorio.finalizar("usuario-a", tarefa, execucao, status, resultado)
    assert not repositorio.finalizar(
        "usuario-a", tarefa, execucao, status, {"resposta": "Sobrescrita"}
    )
    assert repositorio.iniciar("usuario-a", tarefa) is None

    recuperada = RepositorioTarefas(tabela_local).obter("usuario-a", tarefa)

    assert recuperada["status"] == status
    assert json.loads(recuperada["resultado_json"]) == resultado
    assert orcamento.estado()["reservado_unidades"] == 30_000
    assert orcamento.estado()["disponivel_unidades"] == 20_000


def test_execucao_diferente_nao_pode_finalizar(tabela_local: Table) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tarefa = repositorio.criar("usuario-a", "Consultar atrações", 50_000)
    repositorio.iniciar("usuario-a", tarefa)

    assert not repositorio.finalizar("usuario-a", tarefa, "outra-execucao", "concluida", {})
    assert repositorio.obter("usuario-a", tarefa)["status"] == "em_execucao"
