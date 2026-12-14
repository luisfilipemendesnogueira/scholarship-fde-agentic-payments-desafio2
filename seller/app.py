"""API do assistente de viagens do Vale do Aço."""

import os
from datetime import date, datetime
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from x402.server_base import FacilitatorClient

from seller.catalogos.atracoes import ATRACOES, Catalogo
from seller.catalogos.ofertas import OFERTAS, CatalogoOfertas
from seller.pagamentos import configurar_pagamentos
from seller.servicos.agenda import Agenda, consultar_agenda
from seller.servicos.bilheteria import Bilheteria, consultar_bilheteria
from seller.servicos.mobilidade import MeioTransporte, TempoDeTrajeto, consultar_trajeto


def criar_app(
    destinatario: str | None = None,
    facilitador: FacilitatorClient | None = None,
) -> FastAPI:
    aplicacao = FastAPI(
        title="Viagens no Vale do Aço",
        description=(
            "Demonstração educacional de Agentic Payments. "
            "Programação, preços, vagas e trajetos são simulados."
        ),
        version="0.1.0",
    )

    if destinatario is not None:
        configurar_pagamentos(aplicacao, destinatario, facilitador)

    def exigir_pagamento_configurado() -> None:
        if destinatario is None:
            raise HTTPException(
                status_code=503,
                detail="Pagamento ainda não configurado.",
            )

    @aplicacao.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @aplicacao.get("/catalogo/atracoes", response_model=Catalogo)
    def listar_atracoes() -> Catalogo:
        return Catalogo(atracoes=ATRACOES)

    @aplicacao.get("/catalogo/ofertas", response_model=CatalogoOfertas)
    def listar_ofertas() -> CatalogoOfertas:
        return CatalogoOfertas(
            ofertas=tuple(
                oferta.model_copy(update={"disponivel": destinatario is not None})
                for oferta in OFERTAS
            )
        )

    @aplicacao.get("/agenda/cotacoes", response_model=Agenda)
    def obter_agenda(
        data_visita: Annotated[date, Query(alias="data")],
    ) -> Agenda:
        exigir_pagamento_configurado()
        return consultar_agenda(data_visita)

    @aplicacao.get("/bilheteria/cotacoes", response_model=Bilheteria)
    def obter_bilheteria(
        data_visita: Annotated[date, Query(alias="data")],
    ) -> Bilheteria:
        exigir_pagamento_configurado()
        return consultar_bilheteria(data_visita)

    @aplicacao.get(
        "/mobilidade/tempo-de-trajeto",
        response_model=TempoDeTrajeto,
    )
    def obter_tempo_de_trajeto(
        origem: str,
        destino: str,
        saida: datetime,
        meio: MeioTransporte = "carro",
    ) -> TempoDeTrajeto:
        exigir_pagamento_configurado()

        try:
            return consultar_trajeto(origem, destino, saida, meio)
        except ValueError as erro:
            raise HTTPException(
                status_code=422,
                detail=str(erro),
            ) from erro

    return aplicacao


app = criar_app(destinatario=os.getenv("SELLER_ADDRESS"))
