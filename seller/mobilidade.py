"""Estimativas simuladas de deslocamento de carro."""

from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from seller.catalogo import ATRACOES

FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")

TEMPOS_BASE: dict[tuple[str, str], int] = {
    ("parque-ipanema", "centro-cultural-usiminas"): 15,
    ("parque-das-cachoeiras", "centro-cultural-usiminas"): 45,
    ("centro-cultural-usiminas", "centro-cultural-aperam"): 40,
}


class TempoDeTrajeto(BaseModel):
    origem: str
    destino: str
    meio: Literal["carro"] = "carro"
    saida: datetime
    chegada_estimada: datetime
    duracao_minutos: int = Field(ge=0)
    dados_simulados: bool = True


def consultar_trajeto(
    origem: str,
    destino: str,
    saida: datetime,
) -> TempoDeTrajeto:
    """Calcula um trajeto cadastrado usando regras fictícias."""
    if saida.tzinfo is None or saida.utcoffset() is None:
        raise ValueError("Informe o horário de saída com fuso.")

    ids_conhecidos = {atracao.id for atracao in ATRACOES}

    if origem not in ids_conhecidos or destino not in ids_conhecidos:
        raise ValueError("Atração não cadastrada.")

    saida_local = saida.astimezone(FUSO_LOCAL)

    if origem == destino:
        duracao = 0
    else:
        tempo_base = TEMPOS_BASE.get((origem, destino))

        if tempo_base is None:
            tempo_base = TEMPOS_BASE.get((destino, origem))

        if tempo_base is None:
            raise ValueError("Trajeto não cadastrado.")

        horario_de_pico = 7 <= saida_local.hour < 9 or 17 <= saida_local.hour < 19

        duracao = tempo_base + (15 if horario_de_pico else 0)

    return TempoDeTrajeto(
        origem=origem,
        destino=destino,
        saida=saida_local,
        chegada_estimada=saida_local + timedelta(minutes=duracao),
        duracao_minutos=duracao,
    )
