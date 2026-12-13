"""Armazenamento de tarefas e do orçamento inicial no DynamoDB."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


class RepositorioTarefas:
    def __init__(self, tabela: Table) -> None:
        self._tabela = tabela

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
    ) -> str:
        if not usuario_id.strip():
            raise ValueError("Usuário precisa ser informado.")

        if not pedido.strip() or len(pedido) > 8_000:
            raise ValueError("O pedido precisa ter entre 1 e 8000 caracteres.")

        if type(teto_unidades) is not int or teto_unidades < 0:
            raise ValueError("O teto precisa ser um inteiro não negativo.")

        tarefa_id = str(uuid4())
        agora = datetime.now(UTC).isoformat()

        self._tabela.put_item(
            Item={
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
                "versao": 0,
            },
            ConditionExpression="attribute_not_exists(pk)",
        )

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
