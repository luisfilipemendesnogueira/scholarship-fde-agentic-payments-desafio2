from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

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


def test_cria_chat_e_tarefa_com_referencia_atomica_e_orcamento_validado(
    tabela_local: Table,
) -> None:
    repo = RepositorioTarefas(tabela_local)
    fila: list[tuple[str, str]] = []
    handler = criar_handler(repo, lambda u, t: fila.append((u, t)))
    criado = handler(evento("POST /buyer/conversas", dados={"titulo": "Viagem"}), None)
    assert criado["statusCode"] == 201
    chat = json.loads(criado["body"])["conversa_id"]
    chave = str(uuid4())
    e = evento(
        "POST /buyer/tarefas",
        dados={
            "pedido": "Contexto e pedido",
            "teto": "1.025001",
            "conversa_id": chat,
            "pergunta": "Qual sessão?",
            "requisicao_id": chave,
        },
    )
    r = handler(e, None)
    assert r["statusCode"] == 202
    tarefa = json.loads(r["body"])["tarefa_id"]
    assert fila == [("usuario-a", tarefa)]
    assert repo.obter("usuario-a", tarefa)["teto_unidades"] == 1025001
    assert repo.conversas.mensagens("usuario-a", chat)[0][0]["key"] == chave
    e["body"] = json.dumps(
        {
            "pedido": "Pedido",
            "teto": "0.0000001",
            "conversa_id": chat,
            "pergunta": "Qual sessão?",
            "requisicao_id": str(uuid4()),
        }
    )
    assert handler(e, None)["statusCode"] == 400
    assert len(fila) == 1


@pytest.mark.parametrize(
    "rota",
    [
        "GET /buyer/conversas",
        "POST /buyer/conversas",
        "DELETE /buyer/conversas/{conversa_id}",
        "GET /buyer/conversas/{conversa_id}",
        "POST /buyer/conversas/{conversa_id}/mensagens",
    ],
)
def test_rotas_de_historico_exigem_autenticacao(tabela_local: Table, rota: str) -> None:
    handler = criar_handler(RepositorioTarefas(tabela_local), lambda *_: None)
    assert handler({"routeKey": rota}, None)["statusCode"] == 401
    assert tabela_local.scan()["Count"] == 0


def test_nao_associa_tarefa_de_outro_usuario(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    tarefa = repo.criar("usuario-a", "Pedido privado", 0)
    chat = repo.conversas.criar("usuario-b")
    handler = criar_handler(repo, lambda *_: None)
    e = evento(
        "POST /buyer/conversas/{conversa_id}/mensagens",
        usuario="usuario-b",
        dados={"tarefa_id": tarefa},
    )
    e["pathParameters"] = {"conversa_id": chat["conversa_id"]}
    assert handler(e, None)["statusCode"] == 404
    assert repo.conversas.mensagens("usuario-b", chat["conversa_id"])[0] == []
