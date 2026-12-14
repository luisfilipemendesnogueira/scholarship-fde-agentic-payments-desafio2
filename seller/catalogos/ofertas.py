"""Descrições públicas dos serviços vendidos pela API."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from seller.servicos.mobilidade import TEMPOS_BASE


class Oferta(BaseModel):
    id: str
    nome: str
    metodo: Literal["GET"]
    rota: str
    preco_usdc: Decimal = Field(gt=0)
    moeda: Literal["USDC"] = "USDC"
    rede: Literal["eip155:84532"] = "eip155:84532"
    cobertura: str
    atualizacao: str
    dados_simulados: bool = True
    disponivel: bool = False
    trajetos: tuple[tuple[str, str], ...] = ()


class CatalogoOfertas(BaseModel):
    ofertas: tuple[Oferta, ...]


OFERTAS: tuple[Oferta, ...] = (
    Oferta(
        id="agenda",
        nome="Agenda de atrações",
        metodo="GET",
        rota="/agenda/cotacoes",
        preco_usdc=Decimal("0.01"),
        cobertura=(
            "Sessões simuladas do espetáculo de demonstração do Centro Cultural "
            "Usiminas por data, com preços de referência. Não confirma vagas atuais."
        ),
        atualizacao="Programação simulada com atualização diária.",
    ),
    Oferta(
        id="bilheteria",
        nome="Bilheteria de atrações",
        metodo="GET",
        rota="/bilheteria/cotacoes",
        preco_usdc=Decimal("0.03"),
        cobertura=(
            "Preço final por pessoa, horários e vagas simuladas das sessões "
            "do espetáculo de demonstração do Centro Cultural Usiminas."
        ),
        atualizacao="Disponibilidade simulada consultada no momento da requisição.",
    ),
    Oferta(
        id="mobilidade",
        trajetos=tuple(TEMPOS_BASE),
        nome="Tempo de trajeto",
        metodo="GET",
        rota="/mobilidade/tempo-de-trajeto",
        preco_usdc=Decimal("0.02"),
        cobertura=(
            "Estimativas simuladas de carro, ônibus, a pé e bicicleta nos dois "
            "sentidos entre Parque Ipanema "
            "e Centro Cultural Usiminas; Parque das Cachoeiras e Centro Cultural "
            "Usiminas; Centro Cultural Usiminas e Centro Cultural Aperam. "
            "Considera o horário local de saída. Cada consulta cobre um meio "
            "de transporte e custa 0,02 USDC de teste."
        ),
        atualizacao="Estimativa simulada conforme o horário de saída solicitado.",
    ),
)
