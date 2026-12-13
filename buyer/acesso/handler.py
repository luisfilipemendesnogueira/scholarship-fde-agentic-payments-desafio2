"""Rota de sessão atrás do autorizador JWT do API Gateway."""

import json
import os
from typing import Any


def handler(
    event: dict[str, Any],
    context: object,
) -> dict[str, Any]:
    cliente_esperado = os.environ.get("COGNITO_CLIENT_ID")
    emissor_esperado = os.environ.get("COGNITO_ISSUER")

    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})

    autorizado = (
        bool(cliente_esperado)
        and bool(emissor_esperado)
        and claims.get("token_use") == "access"
        and claims.get("client_id") == cliente_esperado
        and claims.get("iss") == emissor_esperado
        and isinstance(claims.get("sub"), str)
        and bool(claims["sub"].strip())
    )

    if not autorizado:
        return {
            "statusCode": 401,
            "headers": {
                "Content-Type": "application/json",
                "Cache-Control": "no-store",
            },
            "body": json.dumps({"erro": "Não autorizado."}),
        }

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(
            {
                "autenticado": True,
                "usuario_id": claims["sub"],
            }
        ),
    }
