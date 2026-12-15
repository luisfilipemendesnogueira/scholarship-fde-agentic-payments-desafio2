"""Entrada Lambda da API autenticada de tarefas."""

import json
import os
from functools import lru_cache
from typing import Any

import boto3
import httpx
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from buyer.acesso.handler import handler as consultar_sessao
from buyer.pagamentos.saldo import consultar_saldo
from buyer.tarefas.api import Handler, criar_handler, resposta_http
from buyer.tarefas.repositorio import RepositorioTarefas


@lru_cache(maxsize=1)
def preparar_handler(nome_tabela: str, url_fila: str) -> Handler:
    sessao = boto3.Session(region_name="us-east-1")
    configuracao = Config(
        connect_timeout=3,
        read_timeout=5,
        retries={
            "mode": "standard",
            "total_max_attempts": 1,
        },
    )

    tabela = sessao.resource(
        "dynamodb",
        config=configuracao,
    ).Table(nome_tabela)

    fila = sessao.client(
        "sqs",
        config=configuracao,
    )

    def enfileirar(usuario_id: str, tarefa_id: str) -> None:
        fila.send_message(
            QueueUrl=url_fila,
            MessageBody=json.dumps(
                {
                    "usuario_id": usuario_id,
                    "tarefa_id": tarefa_id,
                }
            ),
        )

    return criar_handler(
        RepositorioTarefas(tabela),
        enfileirar,
    )


def handler(
    evento: dict[str, Any],
    contexto: object,
) -> dict[str, Any]:
    sessao = consultar_sessao(evento, contexto)

    if sessao["statusCode"] != 200:
        return sessao

    if evento.get("routeKey") == "GET /buyer/carteira":
        try:
            return resposta_http(200, consultar_saldo())
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            return resposta_http(503, {"erro": "Saldo da carteira temporariamente indisponível."})

    nome_tabela = os.environ.get("TABELA_TAREFAS_NOME", "").strip()
    url_fila = os.environ.get("FILA_TAREFAS_URL", "").strip()

    if not nome_tabela or not url_fila:
        return resposta_http(
            503,
            {"erro": "Serviço de tarefas ainda não configurado."},
        )

    try:
        executar = preparar_handler(nome_tabela, url_fila)
        return executar(evento, contexto)
    except (BotoCoreError, ClientError):
        return resposta_http(
            503,
            {"erro": "Serviço de tarefas temporariamente indisponível."},
        )
