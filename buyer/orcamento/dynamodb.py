"""Orçamento persistente com controle otimista de concorrência."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from botocore.exceptions import ClientError

from buyer.tarefas.repositorio import RepositorioTarefas

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


class ConflitoDeOrcamento(RuntimeError):
    """O orçamento mudou repetidamente; nenhuma assinatura deve ser iniciada."""


def _inteiro(valor: Any) -> int:
    if type(valor) is int and valor >= 0:
        return valor
    if isinstance(valor, Decimal) and valor.is_finite() and valor >= 0:
        if valor == valor.to_integral_value():
            return int(valor)
    raise ValueError("Estado persistido do orçamento inválido.")


def _mapa(valor: Any) -> dict[str, int]:
    if not isinstance(valor, dict):
        raise ValueError("Estado persistido do orçamento inválido.")
    resultado: dict[str, int] = {}
    for chave, quantia in valor.items():
        if not isinstance(chave, str) or not chave or _inteiro(quantia) == 0:
            raise ValueError("Estado persistido do orçamento inválido.")
        resultado[chave] = _inteiro(quantia)
    return resultado


class OrcamentoDynamoDB:
    """Compartilha o teto da tarefa entre processos, sem liberar reservas por erro.

    Cada alteração usa a versão lida como condição na escrita. Só conflitos de
    versão são repetidos; falhas de rede ou permissão são propagadas. Uma reserva
    de resultado incerto permanece comprometida até reconciliação explícita.
    """

    def __init__(self, tabela: Table, usuario_id: str, tarefa_id: str) -> None:
        self._chave = RepositorioTarefas.chave(usuario_id, tarefa_id)
        self._tabela = tabela
        self._repositorio = RepositorioTarefas(tabela)
        self._usuario_id = usuario_id
        self._tarefa_id = tarefa_id

    def _carregar(self) -> dict[str, Any]:
        item = self._repositorio.obter(self._usuario_id, self._tarefa_id)
        for campo in (
            "teto_unidades",
            "gasto_confirmado_unidades",
            "reservado_unidades",
            "disponivel_unidades",
            "versao",
        ):
            item[campo] = _inteiro(item[campo])
        item["reservas"] = _mapa(item["reservas"])
        item["confirmadas"] = _mapa(item["confirmadas"])
        if (
            item["teto_unidades"]
            != item["gasto_confirmado_unidades"]
            + item["reservado_unidades"]
            + item["disponivel_unidades"]
            or sum(item["reservas"].values()) != item["reservado_unidades"]
            or sum(item["confirmadas"].values()) != item["gasto_confirmado_unidades"]
            or set(item["reservas"]) & set(item["confirmadas"])
        ):
            raise ValueError("Estado persistido do orçamento inválido.")
        return item

    def _salvar(self, item: dict[str, Any]) -> bool:
        try:
            self._tabela.update_item(
                Key=self._chave,
                UpdateExpression=(
                    "SET gasto_confirmado_unidades = :gasto, reservado_unidades = :reservado, "
                    "disponivel_unidades = :disponivel, reservas = :reservas, "
                    "confirmadas = :confirmadas, versao = :nova_versao, atualizada_em = :agora"
                ),
                ConditionExpression="attribute_exists(pk) AND versao = :versao",
                ExpressionAttributeValues={
                    ":gasto": item["gasto_confirmado_unidades"],
                    ":reservado": item["reservado_unidades"],
                    ":disponivel": item["disponivel_unidades"],
                    ":reservas": item["reservas"],
                    ":confirmadas": item["confirmadas"],
                    ":versao": item["versao"],
                    ":nova_versao": item["versao"] + 1,
                    ":agora": datetime.now(UTC).isoformat(),
                },
            )
        except ClientError as erro:
            if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def reservar(self, valor: int) -> str:
        if type(valor) is not int or valor <= 0:
            raise ValueError("O valor precisa ser um inteiro positivo.")
        identificador = str(uuid4())
        for _ in range(8):
            item = self._carregar()
            # A escrita anterior pode ter sido aceita e o SDK ter recebido um
            # conflito ao repetir a mesma requisição após perda da resposta.
            if identificador in item["reservas"]:
                return identificador
            if valor > item["disponivel_unidades"]:
                raise ValueError("Teto insuficiente: compra bloqueada antes da assinatura.")
            item["reservas"][identificador] = valor
            item["reservado_unidades"] += valor
            item["disponivel_unidades"] -= valor
            if self._salvar(item):
                return identificador
        raise ConflitoDeOrcamento("Orçamento ocupado; compra interrompida antes da assinatura.")

    def confirmar(self, identificador: str) -> None:
        for _ in range(8):
            item = self._carregar()
            if identificador in item["confirmadas"]:
                return
            if identificador not in item["reservas"]:
                raise ValueError("Reserva não encontrada.")
            valor = item["reservas"].pop(identificador)
            item["confirmadas"][identificador] = valor
            item["reservado_unidades"] -= valor
            item["gasto_confirmado_unidades"] += valor
            if self._salvar(item):
                return
        raise ConflitoDeOrcamento("Orçamento ocupado; confirmação permanece pendente.")

    def estado(self) -> dict[str, int]:
        item = self._carregar()
        return {
            campo: item[campo]
            for campo in (
                "teto_unidades",
                "gasto_confirmado_unidades",
                "reservado_unidades",
                "disponivel_unidades",
            )
        }

    def registrar_comprovante(self, transacao: str, valor: int) -> None:
        """Persiste a prova já verificada on-chain antes de confirmar o orçamento."""
        if re.fullmatch(r"0x[0-9a-fA-F]{64}", transacao) is None:
            raise ValueError("Hash de transação inválido.")
        if type(valor) is not int or valor <= 0:
            raise ValueError("Valor do comprovante inválido.")
        self._tabela.update_item(
            Key=self._chave,
            UpdateExpression="SET comprovantes.#tx = :prova, versao = versao + :um",
            ConditionExpression="#status = :executando AND "
            "(attribute_not_exists(comprovantes.#tx) OR comprovantes.#tx = :prova)",
            ExpressionAttributeNames={"#tx": transacao.lower(), "#status": "status"},
            ExpressionAttributeValues={
                ":executando": "em_execucao",
                ":um": 1,
                ":prova": {"transacao": transacao.lower(), "valor_unidades": valor},
            },
        )
