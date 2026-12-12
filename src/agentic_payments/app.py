"""API do assistente de viagens do Vale do Aço."""

from fastapi import FastAPI

from agentic_payments.catalogo import ATRACOES, Catalogo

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
