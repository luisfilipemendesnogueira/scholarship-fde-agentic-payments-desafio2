"""Configuração da proteção x402 das rotas pagas."""

from eth_utils.address import is_address, to_checksum_address
from fastapi import FastAPI
from x402.http import FacilitatorConfig, HTTPFacilitatorClient, PaymentOption
from x402.http.middleware.fastapi import PaymentMiddlewareASGI
from x402.http.types import RouteConfig
from x402.mechanisms.evm.exact import register_exact_evm_server
from x402.schemas import AssetAmount
from x402.server import x402ResourceServer
from x402.server_base import FacilitatorClient

REDE = "eip155:84532"
USDC_BASE_SEPOLIA = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"


def configurar_pagamentos(
    app: FastAPI,
    destinatario: str,
    facilitador: FacilitatorClient | None = None,
) -> None:
    if not is_address(destinatario):
        raise ValueError("Endereço público do seller inválido.")

    cliente = facilitador
    if cliente is None:
        cliente = HTTPFacilitatorClient(FacilitatorConfig(url="https://x402.org/facilitator"))

    servidor = x402ResourceServer(cliente)
    register_exact_evm_server(servidor, networks=REDE)

    rotas = {
        "GET /agenda/cotacoes": RouteConfig(
            accepts=[
                PaymentOption(
                    scheme="exact",
                    pay_to=to_checksum_address(destinatario),
                    network=REDE,
                    price=AssetAmount(
                        amount="10000",
                        asset=USDC_BASE_SEPOLIA,
                        extra={"name": "USDC", "version": "2"},
                    ),
                )
            ],
            description="Programação simulada de atrações por data.",
            mime_type="application/json",
        )
    }

    app.add_middleware(
        PaymentMiddlewareASGI,
        routes=rotas,
        server=servidor,
    )
