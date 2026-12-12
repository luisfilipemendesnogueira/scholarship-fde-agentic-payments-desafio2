"""Descrições públicas dos serviços vendidos pela API."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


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
            "Programação e preços de referência por data para as experiências "
            "cadastradas no Vale do Aço. Não confirma vagas atuais."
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
            "Preço final, horário e vagas por sessão para as experiências "
            "cadastradas que exigem sessão ou reserva."
        ),
        atualizacao="Disponibilidade simulada consultada no momento da requisição.",
    ),
    Oferta(
        id="mobilidade",
        nome="Tempo de trajeto",
        metodo="GET",
        rota="/mobilidade/tempo-de-trajeto",
        preco_usdc=Decimal("0.02"),
        cobertura=(
            "Trajetos cadastrados entre as atrações do Vale do Aço, "
            "considerando horário de saída e transporte de carro."
        ),
        atualizacao="Estimativa simulada conforme o horário de saída solicitado.",
    ),
)
