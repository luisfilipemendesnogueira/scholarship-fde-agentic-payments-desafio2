"""Preserva instantes explícitos e calcula diferenças sem inferência do modelo."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")
ISO_COM_FUSO = re.compile(
    r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})\b"
)


def mensagem_atual(pedido: str) -> str:
    return pedido.rsplit("Pedido atual do viajante:\n", 1)[-1]


def normalizar_instantes(pedido: str) -> str:
    def converter(match: re.Match[str]) -> str:
        try:
            return datetime.fromisoformat(match[0]).astimezone(FUSO).isoformat()
        except ValueError:
            return match[0]  # A ferramenta deve recusar datas inválidas.

    return ISO_COM_FUSO.sub(converter, pedido)


def validar_instante(saida: datetime, pedido: str) -> None:
    explicitos = {
        datetime.fromisoformat(valor) for valor in ISO_COM_FUSO.findall(mensagem_atual(pedido))
    }
    if len(explicitos) == 1 and saida not in explicitos:
        correto = next(iter(explicitos)).astimezone(FUSO).isoformat()
        raise ValueError(f"A saída difere do instante informado pelo usuário. Use {correto}.")


def diferenca_minutos(chegada: datetime, inicio: datetime) -> int:
    if any(d.tzinfo is None or d.utcoffset() is None for d in (chegada, inicio)):
        raise ValueError("Os dois horários precisam de fuso.")
    return int((inicio.timestamp() - chegada.timestamp()) // 60)


def descrever_margem(minutos: int) -> str:
    if minutos < 0:
        return f"{abs(minutos)} minutos de atraso"
    return f"{minutos} minutos de antecedência"
