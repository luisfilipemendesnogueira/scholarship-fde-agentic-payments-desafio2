from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest
from botocore.exceptions import ClientError

from buyer.orcamento.dynamodb import OrcamentoDynamoDB
from buyer.tarefas.api import criar_handler
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.orcamento.test_orcamento_dynamodb import tabela_local as tabela_local

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


@pytest.fixture(autouse=True)
def configurar_autenticacao(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COGNITO_CLIENT_ID", "cliente-teste")
    monkeypatch.setenv("COGNITO_ISSUER", "https://emissor.example")


def evento(
    rota: str,
    usuario: str = "usuario-a",
    dados: dict[str, Any] | None = None,
    tarefa_id: str | None = None,
) -> dict[str, Any]:
    return {
        "routeKey": rota,
        "body": json.dumps(dados) if dados is not None else None,
        "isBase64Encoded": False,
        "pathParameters": {"tarefa_id": tarefa_id},
        "requestContext": {
            "authorizer": {
                "jwt": {
                    "claims": {
                        "token_use": "access",
                        "client_id": "cliente-teste",
                        "iss": "https://emissor.example",
                        "sub": usuario,
                    }
                }
            }
        },
    }


@pytest.mark.parametrize(
    ("teto", "unidades"),
    [
        ("0", 0),
        ("0.03", 30_000),
        ("0.05", 50_000),
        ("0.050001", 50_001),
        ("1", 1_000_000),
        ("1234567.123456", 1_234_567_123_456),
        ("9007199254.740991", 9_007_199_254_740_991),
    ],
)
def test_cria_tarefa_e_enfileira_identificadores(
    tabela_local: Table,
    teto: str,
    unidades: int,
) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    mensagens: list[tuple[str, str]] = []

    def enfileirar(usuario: str, tarefa: str) -> None:
        mensagens.append((usuario, tarefa))

    handler = criar_handler(repositorio, enfileirar)
    resposta = handler(
        evento(
            "POST /buyer/tarefas",
            dados={"pedido": "Consultar atrações", "teto": teto},
        ),
        None,
    )

    assert resposta["statusCode"] == 202
    tarefa_id = json.loads(resposta["body"])["tarefa_id"]
    tarefa = repositorio.obter("usuario-a", tarefa_id)

    assert mensagens == [("usuario-a", tarefa_id)]
    assert tarefa["status"] == "pendente"
    assert tarefa["teto_unidades"] == unidades
    assert tarefa["disponivel_unidades"] == unidades
    assert tarefa["gasto_confirmado_unidades"] == 0
    assert resposta["headers"]["Cache-Control"] == "no-store"


def test_sem_autenticacao_nao_cria_nem_enfileira(tabela_local: Table) -> None:
    def enfileirar(usuario: str, tarefa: str) -> None:
        raise AssertionError("Não deve enviar à fila.")

    handler = criar_handler(RepositorioTarefas(tabela_local), enfileirar)

    resposta = handler(
        {
            "routeKey": "POST /buyer/tarefas",
            "body": json.dumps({"pedido": "Consultar atrações", "teto": "0.05"}),
        },
        None,
    )

    assert resposta["statusCode"] == 401
    assert tabela_local.scan()["Count"] == 0


@pytest.mark.parametrize(
    ("pedido", "teto"),
    [
        ("Consultar atrações", "-0.01"),
        ("Consultar atrações", "9007199254.740992"),
        ("Consultar atrações", "9" * 100),
        ("Consultar atrações", "NaN"),
        ("Consultar atrações", "0.0000001"),
        ("Consultar atrações", "1e-2"),
        ("Consultar atrações", 0.01),
        ("Consultar atrações", True),
        ("   ", "0.05"),
        ("x" * 8_001, "0.05"),
    ],
)
def test_pedido_invalido_nao_cria_nem_enfileira(
    tabela_local: Table,
    pedido: str,
    teto: Any,
) -> None:
    def enfileirar(usuario: str, tarefa: str) -> None:
        raise AssertionError("Não deve enviar à fila.")

    handler = criar_handler(RepositorioTarefas(tabela_local), enfileirar)

    resposta = handler(
        evento(
            "POST /buyer/tarefas",
            dados={"pedido": pedido, "teto": teto},
        ),
        None,
    )

    assert resposta["statusCode"] == 400
    assert tabela_local.scan()["Count"] == 0


def test_corpo_nao_pode_escolher_usuario(tabela_local: Table) -> None:
    def enfileirar(usuario: str, tarefa: str) -> None:
        raise AssertionError("Não deve enviar à fila.")

    handler = criar_handler(RepositorioTarefas(tabela_local), enfileirar)

    resposta = handler(
        evento(
            "POST /buyer/tarefas",
            dados={
                "pedido": "Consultar atrações",
                "teto": "0.05",
                "usuario_id": "usuario-b",
            },
        ),
        None,
    )

    assert resposta["statusCode"] == 400
    assert tabela_local.scan()["Count"] == 0


def test_consulta_permite_somente_o_dono(tabela_local: Table) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tarefa = repositorio.criar("usuario-a", "Consultar atrações", 50_000)

    def enfileirar(usuario: str, tarefa: str) -> None:
        raise AssertionError("Consulta não deve enviar à fila.")

    handler = criar_handler(repositorio, enfileirar)

    propria = handler(
        evento("GET /buyer/tarefas/{tarefa_id}", tarefa_id=tarefa),
        None,
    )
    alheia = handler(
        evento(
            "GET /buyer/tarefas/{tarefa_id}",
            usuario="usuario-b",
            tarefa_id=tarefa,
        ),
        None,
    )

    assert propria["statusCode"] == 200
    assert alheia["statusCode"] == 404

    dados = json.loads(propria["body"])
    assert dados["orcamento"]["teto_unidades"] == 50_000
    assert "pk" not in dados
    assert "sk" not in dados
    assert "execucao_id" not in dados


def test_consulta_entrega_resultado_e_orcamento_persistidos(
    tabela_local: Table,
) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tarefa = repositorio.criar("usuario-a", "Consultar atrações", 50_000)
    execucao = repositorio.iniciar("usuario-a", tarefa)
    assert execucao is not None

    orcamento = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    reserva = orcamento.reservar(10_000)
    orcamento.confirmar(reserva)

    resultado = {"resposta": "Dados simulados da agenda."}
    assert repositorio.finalizar("usuario-a", tarefa, execucao, "concluida", resultado)

    handler = criar_handler(repositorio, lambda usuario, tarefa: None)
    resposta = handler(
        evento("GET /buyer/tarefas/{tarefa_id}", tarefa_id=tarefa),
        None,
    )
    dados = json.loads(resposta["body"])

    assert resposta["statusCode"] == 200
    assert dados["status"] == "concluida"
    assert dados["resultado"] == resultado
    assert dados["orcamento"]["gasto_confirmado_unidades"] == 10_000
    assert dados["orcamento"]["disponivel_unidades"] == 40_000


def test_falha_na_fila_preserva_tarefa_sem_expor_erro_interno(
    tabela_local: Table,
) -> None:
    repositorio = RepositorioTarefas(tabela_local)
    tentativas: list[tuple[str, str]] = []

    def enfileirar(usuario: str, tarefa: str) -> None:
        tentativas.append((usuario, tarefa))
        raise ClientError(
            {
                "Error": {
                    "Code": "AccessDenied",
                    "Message": "Detalhe interno que não deve ser exposto.",
                }
            },
            "SendMessage",
        )

    handler = criar_handler(repositorio, enfileirar)
    resposta = handler(
        evento(
            "POST /buyer/tarefas",
            dados={"pedido": "Consultar atrações", "teto": "0.05"},
        ),
        None,
    )
    dados = json.loads(resposta["body"])
    tarefa = repositorio.obter("usuario-a", dados["tarefa_id"])

    assert resposta["statusCode"] == 503
    assert len(tentativas) == 1
    assert tarefa["status"] == "pendente"
    assert tarefa["reservado_unidades"] == 0
    assert tarefa["gasto_confirmado_unidades"] == 0
    assert "Detalhe interno" not in resposta["body"]


def test_json_invalido_retorna_400(tabela_local: Table) -> None:
    handler = criar_handler(
        RepositorioTarefas(tabela_local),
        lambda usuario, tarefa: None,
    )
    requisicao = evento("POST /buyer/tarefas")
    requisicao["body"] = "{"

    resposta = handler(requisicao, None)

    assert resposta["statusCode"] == 400
    assert tabela_local.scan()["Count"] == 0
