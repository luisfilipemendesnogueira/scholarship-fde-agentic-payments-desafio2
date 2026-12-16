"""Base de programação fictícia; não representa a agenda real dos locais."""

from datetime import date, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class Programacao(BaseModel):
    model_config = ConfigDict(frozen=True)

    data: date
    atracao_id: str
    atividade: str
    horarios: tuple[time, time]
    duracao_minutos: int = Field(gt=0)
    preco_referencia_brl: Decimal = Field(ge=0)
    preco_final_brl: Decimal = Field(ge=0)
    vagas: tuple[int, int]


def _atividade(
    dia: int,
    local: str,
    nome: str,
    horarios: tuple[str, str],
    duracao: int,
    referencia: str,
    final: str,
    vagas: tuple[int, int],
) -> Programacao:
    return Programacao(
        data=date(2026, 12, dia),
        atracao_id=local,
        atividade=nome + " — demonstração fictícia",
        horarios=(time.fromisoformat(horarios[0]), time.fromisoformat(horarios[1])),
        duracao_minutos=duracao,
        preco_referencia_brl=Decimal(referencia),
        preco_final_brl=Decimal(final),
        vagas=vagas,
    )


USIMINAS = "centro-cultural-usiminas"
APERAM = "centro-cultural-aperam"
USIPA = "usipa"

# A data 14 preserva o cenário explícito da demonstração anterior.
# Sem cadastro na data solicitada, agenda e bilheteria retornam sessões vazias.
PROGRAMACAO = (
    _atividade(
        14, USIMINAS, "Espetáculo infantil", ("14:30", "16:30"), 90, "30.00", "32.00", (4, 8)
    ),
    _atividade(
        20, USIMINAS, "Espetáculo infantil", ("14:30", "16:30"), 90, "30.00", "32.00", (4, 8)
    ),
    _atividade(
        20,
        APERAM,
        "Exposição de fotografia regional",
        ("10:00", "14:00"),
        45,
        "0.00",
        "0.00",
        (10, 12),
    ),
    _atividade(
        20,
        USIPA,
        "Visita guiada ao zoológico — CEBUS",
        ("09:00", "11:00"),
        90,
        "20.00",
        "22.00",
        (5, 12),
    ),
    _atividade(
        21,
        USIMINAS,
        "Apresentação de música brasileira",
        ("18:00", "20:00"),
        120,
        "45.00",
        "48.00",
        (0, 10),
    ),
    _atividade(
        21, APERAM, "Espetáculo de dança", ("16:00", "19:00"), 60, "20.00", "22.00", (6, 12)
    ),
    _atividade(
        21,
        USIPA,
        "Mostra de tecnologia e inovação — inspirada na Expo Usipa",
        ("14:00", "16:00"),
        90,
        "0.00",
        "0.00",
        (0, 20),
    ),
    _atividade(22, USIMINAS, "Peça de teatro", ("15:00", "19:00"), 75, "35.00", "38.00", (6, 12)),
    _atividade(
        22,
        APERAM,
        "Oficina de artes para famílias",
        ("10:00", "14:00"),
        90,
        "15.00",
        "15.00",
        (3, 8),
    ),
    _atividade(
        22,
        USIPA,
        "Visita educativa sobre conservação da fauna — CEBUS",
        ("09:30", "14:00"),
        120,
        "25.00",
        "28.00",
        (4, 10),
    ),
    _atividade(
        23,
        USIMINAS,
        "Sessão de cinema infantil",
        ("14:00", "17:00"),
        100,
        "18.00",
        "20.00",
        (6, 12),
    ),
    _atividade(
        23,
        APERAM,
        "Apresentação musical acústica",
        ("18:30", "20:00"),
        75,
        "25.00",
        "28.00",
        (6, 12),
    ),
    _atividade(
        23,
        USIPA,
        "Oficina de tecnologia e sustentabilidade — inspirada na Expo Usipa",
        ("10:00", "15:00"),
        60,
        "10.00",
        "12.00",
        (6, 12),
    ),
    _atividade(
        24, USIMINAS, "Contação de histórias", ("10:00", "14:00"), 45, "0.00", "0.00", (6, 10)
    ),
    _atividade(
        24, APERAM, "Apresentação de coral", ("11:00", "15:00"), 60, "0.00", "0.00", (8, 12)
    ),
    _atividade(
        24,
        USIPA,
        "Oficina educativa sobre biodiversidade — CEBUS",
        ("09:00", "11:00"),
        60,
        "0.00",
        "0.00",
        (6, 10),
    ),
    _atividade(
        26,
        USIMINAS,
        "Musical para toda a família",
        ("15:00", "18:00"),
        105,
        "40.00",
        "44.00",
        (6, 12),
    ),
    _atividade(
        26, APERAM, "Espetáculo de comédia", ("17:00", "20:00"), 80, "30.00", "33.00", (6, 12)
    ),
    _atividade(
        26,
        USIPA,
        "Expedição de natureza e história — inspirada em visitas educativas",
        ("09:00", "13:00"),
        120,
        "25.00",
        "28.00",
        (8, 4),
    ),
)


def consultar_programacao(data_visita: date) -> tuple[Programacao, ...]:
    """Seleciona somente atividades cadastradas na data solicitada."""
    return tuple(p for p in PROGRAMACAO if p.data == data_visita)
