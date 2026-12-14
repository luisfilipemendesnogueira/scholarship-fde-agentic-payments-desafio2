"""Consumo de tarefas SQS com execução única e orçamento persistente."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import boto3
from botocore.config import Config

from buyer.agente.execucao import executar_pedido
from buyer.orcamento.dynamodb import OrcamentoDynamoDB
from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.tarefas.repositorio import RepositorioTarefas

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

Executor = Callable[[str, OrcamentoDaTarefa], dict[str, Any]]


def criar_worker(tabela: Table, executar: Executor, fila_arn: str) -> Callable[..., dict[str, Any]]:
    repositorio = RepositorioTarefas(tabela)

    def processar(registro: dict[str, Any]) -> None:
        if registro.get("eventSource") != "aws:sqs" or registro.get("eventSourceARN") != fila_arn:
            raise ValueError("Origem da mensagem inválida.")
        dados = json.loads(registro["body"])
        if not isinstance(dados, dict) or set(dados) != {"usuario_id", "tarefa_id"}:
            raise ValueError("Mensagem inválida.")
        usuario, tarefa_id = dados["usuario_id"], dados["tarefa_id"]
        if not isinstance(usuario, str) or not isinstance(tarefa_id, str):
            raise ValueError("Identificadores inválidos.")
        tarefa = repositorio.obter(usuario, tarefa_id)
        execucao = repositorio.iniciar(usuario, tarefa_id)
        if execucao is None:
            if tarefa["status"] == "em_execucao":
                if not repositorio.revisar_expirada(usuario, tarefa_id):
                    raise RuntimeError("Execução ainda pendente; não será reiniciada.")
            return
        orcamento = OrcamentoDynamoDB(tabela, usuario, tarefa_id)
        try:
            resultado = executar(tarefa["pedido"], orcamento)
            status = resultado.get("status")
            if status not in {"concluida", "interrompida"}:
                raise ValueError("Resultado de execução inválido.")
        except Exception:
            # Não persiste exceções, eventos ou cabeçalhos que possam conter credenciais.
            resultado = {
                "status": "falhou",
                "erro": "Execução interrompida. Revise gastos e reservas antes de tentar novamente.",
                "orcamento": orcamento.estado(),
            }
            status = "falhou"
        if not repositorio.finalizar(usuario, tarefa_id, execucao, status, resultado):
            raise RuntimeError("Não foi possível registrar a conclusão.")

    def handler(evento: dict[str, Any], contexto: object) -> dict[str, Any]:
        falhas = []
        for registro in evento["Records"]:
            try:
                processar(registro)
            except Exception:
                falhas.append({"itemIdentifier": registro["messageId"]})
        return {"batchItemFailures": falhas}

    return handler


def handler(evento: dict[str, Any], contexto: object) -> dict[str, Any]:
    nome_tabela = os.environ["TABELA_TAREFAS_NOME"]
    fila_arn = os.environ["FILA_TAREFAS_ARN"]
    role_arn = os.environ["PAGAMENTO_ROLE_ARN"]
    chave_arn = os.environ["CHAVE_BUYER_ARN"]
    if not os.environ.get("SELLER_URL"):
        raise ValueError("SELLER_URL obrigatória no worker.")
    sessao = boto3.Session(region_name="us-east-1")
    recurso = sessao.resource(
        "dynamodb",
        config=Config(
            connect_timeout=3,
            read_timeout=5,
            retries={"mode": "standard", "total_max_attempts": 1},
        ),
    )
    tabela = recurso.Table(nome_tabela)

    def executar(pedido: str, orcamento: OrcamentoDaTarefa) -> dict[str, Any]:
        if not isinstance(orcamento, OrcamentoDynamoDB):
            raise TypeError("Worker exige orçamento persistente.")
        return executar_pedido(
            pedido,
            orcamento,
            role_pagamento_arn=role_arn,
            chave_buyer_arn=chave_arn,
            ao_confirmar=orcamento.registrar_comprovante,
        )

    return criar_worker(tabela, executar, fila_arn)(evento, contexto)
