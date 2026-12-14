"""Disponibilidade simulada vendida pelo serviço de bilheteria."""

from datetime import date, datetime, time, timezone
from decimal import Decimal

from pydantic import BaseModel, Field


class SessaoBilheteria(BaseModel):
    sessao_id: str
    atracao_id: str
    atividade: str
    horario: time
    duracao_minutos: int = Field(gt=0)
    preco_final_brl: Decimal = Field(ge=0)
    vagas_disponiveis: int = Field(ge=0)


class Bilheteria(BaseModel):
    data: date
    consultado_em: datetime
    dados_simulados: bool = True
    sessoes: tuple[SessaoBilheteria, ...]


def consultar_bilheteria(data_visita: date) -> Bilheteria:
    """Retorna sessões e vagas fictícias para a data solicitada."""
    return Bilheteria(
        data=data_visita,
        consultado_em=datetime.now(timezone.utc),
        sessoes=(
            SessaoBilheteria(
                sessao_id="centro-cultural-usiminas-1430",
                atracao_id="centro-cultural-usiminas",
                atividade="Espetáculo infantil — demonstração",
                horario=time(14, 30),
                duracao_minutos=90,
                preco_final_brl=Decimal("32.00"),
                vagas_disponiveis=4,
            ),
            SessaoBilheteria(
                sessao_id="centro-cultural-usiminas-1630",
                atracao_id="centro-cultural-usiminas",
                atividade="Espetáculo infantil — demonstração",
                horario=time(16, 30),
                duracao_minutos=90,
                preco_final_brl=Decimal("32.00"),
                vagas_disponiveis=8,
            ),
        ),
    )
