"""API de tarefas protegida pelo autorizador JWT do API Gateway."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from buyer.acesso.handler import handler as consultar_sessao
from buyer.tarefas.repositorio import RepositorioTarefas

TETO_MAXIMO_UNIDADES = 50_000

Handler = Callable[[dict[str, Any], object], dict[str, Any]]


def resposta_http(status: int, dados: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(dados, ensure_ascii=False),
    }


def interpretar_pedido(evento: dict[str, Any]) -> tuple[str, int]:
    corpo = evento.get("body")

    if (
        not isinstance(corpo, str)
        or len(corpo.encode("utf-8")) > 32_000
        or evento.get("isBase64Encoded", False)
    ):
        raise ValueError("Envie um corpo JSON válido.")

    dados = json.loads(corpo)

    if not isinstance(dados, dict) or set(dados) != {"pedido", "teto"}:
        raise ValueError("Informe somente os campos pedido e teto.")

    pedido = dados["pedido"]
    teto = dados["teto"]

    if not isinstance(pedido, str):
        raise ValueError("O pedido precisa ser um texto.")

    if (
        not isinstance(teto, str)
        or re.fullmatch(
            r"\d{1,6}(?:\.\d{1,6})?",
            teto,
        )
        is None
    ):
        raise ValueError("O teto precisa ser texto com até seis casas decimais.")

    unidades = int(Decimal(teto) * 1_000_000)

    if unidades > TETO_MAXIMO_UNIDADES:
        raise ValueError("O teto máximo por tarefa é 0,05 USDC de teste.")

    return pedido, unidades


def criar_handler(
    repositorio: RepositorioTarefas,
    enfileirar: Callable[[str, str], None],
) -> Handler:
    def handler(evento: dict[str, Any], contexto: object) -> dict[str, Any]:
        # Reutiliza a validação da sessão. A assinatura do JWT é verificada
        # pelo API Gateway; estas funções conferem as claims recebidas dele.
        sessao = consultar_sessao(evento, contexto)

        if sessao["statusCode"] != 200:
            return sessao

        usuario_id = json.loads(sessao["body"])["usuario_id"]
        rota = evento.get("routeKey")

        if rota == "POST /buyer/tarefas":
            try:
                pedido, teto = interpretar_pedido(evento)
                tarefa_id = repositorio.criar(usuario_id, pedido, teto)
            except ValueError as erro:
                return resposta_http(400, {"erro": str(erro)})
            except (BotoCoreError, ClientError):
                return resposta_http(
                    503,
                    {"erro": "Não foi possível registrar a tarefa."},
                )

            try:
                enfileirar(usuario_id, tarefa_id)
            except (BotoCoreError, ClientError):
                # Não dispara o agente diretamente nem cria outra tarefa.
                return resposta_http(
                    503,
                    {
                        "erro": "Envio à fila não confirmado. Consulte a tarefa.",
                        "tarefa_id": tarefa_id,
                    },
                )

            return resposta_http(
                202,
                {
                    "tarefa_id": tarefa_id,
                    "status": "pendente",
                },
            )

        if rota == "GET /buyer/tarefas/{tarefa_id}":
            parametros = evento.get("pathParameters") or {}
            tarefa_consultada_id = parametros.get("tarefa_id")

            if not isinstance(tarefa_consultada_id, str) or not tarefa_consultada_id.strip():
                return resposta_http(400, {"erro": "Informe a tarefa."})

            try:
                tarefa = repositorio.obter(usuario_id, tarefa_consultada_id)
            except ValueError:
                return resposta_http(404, {"erro": "Tarefa não encontrada."})
            except (BotoCoreError, ClientError):
                return resposta_http(
                    503,
                    {"erro": "Não foi possível consultar a tarefa."},
                )

            dados = {
                "tarefa_id": tarefa["tarefa_id"],
                "pedido": tarefa["pedido"],
                "status": tarefa["status"],
                "criada_em": tarefa["criada_em"],
                "atualizada_em": tarefa["atualizada_em"],
                "orcamento": {
                    campo: int(tarefa[campo])
                    for campo in (
                        "teto_unidades",
                        "gasto_confirmado_unidades",
                        "reservado_unidades",
                        "disponivel_unidades",
                    )
                },
                "comprovantes_pagamento": [
                    {
                        "transacao": prova["transacao"],
                        "valor_unidades": int(prova["valor_unidades"]),
                    }
                    for prova in tarefa.get("comprovantes", {}).values()
                ],
            }

            if "resultado_json" in tarefa:
                dados["resultado"] = json.loads(tarefa["resultado_json"])

            if tarefa["status"] == "em_execucao" and int(
                tarefa.get("execucao_expira_em", 0)
            ) <= int(datetime.now(UTC).timestamp()):
                dados["status"] = "revisao_necessaria"
                dados["aviso"] = (
                    "Execução interrompida ou expirada. Não repita compras sem revisão."
                )

            return resposta_http(200, dados)

        return resposta_http(404, {"erro": "Rota não encontrada."})

    return handler
