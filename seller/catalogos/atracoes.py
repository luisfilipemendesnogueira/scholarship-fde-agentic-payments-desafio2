"""Catálogo inicial de atrações do Vale do Aço."""

from typing import Literal

from pydantic import BaseModel

type Cidade = Literal[
    "Ipatinga",
    "Coronel Fabriciano",
    "Timóteo",
    "Santana do Paraíso",
]

type Categoria = Literal["natureza", "cultura", "lazer"]


class Atracao(BaseModel):
    id: str
    nome: str
    cidade: Cidade
    categoria: Categoria
    descricao: str = ""


class Catalogo(BaseModel):
    atracoes: tuple[Atracao, ...]


ATRACOES: tuple[Atracao, ...] = (
    Atracao(
        id="usipa",
        nome="Usipa — CEBUS e atividades educativas",
        cidade="Ipatinga",
        categoria="lazer",
        descricao="Programação fictícia de natureza, educação e tecnologia. "
        "Inclui atividades inspiradas na Expo Usipa, sem representar uma edição real da feira.",
    ),
    Atracao(
        id="parque-ipanema",
        nome="Parque Ipanema",
        cidade="Ipatinga",
        categoria="natureza",
        descricao="Passeio livre e gratuito, sem ingresso ou duração obrigatória. "
        "O visitante informa quanto tempo deseja ficar.",
    ),
    Atracao(
        id="centro-cultural-usiminas",
        nome="Centro Cultural Usiminas",
        cidade="Ipatinga",
        categoria="cultura",
    ),
    Atracao(
        id="parque-das-cachoeiras",
        nome="Parque das Cachoeiras",
        cidade="Ipatinga",
        categoria="lazer",
    ),
    Atracao(
        id="serra-dos-cocais",
        nome="Serra dos Cocais",
        cidade="Coronel Fabriciano",
        categoria="natureza",
    ),
    Atracao(
        id="centro-cultural-aperam",
        nome="Centro Cultural da Fundação Aperam Acesita",
        cidade="Timóteo",
        categoria="cultura",
    ),
    Atracao(
        id="pico-ana-moura",
        nome="Pico do Ana Moura",
        cidade="Timóteo",
        categoria="natureza",
    ),
    Atracao(
        id="cachoeira-bela-vista",
        nome="Cachoeira Bela Vista",
        cidade="Santana do Paraíso",
        categoria="natureza",
    ),
    Atracao(
        id="tijota",
        nome="Tijota Park Hotel Fazenda",
        cidade="Santana do Paraíso",
        categoria="lazer",
    ),
)
