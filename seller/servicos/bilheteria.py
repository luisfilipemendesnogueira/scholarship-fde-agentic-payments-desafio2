"""Disponibilidade simulada vendida pelo serviço de bilheteria."""

from datetime import date, datetime, time, timezone
from decimal import Decimal

from pydantic import BaseModel, Field

from seller.catalogos.programacao import consultar_programacao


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
        sessoes=tuple(
            SessaoBilheteria(
                sessao_id=f"{p.atracao_id}-{p.data.isoformat()}-{horario:%H%M}",
                atracao_id=p.atracao_id,
                atividade=p.atividade,
                horario=horario,
                duracao_minutos=p.duracao_minutos,
                preco_final_brl=p.preco_final_brl,
                vagas_disponiveis=vagas,
            )
            for p in consultar_programacao(data_visita)
            for horario, vagas in zip(p.horarios, p.vagas, strict=True)
        ),
    )
