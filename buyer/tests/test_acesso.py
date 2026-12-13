import json
from typing import Any

import pytest

from buyer.acesso.handler import handler

CLIENTE = "cliente-de-teste"
EMISSOR = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_teste"


@pytest.fixture(autouse=True)
def configurar_ambiente(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COGNITO_CLIENT_ID", CLIENTE)
    monkeypatch.setenv("COGNITO_ISSUER", EMISSOR)


def evento_autorizado() -> dict[str, Any]:
    return {
        "requestContext": {
            "authorizer": {
                "jwt": {
                    "claims": {
                        "token_use": "access",
                        "client_id": CLIENTE,
                        "iss": EMISSOR,
                        "sub": "usuario-convidado",
                    }
                }
            }
        }
    }


def test_sem_contexto_autenticado_retorna_401() -> None:
    resposta = handler({}, None)

    assert resposta["statusCode"] == 401


def test_sessao_autenticada_identifica_usuario() -> None:
    resposta = handler(evento_autorizado(), None)

    assert resposta["statusCode"] == 200
    assert json.loads(resposta["body"]) == {
        "autenticado": True,
        "usuario_id": "usuario-convidado",
    }
    assert resposta["headers"]["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("token_use", "id"),
        ("client_id", "outro-cliente"),
        ("iss", "https://emissor-incorreto.example"),
        ("sub", ""),
    ],
)
def test_rejeita_contexto_incompativel(
    campo: str,
    valor: str,
) -> None:
    evento = evento_autorizado()
    evento["requestContext"]["authorizer"]["jwt"]["claims"][campo] = valor

    assert handler(evento, None)["statusCode"] == 401


def test_configuracao_ausente_mantem_acesso_fechado(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("COGNITO_CLIENT_ID")

    assert handler(evento_autorizado(), None)["statusCode"] == 401
