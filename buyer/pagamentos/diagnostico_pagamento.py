"""Diagnóstico de recusa sem registrar cabeçalhos ou assinaturas."""

import logging
import re

import httpx
from x402.http.x402_http_client import x402HTTPClientSync

logger = logging.getLogger(__name__)


class PagamentoNaoConfirmado(ValueError):
    """Recusa com mensagem construída somente a partir de campos sanitizados."""


def diagnosticar_recusa(
    resposta: httpx.Response,
    cliente: x402HTTPClientSync,
    servico: str,
) -> PagamentoNaoConfirmado:
    fase = "resposta_http"
    motivo: str | None = None

    try:
        if resposta.headers.get("PAYMENT-RESPONSE") or resposta.headers.get("X-PAYMENT-RESPONSE"):
            fase = "liquidacao"
            liquidacao = cliente.get_payment_settle_response(resposta.headers.get)
            motivo = liquidacao.error_reason
        elif resposta.headers.get("PAYMENT-REQUIRED"):
            fase = "verificacao"
            exigencia = cliente.get_payment_required_response(resposta.headers.get)
            motivo = exigencia.error
    except ValueError:
        fase = "resposta_invalida"

    # Aceita somente códigos curtos; não publica mensagens livres do provedor.
    codigo = (
        motivo
        if isinstance(motivo, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,79}", motivo)
        else "motivo_nao_classificado"
    )

    logger.warning(
        "pagamento_nao_confirmado servico=%s http=%d fase=%s codigo=%s",
        servico,
        resposta.status_code,
        fase,
        codigo,
    )

    return PagamentoNaoConfirmado(
        f"Pagamento não confirmado: HTTP {resposta.status_code}; "
        f"fase={fase}; codigo={codigo}. "
        "A reserva permanece pendente; não repita a compra automaticamente."
    )
