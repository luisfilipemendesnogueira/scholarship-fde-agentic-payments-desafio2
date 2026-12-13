"""Configurações controladas pelo backend, fora dos argumentos do modelo."""

import os
from urllib.parse import urlsplit


def url_do_seller(rota: str) -> str:
    base = os.environ.get("SELLER_URL", "http://127.0.0.1:8000")
    partes = urlsplit(base)

    if (
        partes.scheme not in {"http", "https"}
        or not partes.hostname
        or partes.username is not None
        or partes.password is not None
        or partes.query
        or partes.fragment
        or partes.path not in {"", "/"}
    ):
        raise ValueError("SELLER_URL precisa conter somente a origem do seller.")

    if partes.scheme == "http" and partes.hostname not in {
        "127.0.0.1",
        "localhost",
        "::1",
    }:
        raise ValueError("O seller remoto precisa utilizar HTTPS.")

    if not rota.startswith("/") or rota.startswith("//"):
        raise ValueError("Rota do seller inválida.")

    return base.rstrip("/") + rota
