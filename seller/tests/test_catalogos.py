"""Verifica as respostas HTTP das rotas gratuitas."""

from fastapi.testclient import TestClient

from seller.app import app


def test_health_informa_que_api_esta_respondendo() -> None:
    with TestClient(app) as client:
        resposta = client.get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_catalogo_publico_contem_as_nove_atracoes() -> None:
    with TestClient(app) as client:
        resposta = client.get("/catalogo/atracoes")

    assert resposta.status_code == 200

    atracoes = resposta.json()["atracoes"]
    ids = [atracao["id"] for atracao in atracoes]

    assert len(ids) == 9
    assert set(ids) == {
        "usipa",
        "parque-ipanema",
        "centro-cultural-usiminas",
        "parque-das-cachoeiras",
        "serra-dos-cocais",
        "centro-cultural-aperam",
        "pico-ana-moura",
        "cachoeira-bela-vista",
        "tijota",
    }


def test_ofertas_publicas_informam_precos_rede_e_cobertura() -> None:
    with TestClient(app) as client:
        resposta = client.get("/catalogo/ofertas")

    assert resposta.status_code == 200

    ofertas = resposta.json()["ofertas"]

    assert len(ofertas) == 3
    assert {oferta["id"] for oferta in ofertas} == {
        "agenda",
        "bilheteria",
        "mobilidade",
    }

    precos_por_rota = {oferta["rota"]: oferta["preco_usdc"] for oferta in ofertas}

    assert precos_por_rota == {
        "/agenda/cotacoes": "0.01",
        "/bilheteria/cotacoes": "0.03",
        "/mobilidade/tempo-de-trajeto": "0.02",
    }

    for oferta in ofertas:
        assert oferta["metodo"] == "GET"
        assert oferta["moeda"] == "USDC"
        assert oferta["rede"] == "eip155:84532"
        assert oferta["dados_simulados"] is True
        assert oferta["cobertura"].strip()
        assert oferta["atualizacao"].strip()
