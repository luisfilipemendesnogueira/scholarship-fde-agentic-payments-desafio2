"""Armazenamento de tarefas e do orçamento inicial no DynamoDB."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from botocore.exceptions import ClientError

from buyer.tarefas.conversas import RepositorioConversas

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

LIMITE_EXECUCAO_SEGUNDOS = 600


class RepositorioTarefas:
    def __init__(self, tabela: Table) -> None:
        self._tabela = tabela
        self.conversas = RepositorioConversas(tabela)

    @staticmethod
    def chave(usuario_id: str, tarefa_id: str) -> dict[str, str]:
        if not usuario_id.strip() or not tarefa_id.strip():
            raise ValueError("Usuário e tarefa precisam ser informados.")

        return {
            "pk": f"USUARIO#{usuario_id}",
            "sk": f"TAREFA#{tarefa_id}",
        }

    def criar(
        self,
        usuario_id: str,
        pedido: str,
        teto_unidades: int,
        *,
        conversa_id: str | None = None,
        pergunta: str | None = None,
        requisicao_id: str | None = None,
    ) -> str:
        if not usuario_id.strip():
            raise ValueError("Usuário precisa ser informado.")

        if not pedido.strip() or len(pedido) > 8_000:
            raise ValueError("O pedido precisa ter entre 1 e 8000 caracteres.")

        if type(teto_unidades) is not int or teto_unidades < 0:
            raise ValueError("O teto precisa ser um inteiro não negativo.")

        tarefa_id = str(uuid4())
        agora = datetime.now(UTC).isoformat()

        item: dict[str, Any] = {
            **self.chave(usuario_id, tarefa_id),
            "usuario_id": usuario_id,
            "tarefa_id": tarefa_id,
            "pedido": pedido.strip(),
            "status": "pendente",
            "criada_em": agora,
            "atualizada_em": agora,
            "teto_unidades": teto_unidades,
            "gasto_confirmado_unidades": 0,
            "reservado_unidades": 0,
            "disponivel_unidades": teto_unidades,
            "reservas": {},
            "confirmadas": {},
            "comprovantes": {},
            "versao": 0,
        }
        if conversa_id is not None:
            if pergunta is None:
                raise ValueError("Informe a pergunta da conversa.")
            self.conversas.adicionar_tarefa(
                usuario_id, conversa_id, item, pergunta, requisicao_id=requisicao_id
            )
        else:
            self._tabela.put_item(Item=item, ConditionExpression="attribute_not_exists(pk)")

        return tarefa_id

    def obter(
        self,
        usuario_id: str,
        tarefa_id: str,
    ) -> dict[str, Any]:
        resposta = self._tabela.get_item(
            Key=self.chave(usuario_id, tarefa_id),
            ConsistentRead=True,
        )

        item = resposta.get("Item")

        if item is None:
            raise ValueError("Tarefa não encontrada.")

        return dict(item)

    def iniciar(self, usuario_id: str, tarefa_id: str) -> str | None:
        """Assume uma tarefa pendente; retorna None se já foi assumida."""
        execucao_id = str(uuid4())

        try:
            self._tabela.update_item(
                Key=self.chave(usuario_id, tarefa_id),
                UpdateExpression=(
                    "SET #status = :executando, execucao_id = :execucao, "
                    "atualizada_em = :agora, execucao_expira_em = :expira, versao = versao + :um"
                ),
                ConditionExpression=(
                    "attribute_exists(pk) AND #status = :pendente "
                    "AND attribute_not_exists(execucao_id)"
                ),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":pendente": "pendente",
                    ":executando": "em_execucao",
                    ":execucao": execucao_id,
                    ":agora": datetime.now(UTC).isoformat(),
                    ":expira": int(datetime.now(UTC).timestamp()) + LIMITE_EXECUCAO_SEGUNDOS + 60,
                    ":um": 1,
                },
            )
        except ClientError as erro:
            if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise

        return execucao_id

    def revisar_expirada(self, usuario_id: str, tarefa_id: str) -> bool:
        """Sinaliza execução abandonada sem reiniciar o agente ou liberar saldo."""
        try:
            self._tabela.update_item(
                Key=self.chave(usuario_id, tarefa_id),
                UpdateExpression="SET #status = :revisao, versao = versao + :um",
                ConditionExpression="#status = :executando AND execucao_expira_em <= :agora",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":revisao": "revisao_necessaria",
                    ":executando": "em_execucao",
                    ":agora": int(datetime.now(UTC).timestamp()),
                    ":um": 1,
                },
            )
        except ClientError as erro:
            if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise
        return True

    def finalizar(
        self,
        usuario_id: str,
        tarefa_id: str,
        execucao_id: str,
        status: str,
        resultado: dict[str, Any],
    ) -> bool:
        """Registra o resultado sem alterar reservas ou gastos."""
        if status not in {"concluida", "interrompida", "falhou"}:
            raise ValueError("Status final inválido.")

        if not execucao_id.strip():
            raise ValueError("Identificador da execução obrigatório.")

        resultado_json = json.dumps(
            resultado,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(resultado_json.encode("utf-8")) > 128_000:
            raise ValueError("Resultado excede o tamanho permitido.")

        try:
            self._tabela.update_item(
                Key=self.chave(usuario_id, tarefa_id),
                UpdateExpression=(
                    "SET #status = :final, resultado_json = :resultado, "
                    "atualizada_em = :agora, versao = versao + :um"
                ),
                ConditionExpression=(
                    "attribute_exists(pk) AND #status = :executando AND execucao_id = :execucao"
                ),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":executando": "em_execucao",
                    ":final": status,
                    ":execucao": execucao_id,
                    ":resultado": resultado_json,
                    ":agora": datetime.now(UTC).isoformat(),
                    ":um": 1,
                },
            )
        except ClientError as erro:
            if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise

        return True
