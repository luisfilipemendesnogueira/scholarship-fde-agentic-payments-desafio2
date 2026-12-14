from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest

from buyer.orcamento.dynamodb import OrcamentoDynamoDB
from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.tarefas.repositorio import RepositorioTarefas
from buyer.tests.orcamento.test_orcamento_dynamodb import tabela_local as tabela_local
from buyer.worker import criar_worker

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

FILA = "arn:aws:sqs:us-east-1:123456789012:tarefas"


def registro(tarefa: str, *, mensagem: str = "mensagem-1") -> dict[str, Any]:
    return {
        "messageId": mensagem,
        "eventSource": "aws:sqs",
        "eventSourceARN": FILA,
        "body": json.dumps({"usuario_id": "usuario-a", "tarefa_id": tarefa}),
    }


def test_mensagem_repetida_nao_repete_agente_nem_compra(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    tarefa = repo.criar("usuario-a", "Consultar atrações", 50_000)
    chamadas = []

    def executar(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
        chamadas.append(pedido)
        reserva = orcamento.reservar(30_000)
        orcamento.confirmar(reserva)
        return {"status": "concluida", "resposta": "Resultado simulado"}

    worker = criar_worker(tabela_local, executar, FILA)
    evento = {"Records": [registro(tarefa)]}
    assert worker(evento, None) == {"batchItemFailures": []}
    assert worker(evento, None) == {"batchItemFailures": []}
    assert len(chamadas) == 1
    assert repo.obter("usuario-a", tarefa)["status"] == "concluida"
    assert (
        OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa).estado()["gasto_confirmado_unidades"]
        == 30_000
    )


def test_falha_do_agente_preserva_reserva_sem_expor_excecao(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    tarefa = repo.criar("usuario-a", "Consultar atrações", 30_000)

    def executar(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
        orcamento.reservar(30_000)
        raise RuntimeError("cabecalho-interno-nao-publicar")

    worker = criar_worker(tabela_local, executar, FILA)
    assert worker({"Records": [registro(tarefa)]}, None)["batchItemFailures"] == []
    item = repo.obter("usuario-a", tarefa)
    assert item["status"] == "falhou"
    assert item["reservado_unidades"] == 30_000
    assert "cabecalho-interno" not in item["resultado_json"]
    assert worker({"Records": [registro(tarefa)]}, None)["batchItemFailures"] == []


def test_execucao_abandonada_nao_reinicia_e_vai_para_revisao(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    tarefa = repo.criar("usuario-a", "Consultar atrações", 30_000)
    repo.iniciar("usuario-a", tarefa)
    OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa).reservar(30_000)

    def proibido(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
        raise AssertionError("Não reiniciar agente.")

    worker = criar_worker(tabela_local, proibido, FILA)
    assert worker({"Records": [registro(tarefa)]}, None)["batchItemFailures"] == [
        {"itemIdentifier": "mensagem-1"},
    ]
    tabela_local.update_item(
        Key=repo.chave("usuario-a", tarefa),
        UpdateExpression="SET execucao_expira_em = :zero",
        ExpressionAttributeValues={":zero": 0},
    )
    assert worker({"Records": [registro(tarefa)]}, None)["batchItemFailures"] == []
    item = repo.obter("usuario-a", tarefa)
    assert item["status"] == "revisao_necessaria"
    assert item["reservado_unidades"] == 30_000


@pytest.mark.parametrize("erro", ["origem", "corpo", "campos", "usuario"])
def test_falha_parcial_nao_impede_outro_registro(tabela_local: Table, erro: str) -> None:
    repo = RepositorioTarefas(tabela_local)
    primeira = repo.criar("usuario-a", "Primeira", 0)
    segunda = repo.criar("usuario-a", "Segunda", 0)
    ruim = registro(primeira)
    if erro == "origem":
        ruim["eventSourceARN"] = "outra-fila"
    elif erro == "corpo":
        ruim["body"] = "{"
    elif erro == "campos":
        ruim["body"] = json.dumps({"usuario_id": "usuario-a", "tarefa_id": primeira, "teto": 99})
    else:
        ruim["body"] = json.dumps({"usuario_id": "usuario-b", "tarefa_id": primeira})
    chamadas = []

    def executar(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
        chamadas.append(pedido)
        return {"status": "concluida"}

    worker = criar_worker(tabela_local, executar, FILA)
    resposta = worker({"Records": [ruim, registro(segunda, mensagem="mensagem-2")]}, None)
    assert resposta == {"batchItemFailures": [{"itemIdentifier": "mensagem-1"}]}
    assert chamadas == ["Segunda"]
    assert repo.obter("usuario-a", primeira)["status"] == "pendente"


def test_comprovante_persiste_antes_da_confirmacao_do_orcamento(tabela_local: Table) -> None:
    repo = RepositorioTarefas(tabela_local)
    tarefa = repo.criar("usuario-a", "Consultar atrações", 30_000)
    repo.iniciar("usuario-a", tarefa)
    orcamento = OrcamentoDynamoDB(tabela_local, "usuario-a", tarefa)
    reserva = orcamento.reservar(30_000)
    transacao = "0x" + "12" * 32
    orcamento.registrar_comprovante(transacao, 30_000)
    orcamento.registrar_comprovante(transacao, 30_000)
    recuperado = repo.obter("usuario-a", tarefa)
    assert len(recuperado["comprovantes"]) == 1
    assert recuperado["reservado_unidades"] == 30_000
    assert recuperado["gasto_confirmado_unidades"] == 0
    orcamento.confirmar(reserva)
    assert repo.obter("usuario-a", tarefa)["gasto_confirmado_unidades"] == 30_000


def test_fluxo_api_fila_worker_consulta_sem_aws(
    tabela_local: Table,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from buyer import lambda_tarefas
    from buyer.tests.tarefas.test_api_tarefas import evento
    from buyer.tests.tarefas.test_lambda_tarefas import conectar_fila

    monkeypatch.setenv("COGNITO_CLIENT_ID", "cliente-teste")
    monkeypatch.setenv("COGNITO_ISSUER", "https://emissor.example")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "teste")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "teste")
    lambda_tarefas.preparar_handler.cache_clear()
    try:
        fila, url = conectar_fila(tabela_local, monkeypatch)
        arn = fila.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"][
            "QueueArn"
        ]
        criada = lambda_tarefas.handler(
            evento(
                "POST /buyer/tarefas",
                dados={"pedido": "Pedido simulado", "teto": "0.05"},
            ),
            None,
        )
        tarefa_id = json.loads(criada["body"])["tarefa_id"]
        mensagem = fila.receive_message(QueueUrl=url)["Messages"][0]
        recebido = {
            "Records": [
                {
                    "messageId": mensagem["MessageId"],
                    "body": mensagem["Body"],
                    "eventSource": "aws:sqs",
                    "eventSourceARN": arn,
                }
            ]
        }

        def executar(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
            reserva = orcamento.reservar(30_000)
            assert isinstance(orcamento, OrcamentoDynamoDB)
            orcamento.registrar_comprovante("0x" + "34" * 32, 30_000)
            orcamento.confirmar(reserva)
            return {"status": "concluida", "resposta": "Resultado simulado"}

        worker = criar_worker(tabela_local, executar, arn)
        assert worker(recebido, None)["batchItemFailures"] == []
        assert worker(recebido, None)["batchItemFailures"] == []
        consulta = lambda_tarefas.handler(
            evento(
                "GET /buyer/tarefas/{tarefa_id}",
                tarefa_id=tarefa_id,
            ),
            None,
        )
        dados = json.loads(consulta["body"])
        assert consulta["statusCode"] == 200
        assert dados["status"] == "concluida"
        assert dados["orcamento"]["gasto_confirmado_unidades"] == 30_000
        assert dados["orcamento"]["disponivel_unidades"] == 20_000
        assert len(dados["comprovantes_pagamento"]) == 1
    finally:
        lambda_tarefas.preparar_handler.cache_clear()
