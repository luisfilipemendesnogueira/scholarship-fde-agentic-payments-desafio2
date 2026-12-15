from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from buyer.orcamento.dynamodb import OrcamentoDynamoDB
from buyer.tarefas.api import criar_handler
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.orcamento.test_orcamento_dynamodb import tabela_local as tabela_local
from buyer.tests.tarefas.test_api_tarefas import evento

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


@pytest.fixture(autouse=True)
def configurar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COGNITO_CLIENT_ID", "cliente-teste")
    monkeypatch.setenv("COGNITO_ISSUER", "https://emissor.example")


def test_conversa_guarda_pergunta_e_resultado_sem_criar_outra_compra(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    chat = repo.conversas.criar("usuario-a")
    req = str(uuid4())
    tarefa = repo.criar(
        "usuario-a",
        "Contexto e pergunta atual",
        50000,
        conversa_id=chat["conversa_id"],
        pergunta="Qual sessão?",
        requisicao_id=req,
    )
    execucao = repo.iniciar("usuario-a", tarefa)
    assert execucao is not None
    repo.finalizar("usuario-a", tarefa, execucao, "concluida", {"resposta": "Sessão das 16h30."})
    enfileiradas: list[tuple[str, str]] = []
    handler = criar_handler(repo, lambda usuario, tarefa: enfileiradas.append((usuario, tarefa)))
    e = evento("GET /buyer/conversas/{conversa_id}")
    e["pathParameters"] = {"conversa_id": chat["conversa_id"]}
    r = handler(e, None)
    assert r["statusCode"] == 200
    dados = json.loads(r["body"])
    assert dados["mensagens"][0]["key"] == req
    assert dados["mensagens"][0]["question"] == "Qual sessão?"
    assert dados["mensagens"][0]["task"]["resultado"]["resposta"] == "Sessão das 16h30."
    assert dados["conversa"]["titulo"] == "Qual sessão?"
    assert enfileiradas == []


def test_excluir_chat_apaga_mensagens_mas_preserva_reservas_e_tarefa(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    chat = repo.conversas.criar("usuario-a")
    tarefa = repo.criar(
        "usuario-a", "Pedido", 50000, conversa_id=chat["conversa_id"], pergunta="Pedido"
    )
    orcamento = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    orcamento.reservar(30000)
    repo.conversas.excluir("usuario-a", chat["conversa_id"])
    assert repo.conversas.listar("usuario-a") == []
    assert repo.conversas.mensagens("usuario-a", chat["conversa_id"])[0] == []
    assert repo.obter("usuario-a", tarefa)["reservado_unidades"] == 30000
    assert repo.obter("usuario-a", tarefa)["pedido"] == "Pedido"


@pytest.mark.parametrize("acao", ["GET", "DELETE"])
def test_outro_usuario_nao_le_nem_exclui_chat(tabela_local: Table, acao: str) -> None:
    repo = RepositorioTarefas(tabela_local)
    chat = repo.conversas.criar("usuario-a")
    e = evento(f"{acao} /buyer/conversas/{{conversa_id}}", usuario="usuario-b")
    e["pathParameters"] = {"conversa_id": chat["conversa_id"]}
    handler = criar_handler(repo, lambda *_: None)
    assert handler(e, None)["statusCode"] == 404
    assert repo.conversas.listar("usuario-b") == []
    assert repo.conversas.obter("usuario-a", chat["conversa_id"])


def test_chat_inexistente_ou_excluindo_nao_cria_tarefa(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    with pytest.raises(ValueError, match="Conversa"):
        repo.criar("usuario-a", "Pedido", 50000, conversa_id=str(uuid4()), pergunta="Pedido")
    assert tabela_local.scan()["Count"] == 0
    chat = repo.conversas.criar("usuario-a")
    tabela_local.update_item(
        Key=repo.conversas.chave("usuario-a", chat["conversa_id"]),
        UpdateExpression="SET excluida = :sim",
        ExpressionAttributeValues={":sim": True},
    )
    with pytest.raises(ValueError):
        repo.criar("usuario-a", "Pedido", 50000, conversa_id=chat["conversa_id"], pergunta="Pedido")
    assert tabela_local.scan()["Count"] == 1


def test_paginas_de_historico_nao_repetem_ou_perdem_mensagens(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    chat = repo.conversas.criar("usuario-a")
    for i in range(23):
        repo.criar(
            "usuario-a",
            f"Pergunta {i}",
            0,
            conversa_id=chat["conversa_id"],
            pergunta=f"Pergunta {i}",
        )
    primeira, cursor = repo.conversas.mensagens("usuario-a", chat["conversa_id"])
    segunda, fim = repo.conversas.mensagens("usuario-a", chat["conversa_id"], cursor)
    assert len(primeira) == 20
    assert len(segunda) == 3
    assert fim == ""
    assert len({m["tarefa_id"] for m in primeira + segunda}) == 23
    repo.conversas.excluir("usuario-a", chat["conversa_id"])
    assert tabela_local.scan()["Count"] == 23  # Somente as tarefas financeiras permanecem.


def test_historico_nao_aceita_resultado_forjado_e_associacao_nao_enfileira(
    tabela_local: Table,
) -> None:
    repo = RepositorioTarefas(tabela_local)
    chat = repo.conversas.criar("usuario-a")
    tarefa = repo.criar("usuario-a", "Pedido já existente", 0)
    enfileiradas: list[tuple[str, str]] = []
    handler = criar_handler(repo, lambda u, t: enfileiradas.append((u, t)))
    e = evento("POST /buyer/conversas/{conversa_id}/mensagens", dados={"tarefa_id": tarefa})
    e["pathParameters"] = {"conversa_id": chat["conversa_id"]}
    assert handler(e, None)["statusCode"] == 200
    assert handler(e, None)["statusCode"] == 200
    assert len(repo.conversas.mensagens("usuario-a", chat["conversa_id"])[0]) == 1
    assert not enfileiradas
    e["body"] = json.dumps({"tarefa_id": tarefa, "resultado": {"gasto": 0}})
    assert handler(e, None)["statusCode"] == 404
