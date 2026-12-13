"""Entrada do seller para eventos HTTP do API Gateway."""

from urllib.parse import quote

from fastapi import FastAPI
from mangum import Mangum
from starlette.types import Receive, Scope, Send

from seller.app import app


def criar_handler(aplicacao: FastAPI) -> Mangum:
    async def adaptar_caminho(scope: Scope, receive: Receive, send: Send) -> None:
        # Mangum não preenche raw_path, utilizado pelo middleware x402.
        if scope["type"] == "http" and scope.get("raw_path") is None:
            evento = scope.get("aws.event", {})
            caminho = evento.get("rawPath")
            if isinstance(caminho, str):
                scope["raw_path"] = quote(caminho, safe="/%").encode("ascii")
            else:
                scope["raw_path"] = quote(scope["path"], safe="/").encode("ascii")
        await aplicacao(scope, receive, send)

    return Mangum(adaptar_caminho, lifespan="off")


handler = criar_handler(app)
