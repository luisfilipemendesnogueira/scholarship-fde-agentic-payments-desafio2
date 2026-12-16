"""Estimativas simuladas de deslocamento por meio de transporte."""

from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from seller.catalogos.atracoes import ATRACOES

FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")

type MeioTransporte = Literal["carro", "onibus", "a_pe", "bicicleta"]

# Valores fictícios em minutos, sem consulta a mapas ou trânsito real.
TEMPOS_BASE: dict[tuple[str, str], dict[MeioTransporte, int]] = {
    ("usipa", "centro-cultural-usiminas"): {
        "carro": 15,
        "onibus": 30,
        "a_pe": 60,
        "bicicleta": 25,
    },
    ("usipa", "centro-cultural-aperam"): {
        "carro": 35,
        "onibus": 65,
        "a_pe": 140,
        "bicicleta": 55,
    },
    ("usipa", "parque-ipanema"): {
        "carro": 20,
        "onibus": 40,
        "a_pe": 80,
        "bicicleta": 30,
    },
    ("parque-ipanema", "centro-cultural-usiminas"): {
        "carro": 15,
        "onibus": 35,
        "a_pe": 60,
        "bicicleta": 25,
    },
    ("parque-das-cachoeiras", "centro-cultural-usiminas"): {
        "carro": 45,
        "onibus": 75,
        "a_pe": 180,
        "bicicleta": 65,
    },
    ("centro-cultural-usiminas", "centro-cultural-aperam"): {
        "carro": 40,
        "onibus": 70,
        "a_pe": 150,
        "bicicleta": 60,
    },
}

ATRASO_PICO: dict[MeioTransporte, int] = {
    "carro": 15,
    "onibus": 20,
    "a_pe": 0,
    "bicicleta": 0,
}


class TempoDeTrajeto(BaseModel):
    origem: str
    destino: str
    meio: MeioTransporte = "carro"
    saida: datetime
    chegada_estimada: datetime
    duracao_minutos: int = Field(ge=0)
    dados_simulados: bool = True


def consultar_trajeto(
    origem: str,
    destino: str,
    saida: datetime,
    meio: MeioTransporte = "carro",
) -> TempoDeTrajeto:
    """Calcula um trajeto cadastrado usando regras fictícias."""
    if meio not in ATRASO_PICO:
        raise ValueError("Meio de transporte não suportado.")

    if saida.tzinfo is None or saida.utcoffset() is None:
        raise ValueError("Informe o horário de saída com fuso.")

    ids_conhecidos = {atracao.id for atracao in ATRACOES}

    if origem not in ids_conhecidos or destino not in ids_conhecidos:
        raise ValueError("Atração não cadastrada.")

    saida_local = saida.astimezone(FUSO_LOCAL)

    if origem == destino:
        duracao = 0
    else:
        tempos = TEMPOS_BASE.get((origem, destino))

        if tempos is None:
            tempos = TEMPOS_BASE.get((destino, origem))

        if tempos is None:
            raise ValueError("Trajeto não cadastrado.")

        horario_de_pico = 7 <= saida_local.hour < 9 or 17 <= saida_local.hour < 19

        duracao = tempos[meio] + (ATRASO_PICO[meio] if horario_de_pico else 0)

    return TempoDeTrajeto(
        origem=origem,
        destino=destino,
        meio=meio,
        saida=saida_local,
        chegada_estimada=saida_local + timedelta(minutes=duracao),
        duracao_minutos=duracao,
    )
