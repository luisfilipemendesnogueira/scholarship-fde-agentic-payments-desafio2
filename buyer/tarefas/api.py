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

# Os valores em unidades também trafegam como números inteiros no frontend.
LIMITE_PRECISAO_UNIDADES = 2**53 - 1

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


def corpo_json(evento: dict[str, Any]) -> dict[str, Any]:
    corpo = evento.get("body")

    if (
        not isinstance(corpo, str)
        or len(corpo.encode("utf-8")) > 64_000
        or evento.get("isBase64Encoded", False)
    ):
        raise ValueError("Envie um corpo JSON válido.")

    dados = json.loads(corpo)
    if not isinstance(dados, dict):
        raise ValueError("Envie um objeto JSON válido.")
    return dados


def interpretar_pedido(evento: dict[str, Any]) -> tuple[str, int]:
    dados = corpo_json(evento)
    if set(dados) not in (
        {"pedido", "teto"},
        {"pedido", "teto", "conversa_id", "pergunta", "requisicao_id"},
    ):
        raise ValueError("Informe somente os campos pedido e teto.")
    if "conversa_id" in dados and (
        not isinstance(dados["conversa_id"], str)
        or not isinstance(dados["pergunta"], str)
        or not isinstance(dados["requisicao_id"], str)
    ):
        raise ValueError("Conversa e pergunta precisam ser textos.")

    pedido = dados["pedido"]
    teto = dados["teto"]

    if not isinstance(pedido, str):
        raise ValueError("O pedido precisa ser um texto.")

    if (
        not isinstance(teto, str)
        or re.fullmatch(
            r"[0-9]+(?:\.[0-9]{1,6})?",
            teto,
        )
        is None
    ):
        raise ValueError("O teto precisa ser texto com até seis casas decimais.")

    valor = Decimal(teto)
    if valor > Decimal(LIMITE_PRECISAO_UNIDADES) / 1_000_000:
        raise ValueError("O teto excede a precisão inteira suportada pela interface.")
    unidades = int(valor * 1_000_000)

    return pedido, unidades


def serializar_tarefa(tarefa: dict[str, Any]) -> dict[str, Any]:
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
            {"transacao": prova["transacao"], "valor_unidades": int(prova["valor_unidades"])}
            for prova in tarefa.get("comprovantes", {}).values()
        ],
    }
    if "resultado_json" in tarefa:
        dados["resultado"] = json.loads(tarefa["resultado_json"])
    if tarefa["status"] == "em_execucao" and int(tarefa.get("execucao_expira_em", 0)) <= int(
        datetime.now(UTC).timestamp()
    ):
        dados["status"] = "revisao_necessaria"
        dados["aviso"] = "Execução interrompida ou expirada. Não repita compras sem revisão."
    return dados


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

        if rota in {
            "GET /buyer/conversas",
            "POST /buyer/conversas",
            "GET /buyer/conversas/{conversa_id}",
            "DELETE /buyer/conversas/{conversa_id}",
            "POST /buyer/conversas/{conversa_id}/mensagens",
        }:
            try:
                if rota == "GET /buyer/conversas":
                    return resposta_http(
                        200, {"conversas": repositorio.conversas.listar(usuario_id)}
                    )
                if rota == "POST /buyer/conversas":
                    corpo = corpo_json(evento)
                    if set(corpo) - {"titulo"}:
                        raise ValueError("Informe somente o título da conversa.")
                    return resposta_http(
                        201,
                        repositorio.conversas.criar(
                            usuario_id, corpo.get("titulo", "Nova conversa")
                        ),
                    )
                conversa = (evento.get("pathParameters") or {}).get("conversa_id", "")
                if not isinstance(conversa, str):
                    raise ValueError("Conversa inválida.")
                if rota.startswith("DELETE"):
                    repositorio.conversas.excluir(usuario_id, conversa)
                    return resposta_http(200, {"excluida": True})
                if rota.endswith("/mensagens"):
                    corpo = corpo_json(evento)
                    if set(corpo) != {"tarefa_id"} or not isinstance(corpo["tarefa_id"], str):
                        raise ValueError("Informe a tarefa existente.")
                    tarefa_existente = repositorio.obter(usuario_id, corpo["tarefa_id"])
                    pergunta = tarefa_existente["pedido"].split("\n\nPedido atual do viajante:\n")[
                        -1
                    ]
                    repositorio.conversas.adicionar_tarefa(
                        usuario_id, conversa, tarefa_existente, pergunta, existente=True
                    )
                    return resposta_http(200, {"associada": True})
                meta = repositorio.conversas.obter(usuario_id, conversa)
                apos = (evento.get("queryStringParameters") or {}).get("apos", "")
                if not isinstance(apos, str):
                    raise ValueError("Página inválida.")
                mensagens, proxima = repositorio.conversas.mensagens(usuario_id, conversa, apos)
                historico = []
                for mensagem in mensagens:
                    tarefa = repositorio.obter(usuario_id, mensagem["tarefa_id"])
                    historico.append(
                        {
                            "key": mensagem.get("key", mensagem["tarefa_id"]),
                            "question": mensagem["pergunta"],
                            "task": serializar_tarefa(tarefa),
                        }
                    )
                return resposta_http(
                    200,
                    {
                        "conversa": repositorio.conversas.resumo(meta),
                        "mensagens": historico,
                        "proxima": proxima,
                    },
                )
            except ValueError as erro:
                return resposta_http(
                    400 if rota == "POST /buyer/conversas" else 404, {"erro": str(erro)}
                )
            except (BotoCoreError, ClientError):
                return resposta_http(
                    503, {"erro": "Histórico temporariamente indisponível. Tente novamente."}
                )

        if rota == "POST /buyer/tarefas":
            try:
                pedido, teto = interpretar_pedido(evento)
                dados = corpo_json(evento)
                tarefa_id = repositorio.criar(
                    usuario_id,
                    pedido,
                    teto,
                    **(
                        {
                            "conversa_id": dados["conversa_id"],
                            "pergunta": dados["pergunta"],
                            "requisicao_id": dados["requisicao_id"],
                        }
                        if "conversa_id" in dados
                        else {}
                    ),
                )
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

            return resposta_http(200, serializar_tarefa(tarefa))

        return resposta_http(404, {"erro": "Rota não encontrada."})

    return handler
