import pytest

from buyer.configuracao import url_do_seller


def test_sem_configuracao_utiliza_seller_local(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SELLER_URL", raising=False)

    assert url_do_seller("/health") == "http://127.0.0.1:8000/health"


@pytest.mark.parametrize(
    "base",
    [
        "https://seller.example",
        "https://seller.example/",
    ],
)
def test_utiliza_origem_remota_configurada(
    monkeypatch: pytest.MonkeyPatch,
    base: str,
) -> None:
    monkeypatch.setenv("SELLER_URL", base)

    assert url_do_seller("/agenda/cotacoes") == ("https://seller.example/agenda/cotacoes")


@pytest.mark.parametrize(
    "base",
    [
        "",
        "http://seller.example",
        "ftp://seller.example",
        "https://usuario:senha@seller.example",
        "https://seller.example?destino=outro",
        "https://seller.example#fragmento",
        "https://seller.example/caminho",
    ],
)
def test_rejeita_configuracao_invalida(
    monkeypatch: pytest.MonkeyPatch,
    base: str,
) -> None:
    monkeypatch.setenv("SELLER_URL", base)

    with pytest.raises(ValueError):
        url_do_seller("/health")


@pytest.mark.parametrize("rota", ["health", "//outro.example/health"])
def test_rejeita_rota_invalida(
    monkeypatch: pytest.MonkeyPatch,
    rota: str,
) -> None:
    monkeypatch.delenv("SELLER_URL", raising=False)

    with pytest.raises(ValueError, match="Rota"):
        url_do_seller(rota)
