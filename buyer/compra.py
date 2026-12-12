"""Cliente simples para uma compra da agenda via x402."""

from collections.abc import Callable
from datetime import date
from typing import Any

import httpx
from x402 import x402ClientSync
from x402.http.x402_http_client import x402HTTPClientSync
from x402.mechanisms.evm.exact import register_exact_evm_client
from x402.schemas import PaymentRequired

from buyer.assinatura import (
    PRECO_AGENDA,
    REDE,
    AssinadorKMS,
    validar_oferta,
)
from buyer.orcamento import Orcamento


def comprar_agenda(
    http: httpx.Client,
    assinador: AssinadorKMS,
    orcamento: Orcamento,
    data_visita: date,
    confirmar_transferencia: Callable[[str, int], None],
) -> dict[str, Any]:
    cliente = x402ClientSync()
    register_exact_evm_client(cliente, assinador, networks=REDE)
    cliente_http = x402HTTPClientSync(cliente)

    url = "http://127.0.0.1:8000/agenda/cotacoes"
    parametros = {"data": data_visita.isoformat()}

    resposta = http.get(url, params=parametros)

    if resposta.status_code != 402:
        raise ValueError(f"Esperávamos HTTP 402; recebemos {resposta.status_code}.")

    exigencia = cliente_http.get_payment_required_response(resposta.headers.get)

    if not isinstance(exigencia, PaymentRequired) or exigencia.x402_version != 2:
        raise ValueError("Apenas x402 v2 é permitido.")

    if len(exigencia.accepts) != 1:
        raise ValueError("A agenda deve anunciar exatamente uma oferta.")

    validar_oferta(exigencia.accepts[0])

    pagamento = cliente.create_payment_payload(exigencia)
    cabecalhos = cliente_http.encode_payment_signature_header(pagamento)

    resposta_paga = http.get(
        url,
        params=parametros,
        headers=cabecalhos,
    )

    liquidacao = cliente_http.get_payment_settle_response(resposta_paga.headers.get)

    if not liquidacao.success or liquidacao.network != REDE:
        raise ValueError("Liquidação não confirmada pelo seller.")

    confirmar_transferencia(liquidacao.transaction, PRECO_AGENDA)

    if assinador.reserva is None:
        raise ValueError("Compra sem reserva de orçamento.")

    orcamento.confirmar(assinador.reserva)

    resposta_paga.raise_for_status()

    return {
        "status": "compra_confirmada",
        "pedido": parametros,
        "http_inicial": resposta.status_code,
        "http_final": resposta_paga.status_code,
        "transacao": liquidacao.transaction,
        "explorador": ("https://base-sepolia.blockscout.com/tx/" + liquidacao.transaction),
        "gasto_usdc_teste": "0.01",
        "dados_recebidos": resposta_paga.json(),
    }
