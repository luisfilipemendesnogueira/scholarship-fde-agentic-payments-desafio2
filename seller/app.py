"""API do assistente de viagens do Vale do Aço."""

import os
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from x402.server_base import FacilitatorClient

from seller.agenda import Agenda, consultar_agenda
from seller.catalogo import ATRACOES, Catalogo
from seller.ofertas import OFERTAS, CatalogoOfertas
from seller.pagamentos import configurar_pagamentos


def criar_app(
    destinatario: str | None = None,
    facilitador: FacilitatorClient | None = None,
) -> FastAPI:
    aplicacao = FastAPI(
        title="Viagens no Vale do Aço",
        description=(
            "Demonstração educacional de Agentic Payments. "
            "Programação, preços, vagas e trajetos serão simulados."
        ),
        version="0.1.0",
    )

    if destinatario is not None:
        configurar_pagamentos(aplicacao, destinatario, facilitador)

    @aplicacao.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @aplicacao.get("/catalogo/atracoes", response_model=Catalogo)
    def listar_atracoes() -> Catalogo:
        return Catalogo(atracoes=ATRACOES)

    @aplicacao.get("/catalogo/ofertas", response_model=CatalogoOfertas)
    def listar_ofertas() -> CatalogoOfertas:
        return CatalogoOfertas(ofertas=OFERTAS)

    @aplicacao.get("/agenda/cotacoes", response_model=Agenda)
    def obter_agenda(
        data_visita: Annotated[date, Query(alias="data")],
    ) -> Agenda:
        if destinatario is None:
            raise HTTPException(
                status_code=503,
                detail="Pagamento ainda não configurado.",
            )

        return consultar_agenda(data_visita)

    return aplicacao


app = criar_app(destinatario=os.getenv("SELLER_ADDRESS"))
