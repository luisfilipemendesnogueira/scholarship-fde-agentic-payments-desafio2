from __future__ import annotations

import json
from collections.abc import Iterator
from typing import TYPE_CHECKING

import boto3
import httpx
import pytest
from botocore.exceptions import EndpointConnectionError

from buyer import lambda_tarefas
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.orcamento.test_orcamento_dynamodb import tabela_local as tabela_local
from buyer.tests.tarefas.test_api_tarefas import evento

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table
    from mypy_boto3_sqs import SQSClient


@pytest.fixture(autouse=True)
def configurar_teste(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    limpar = lambda_tarefas.preparar_handler.cache_clear
    limpar()
    monkeypatch.setenv("COGNITO_CLIENT_ID", "cliente-teste")
    monkeypatch.setenv("COGNITO_ISSUER", "https://emissor.example")
    for nome in ("TABELA_TAREFAS_NOME", "FILA_TAREFAS_URL", "AWS_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "teste")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "teste")
    yield
    limpar()


def conectar_fila(tabela: Table, monkeypatch: pytest.MonkeyPatch) -> tuple[SQSClient, str]:
    fila = boto3.client("sqs", region_name="us-east-1")
    url = fila.create_queue(QueueName="tarefas-teste")["QueueUrl"]
    monkeypatch.setenv("TABELA_TAREFAS_NOME", tabela.name)
    monkeypatch.setenv("FILA_TAREFAS_URL", url)
    return fila, url


def nao_preparar(nome_tabela: str, url_fila: str) -> None:
    raise AssertionError("Não deveria preparar clientes AWS.")


def test_sem_sessao_nao_prepara_clientes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lambda_tarefas, "preparar_handler", nao_preparar)
    assert lambda_tarefas.handler({"routeKey": "POST /buyer/tarefas"}, None)["statusCode"] == 401


def test_carteira_sem_token_nao_consulta_rpc(monkeypatch: pytest.MonkeyPatch) -> None:
    def consultar() -> dict[str, object]:
        raise AssertionError("Sem autenticação não deve consultar saldo.")

    monkeypatch.setattr(lambda_tarefas, "consultar_saldo", consultar)
    assert lambda_tarefas.handler({"routeKey": "GET /buyer/carteira"}, None)["statusCode"] == 401


def test_carteira_autenticada_nao_cria_clientes_de_tarefa(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lambda_tarefas, "preparar_handler", nao_preparar)
    monkeypatch.setattr(lambda_tarefas, "consultar_saldo", lambda: {"saldo_unidades": "0"})
    resposta = lambda_tarefas.handler(evento("GET /buyer/carteira"), None)
    assert resposta["statusCode"] == 200
    assert json.loads(resposta["body"]) == {"saldo_unidades": "0"}
    assert resposta["headers"]["Cache-Control"] == "no-store"


def test_falha_rpc_nao_expoe_detalhes_ou_saldo_inventado(monkeypatch: pytest.MonkeyPatch) -> None:
    def consultar() -> dict[str, object]:
        raise httpx.ConnectError("detalhe interno de conexão")

    monkeypatch.setattr(lambda_tarefas, "consultar_saldo", consultar)
    resposta = lambda_tarefas.handler(evento("GET /buyer/carteira"), None)
    assert resposta["statusCode"] == 503
    assert "saldo_unidades" not in resposta["body"]
    assert "interno" not in resposta["body"]


@pytest.mark.parametrize(("tabela", "fila"), [("", "https://fila.example"), ("tarefas", "")])
def test_configuracao_ausente_nao_prepara_clientes(
    monkeypatch: pytest.MonkeyPatch,
    tabela: str,
    fila: str,
) -> None:
    monkeypatch.setenv("TABELA_TAREFAS_NOME", tabela)
    monkeypatch.setenv("FILA_TAREFAS_URL", fila)
    monkeypatch.setattr(lambda_tarefas, "preparar_handler", nao_preparar)
    assert lambda_tarefas.handler(evento("POST /buyer/tarefas"), None)["statusCode"] == 503


def test_cria_tarefa_e_envia_somente_identificadores(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fila, url = conectar_fila(tabela_local, monkeypatch)
    resposta = lambda_tarefas.handler(
        evento("POST /buyer/tarefas", dados={"pedido": "Consultar atrações", "teto": "0.05"}),
        None,
    )
    assert resposta["statusCode"] == 202
    tarefa_id = json.loads(resposta["body"])["tarefa_id"]
    mensagens = fila.receive_message(QueueUrl=url, MaxNumberOfMessages=1)["Messages"]
    assert len(mensagens) == 1
    assert json.loads(mensagens[0]["Body"]) == {"usuario_id": "usuario-a", "tarefa_id": tarefa_id}
    tarefa = RepositorioTarefas(tabela_local).obter("usuario-a", tarefa_id)
    assert tarefa["pedido"] == "Consultar atrações"
    assert tarefa["teto_unidades"] == 50_000


def test_cache_nao_compartilha_identidade_entre_usuarios(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conectar_fila(tabela_local, monkeypatch)
    resposta = lambda_tarefas.handler(
        evento("POST /buyer/tarefas", dados={"pedido": "Consultar atrações", "teto": "0"}),
        None,
    )
    tarefa_id = json.loads(resposta["body"])["tarefa_id"]
    alheia = lambda_tarefas.handler(
        evento("GET /buyer/tarefas/{tarefa_id}", usuario="usuario-b", tarefa_id=tarefa_id),
        None,
    )
    propria = lambda_tarefas.handler(
        evento("GET /buyer/tarefas/{tarefa_id}", tarefa_id=tarefa_id),
        None,
    )
    assert alheia["statusCode"] == 404
    assert propria["statusCode"] == 200
    assert json.loads(propria["body"])["orcamento"]["teto_unidades"] == 0


def test_fila_indisponivel_preserva_tarefa(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fila, url = conectar_fila(tabela_local, monkeypatch)
    fila.delete_queue(QueueUrl=url)
    resposta = lambda_tarefas.handler(
        evento("POST /buyer/tarefas", dados={"pedido": "Consultar atrações", "teto": "0.05"}),
        None,
    )
    assert resposta["statusCode"] == 503
    tarefa = RepositorioTarefas(tabela_local).obter(
        "usuario-a",
        json.loads(resposta["body"])["tarefa_id"],
    )
    assert tarefa["status"] == "pendente"
    assert tarefa["gasto_confirmado_unidades"] == 0


def test_erro_de_preparacao_nao_expoe_detalhes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TABELA_TAREFAS_NOME", "tarefas")
    monkeypatch.setenv("FILA_TAREFAS_URL", "https://fila.example")

    def falhar(nome_tabela: str, url_fila: str) -> None:
        raise EndpointConnectionError(endpoint_url="https://interno.example")

    monkeypatch.setattr(lambda_tarefas, "preparar_handler", falhar)
    resposta = lambda_tarefas.handler(evento("POST /buyer/tarefas"), None)
    assert resposta["statusCode"] == 503
    assert "interno.example" not in resposta["body"]
