"""Programação simulada vendida pelo serviço de agenda."""

from datetime import date, time
from decimal import Decimal

from pydantic import BaseModel, Field

from seller.catalogos.programacao import consultar_programacao


class SessaoAgenda(BaseModel):
    atracao_id: str
    atividade: str
    horario: time
    duracao_minutos: int = Field(gt=0)
    preco_referencia_brl: Decimal = Field(ge=0)


class Agenda(BaseModel):
    data: date
    dados_simulados: bool = True
    sessoes: tuple[SessaoAgenda, ...]


def consultar_agenda(data_visita: date) -> Agenda:
    """Retorna a programação fictícia para a data solicitada."""
    return Agenda(
        data=data_visita,
        sessoes=tuple(
            SessaoAgenda(
                atracao_id=p.atracao_id,
                atividade=p.atividade,
                horario=horario,
                duracao_minutos=p.duracao_minutos,
                preco_referencia_brl=p.preco_referencia_brl,
            )
            for p in consultar_programacao(data_visita)
            for horario in p.horarios
        ),
    )
