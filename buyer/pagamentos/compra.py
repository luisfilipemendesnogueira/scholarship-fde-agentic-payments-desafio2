"""Cliente x402 para os serviços autorizados pelo backend."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from x402 import x402ClientSync
from x402.http.x402_http_client import x402HTTPClientSync
from x402.mechanisms.evm.exact import register_exact_evm_client
from x402.schemas import PaymentRequired

from buyer.configuracao import url_do_seller
from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.pagamentos.assinatura import REDE, AssinadorKMS, validar_oferta
from buyer.pagamentos.diagnostico_pagamento import diagnosticar_recusa
from buyer.pagamentos.servicos import ServicoPago


def comprar_recurso(
    http: httpx.Client,
    assinador: AssinadorKMS,
    orcamento: OrcamentoDaTarefa,
    parametros: dict[str, str],
    confirmar_transferencia: Callable[[str, int], None],
) -> dict[str, Any]:
    if assinador.orcamento is not orcamento:
        raise ValueError("O assinador e a compra precisam usar o mesmo orçamento.")

    if assinador.reserva is not None:
        raise ValueError("Este assinador já foi utilizado em uma compra.")

    servico = assinador.servico
    preco = servico.preco_unidades

    if orcamento.estado()["disponivel_unidades"] < preco:
        raise ValueError("Teto insuficiente: compra bloqueada antes da assinatura.")

    cliente = x402ClientSync()
    register_exact_evm_client(cliente, assinador, networks=REDE)
    cliente_http = x402HTTPClientSync(cliente)

    url = url_do_seller(servico.rota)

    resposta = http.get(
        url,
        params=parametros,
        follow_redirects=False,
    )

    if resposta.status_code != 402:
        raise ValueError(f"Esperávamos HTTP 402; recebemos {resposta.status_code}.")

    exigencia = cliente_http.get_payment_required_response(resposta.headers.get)

    if not isinstance(exigencia, PaymentRequired) or exigencia.x402_version != 2:
        raise ValueError("Apenas x402 v2 é permitido.")

    if len(exigencia.accepts) != 1:
        raise ValueError("O serviço deve anunciar exatamente uma oferta.")

    validar_oferta(exigencia.accepts[0], servico)

    pagamento = cliente.create_payment_payload(exigencia)
    cabecalhos = cliente_http.encode_payment_signature_header(pagamento)

    resposta_paga = http.get(
        url,
        params=parametros,
        headers=cabecalhos,
        follow_redirects=False,
    )

    if resposta_paga.status_code >= 400:
        raise diagnosticar_recusa(
            resposta_paga,
            cliente_http,
            servico.name.lower(),
        )

    liquidacao = cliente_http.get_payment_settle_response(resposta_paga.headers.get)

    if not liquidacao.success or liquidacao.network != REDE:
        raise ValueError("Liquidação não confirmada pelo seller.")

    confirmar_transferencia(liquidacao.transaction, preco)

    if assinador.reserva is None:
        raise ValueError("Compra sem reserva de orçamento.")

    orcamento.confirmar(assinador.reserva)

    resposta_paga.raise_for_status()

    return {
        "status": "compra_confirmada",
        "servico": servico.name.lower(),
        "pedido": parametros,
        "http_inicial": resposta.status_code,
        "http_final": resposta_paga.status_code,
        "transacao": liquidacao.transaction,
        "explorador": ("https://base-sepolia.blockscout.com/tx/" + liquidacao.transaction),
        "gasto_usdc_teste": format(
            Decimal(preco) / Decimal(1_000_000),
            ".2f",
        ),
        "dados_recebidos": resposta_paga.json(),
    }


def comprar_agenda(
    http: httpx.Client,
    assinador: AssinadorKMS,
    orcamento: OrcamentoDaTarefa,
    data_visita: date,
    confirmar_transferencia: Callable[[str, int], None],
) -> dict[str, Any]:
    """Mantém compatibilidade com o comando da primeira compra."""
    if assinador.servico is not ServicoPago.AGENDA:
        raise ValueError("Este comando exige o serviço de agenda.")

    return comprar_recurso(
        http,
        assinador,
        orcamento,
        {"data": data_visita.isoformat()},
        confirmar_transferencia,
    )
