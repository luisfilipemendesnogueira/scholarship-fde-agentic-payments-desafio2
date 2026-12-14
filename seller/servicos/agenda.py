"""Programação simulada vendida pelo serviço de agenda."""

from datetime import date, time
from decimal import Decimal

from pydantic import BaseModel, Field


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
        sessoes=(
            SessaoAgenda(
                atracao_id="centro-cultural-usiminas",
                atividade="Espetáculo infantil — demonstração",
                horario=time(14, 30),
                duracao_minutos=90,
                preco_referencia_brl=Decimal("30.00"),
            ),
            SessaoAgenda(
                atracao_id="centro-cultural-usiminas",
                atividade="Espetáculo infantil — demonstração",
                horario=time(16, 30),
                duracao_minutos=90,
                preco_referencia_brl=Decimal("30.00"),
            ),
        ),
    )
