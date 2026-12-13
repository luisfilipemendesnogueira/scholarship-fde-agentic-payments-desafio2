"""Serviços e preços autorizados pelo backend."""

from enum import Enum


class ServicoPago(Enum):
    AGENDA = ("/agenda/cotacoes", 10_000)
    BILHETERIA = ("/bilheteria/cotacoes", 30_000)
    MOBILIDADE = ("/mobilidade/tempo-de-trajeto", 20_000)

    @property
    def rota(self) -> str:
        return str(self.value[0])

    @property
    def preco_unidades(self) -> int:
        return int(self.value[1])
