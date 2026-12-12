"""API do assistente de viagens do Vale do Aço."""

from fastapi import FastAPI

from seller.catalogo import ATRACOES, Catalogo
from seller.ofertas import OFERTAS, CatalogoOfertas

app = FastAPI(
    title="Viagens no Vale do Aço",
    description=(
        "Demonstração educacional de Agentic Payments. "
        "Programação, preços, vagas e trajetos serão simulados."
    ),
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/catalogo/atracoes", response_model=Catalogo)
def listar_atracoes() -> Catalogo:
    return Catalogo(atracoes=ATRACOES)


@app.get("/catalogo/ofertas", response_model=CatalogoOfertas)
def listar_ofertas() -> CatalogoOfertas:
    return CatalogoOfertas(ofertas=OFERTAS)
