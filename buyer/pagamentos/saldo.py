"""Consulta pública e somente leitura do USDC da carteira compartilhada da demo."""

import re
from datetime import UTC, datetime
from typing import Any

import httpx

from buyer.pagamentos.assinatura import BUYER, REDE, USDC

RPC = "https://sepolia.base.org"


def consultar_saldo() -> dict[str, Any]:
    # Não recebe endereço, rede ou URL do usuário e não cria clientes KMS/Bedrock.
    with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as cliente:
        rede = cliente.post(
            RPC,
            json={"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []},
        )
        rede.raise_for_status()
        dados_rede = rede.json()
        if (
            dados_rede.get("jsonrpc") != "2.0"
            or dados_rede.get("id") != 1
            or "error" in dados_rede
            or dados_rede.get("result") != hex(84532)
        ):
            raise ValueError("Rede do RPC incompatível.")

        # Seletor ERC-20 balanceOf(address), com o endereço público preenchido em 32 bytes.
        resposta = cliente.post(
            RPC,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "eth_call",
                "params": [
                    {"to": USDC, "data": "0x70a08231" + BUYER[2:].lower().rjust(64, "0")},
                    "latest",
                ],
            },
        )
        resposta.raise_for_status()
        dados = resposta.json()
        valor = dados.get("result")
        if (
            dados.get("jsonrpc") != "2.0"
            or dados.get("id") != 2
            or "error" in dados
            or not isinstance(valor, str)
            or re.fullmatch(r"0x[0-9a-fA-F]{64}", valor) is None
        ):
            raise ValueError("Resposta de saldo incompatível.")

    return {
        "endereco": BUYER,
        "rede": REDE,
        "ativo": USDC,
        "simbolo": "USDC",
        "decimais": 6,
        # String para não perder precisão no JSON/JavaScript.
        "saldo_unidades": str(int(valor, 16)),
        "consultado_em": datetime.now(UTC).isoformat(),
        "compartilhada": True,
    }
