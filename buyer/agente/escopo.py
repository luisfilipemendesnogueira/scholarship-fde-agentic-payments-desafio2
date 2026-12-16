"""Restrições explícitas do pedido atual para apresentar consultas confirmadas."""

import re
import unicodedata
from typing import Any

from buyer.agente.horarios import mensagem_atual


def texto_normalizado(texto: str) -> str:
    return "".join(
        letra
        for letra in unicodedata.normalize("NFD", texto.casefold())
        if unicodedata.category(letra) != "Mn"
    )


def filtrar_consultas(
    consultas: list[dict[str, Any]],
    pedido: str,
) -> list[dict[str, Any]]:
    """Filtra locais mencionados, sem alterar os dados pagos preservados no resultado.

    Os identificadores vêm das sessões recebidas. Usa o nome legível ou o último
    termo distintivo do identificador; se não houver local explícito, mantém todos.
    """
    atual = texto_normalizado(mensagem_atual(pedido))
    locais = {
        s["atracao_id"]
        for c in consultas
        if c["servico"] in {"agenda", "bilheteria"}
        for s in c["dados_recebidos"].get("sessoes", [])
    }
    escolhidos = set()
    for local in locais:
        nome = texto_normalizado(local.replace("-", " "))
        distintivo = nome.split()[-1]
        if nome in atual or (
            len(distintivo) >= 4 and re.search(r"\b" + re.escape(distintivo) + r"\b", atual)
        ):
            escolhidos.add(local)
    resultado = []
    for consulta in consultas:
        if consulta["servico"] not in {"agenda", "bilheteria"} or not escolhidos:
            resultado.append(consulta)
            continue
        dados = consulta["dados_recebidos"]
        resultado.append(
            {
                **consulta,
                "dados_recebidos": {
                    **dados,
                    "sessoes": [
                        s for s in dados.get("sessoes", []) if s["atracao_id"] in escolhidos
                    ],
                },
            }
        )
    return resultado


def precisa_chegada(pedido: str) -> bool:
    """Só exige chegada quando o pedido atual incluir deslocamento ou chegada."""
    atual = texto_normalizado(mensagem_atual(pedido))
    atual = re.sub(
        r"\b(?:nao\s+(?:(?:preciso|precisamos|queremos)\s+(?:de\s+)?(?:consultar\s+)?|consulte\s+)|sem\s+)"
        r"(?:o\s+)?(?:deslocamentos?|trajetos?)\b",
        "",
        atual,
    )
    return bool(
        re.search(
            r"\b(?:deslocamentos?|trajetos?|chegar|chegada|chegamos|sairemos|saindo)\b",
            atual,
        )
    )
