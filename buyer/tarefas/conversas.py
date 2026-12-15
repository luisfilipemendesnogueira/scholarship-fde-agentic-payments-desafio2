"""Conversas por usuário; apagar chat não altera o livro financeiro das tarefas."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table
    from mypy_boto3_dynamodb.type_defs import QueryInputTableQueryTypeDef


class RepositorioConversas:
    def __init__(self, tabela: Table) -> None:
        self.tabela = tabela

    @staticmethod
    def chave(usuario: str, conversa: str) -> dict[str, str]:
        if not usuario.strip() or str(UUID(conversa)) != conversa:
            raise ValueError("Conversa inválida.")
        return {"pk": f"USUARIO#{usuario}", "sk": f"CHAT#{conversa}"}

    @staticmethod
    def resumo(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "conversa_id": item["conversa_id"],
            "titulo": item.get("primeira_pergunta", item["titulo"]),
            "criada_em": item["criada_em"],
            "atualizada_em": item["atualizada_em"],
            "excluindo": bool(item.get("excluida", False)),
        }

    def criar(self, usuario: str, titulo: str = "Nova conversa") -> dict[str, Any]:
        if not isinstance(titulo, str) or not titulo.strip() or len(titulo) > 80:
            raise ValueError("Título inválido.")
        conversa = str(uuid4())
        agora = datetime.now(UTC).isoformat()
        item = {
            **self.chave(usuario, conversa),
            "conversa_id": conversa,
            "titulo": titulo.strip(),
            "criada_em": agora,
            "atualizada_em": agora,
        }
        self.tabela.put_item(Item=item, ConditionExpression="attribute_not_exists(pk)")
        return self.resumo(item)

    def obter(self, usuario: str, conversa: str, *, excluida: bool = False) -> dict[str, Any]:
        item = self.tabela.get_item(Key=self.chave(usuario, conversa), ConsistentRead=True).get(
            "Item"
        )
        if item is None or (item.get("excluida") and not excluida):
            raise ValueError("Conversa não encontrada.")
        return dict(item)

    def listar(self, usuario: str) -> list[dict[str, Any]]:
        itens: list[dict[str, Any]] = []
        inicio: dict[str, Any] = {}
        while True:
            consulta: QueryInputTableQueryTypeDef = {
                "KeyConditionExpression": Key("pk").eq(f"USUARIO#{usuario}")
                & Key("sk").begins_with("CHAT#"),
                "ConsistentRead": True,
            }
            if inicio:
                consulta["ExclusiveStartKey"] = inicio
            pagina = self.tabela.query(**consulta)
            itens.extend(self.resumo(dict(item)) for item in pagina.get("Items", []))
            inicio = pagina.get("LastEvaluatedKey", {})
            if not inicio:
                break
        return sorted(itens, key=lambda item: item["atualizada_em"], reverse=True)

    def adicionar_tarefa(
        self,
        usuario: str,
        conversa: str,
        tarefa: dict[str, Any],
        pergunta: str,
        *,
        requisicao_id: str | None = None,
        existente: bool = False,
    ) -> None:
        chave = self.chave(usuario, conversa)
        if not pergunta.strip() or len(pergunta) > 8000:
            raise ValueError("Pergunta inválida.")
        if requisicao_id is not None and str(UUID(requisicao_id)) != requisicao_id:
            raise ValueError("Identificador de envio inválido.")
        agora = datetime.now(UTC).isoformat()
        mensagem = {
            "pk": chave["pk"],
            "sk": f"MENSAGEM#{conversa}#{tarefa['criada_em']}#{tarefa['tarefa_id']}",
            "key": requisicao_id or tarefa["tarefa_id"],
            "tarefa_id": tarefa["tarefa_id"],
            "pergunta": pergunta.strip(),
        }
        # O cliente do resource DynamoDB serializa os valores Python nas três operações.
        cliente: Any = self.tabela.meta.client
        try:
            operacoes = [
                {
                    "Update": {
                        "TableName": self.tabela.name,
                        "Key": chave,
                        "UpdateExpression": "SET atualizada_em = :agora, primeira_pergunta = if_not_exists(primeira_pergunta, :pergunta)",
                        "ConditionExpression": "attribute_exists(pk) AND attribute_not_exists(excluida)",
                        "ExpressionAttributeValues": {
                            ":agora": agora,
                            ":pergunta": pergunta.strip()[:80],
                        },
                    }
                },
                {"Put": {"TableName": self.tabela.name, "Item": mensagem}},
            ]
            if not existente:
                operacoes.append(
                    {
                        "Put": {
                            "TableName": self.tabela.name,
                            "Item": tarefa,
                            "ConditionExpression": "attribute_not_exists(pk)",
                        }
                    }
                )
            cliente.transact_write_items(TransactItems=operacoes)
        except ClientError as erro:
            if erro.response["Error"]["Code"] == "TransactionCanceledException" and any(
                item.get("Code") == "ConditionalCheckFailed"
                for item in erro.response.get("CancellationReasons", [])
            ):
                raise ValueError("Conversa não encontrada ou em exclusão.") from None
            raise

    def mensagens(
        self, usuario: str, conversa: str, apos: str = ""
    ) -> tuple[list[dict[str, Any]], str]:
        chave = self.chave(usuario, conversa)
        prefixo = f"MENSAGEM#{conversa}#"
        if apos and (len(apos) > 180 or not apos.startswith(prefixo)):
            raise ValueError("Página de histórico inválida.")
        consulta: QueryInputTableQueryTypeDef = {
            "KeyConditionExpression": Key("pk").eq(chave["pk"]) & Key("sk").begins_with(prefixo),
            "ConsistentRead": True,
            "Limit": 20,
        }
        if apos:
            consulta["ExclusiveStartKey"] = {"pk": chave["pk"], "sk": apos}
        pagina = self.tabela.query(**consulta)
        return [dict(item) for item in pagina.get("Items", [])], str(
            pagina.get("LastEvaluatedKey", {}).get("sk", "")
        )

    def excluir(self, usuario: str, conversa: str) -> None:
        self.obter(usuario, conversa, excluida=True)
        chave = self.chave(usuario, conversa)
        self.tabela.update_item(
            Key=chave,
            UpdateExpression="SET excluida = :sim",
            ConditionExpression="attribute_exists(pk)",
            ExpressionAttributeValues={":sim": True},
        )
        # Marcar primeiro impede novas tarefas durante a remoção; falhas permitem retentar.
        while True:
            itens, _ = self.mensagens(usuario, conversa)
            if not itens:
                break
            for item in itens:
                self.tabela.delete_item(Key={"pk": item["pk"], "sk": item["sk"]})
        self.tabela.delete_item(Key=chave)
