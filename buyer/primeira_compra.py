"""Execução manual da primeira compra em Base Sepolia."""

import argparse
import json
from datetime import date
from decimal import Decimal
from time import sleep

import httpx
from eth_utils.crypto import keccak
from hexbytes import HexBytes
from web3 import Web3
from web3.exceptions import TransactionNotFound

from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import BUYER, SELLER, USDC, AssinadorKMS, ChaveKMS
from buyer.pagamentos.compra import comprar_agenda

CHAVE_BUYER = "arn:aws:kms:us-east-1:631570928305:key/aead7029-c5af-4624-b67e-4e072995c605"

ABI_SALDO = [
    {
        "type": "function",
        "name": "balanceOf",
        "stateMutability": "view",
        "inputs": [{"name": "account", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    }
]


def confirmar_transferencia(web3: Web3, transacao: str, valor: int) -> None:
    for tentativa in range(4):
        try:
            recibo = web3.eth.get_transaction_receipt(HexBytes(transacao))
            break
        except TransactionNotFound:
            if tentativa == 3:
                raise
            sleep(1)

    if recibo["status"] != 1:
        raise ValueError("A transação falhou na blockchain.")

    evento_transferencia = keccak(text="Transfer(address,address,uint256)")
    origem = bytes.fromhex(BUYER[2:]).rjust(32, b"\x00")
    destino = bytes.fromhex(SELLER[2:]).rjust(32, b"\x00")

    for evento in recibo["logs"]:
        topicos = evento["topics"]

        if (
            evento["address"].lower() == USDC.lower()
            and len(topicos) == 3
            and bytes(topicos[0]) == evento_transferencia
            and bytes(topicos[1]) == origem
            and bytes(topicos[2]) == destino
            and int.from_bytes(bytes(evento["data"]), "big") == valor
        ):
            return

    raise ValueError("O recibo não contém a transferência de USDC esperada.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compra uma consulta da agenda.")
    parser.add_argument("--data", type=date.fromisoformat, required=True)
    parser.add_argument("--teto", default="0.05")
    argumentos = parser.parse_args()

    teto_decimal = Decimal(argumentos.teto)

    if not teto_decimal.is_finite() or teto_decimal < 0:
        raise ValueError("Teto inválido.")

    teto_unidades = teto_decimal * Decimal(1_000_000)

    if teto_unidades != teto_unidades.to_integral_value():
        raise ValueError("Use no máximo seis casas decimais no teto.")

    orcamento = Orcamento(int(teto_unidades))

    if teto_decimal == 0:
        print(
            json.dumps(
                {
                    "status": "compras_desativadas",
                    "orcamento": orcamento.estado(),
                },
                indent=2,
            )
        )
        return

    try:
        web3 = Web3(
            Web3.HTTPProvider(
                "https://sepolia.base.org",
                request_kwargs={"timeout": 30},
            )
        )

        if web3.eth.chain_id != 84532:
            raise ValueError("RPC conectado à rede incorreta.")

        token = web3.eth.contract(
            address=Web3.to_checksum_address(USDC),
            abi=ABI_SALDO,
        )
        saldo = token.functions.balanceOf(BUYER).call()

        if saldo < 10_000:
            raise ValueError("Saldo da carteira insuficiente.")

        chave = ChaveKMS("desafio2-pagamento", CHAVE_BUYER)
        assinador = AssinadorKMS(chave, orcamento)

        with httpx.Client(timeout=120, follow_redirects=False) as http:
            resultado = comprar_agenda(
                http,
                assinador,
                orcamento,
                argumentos.data,
                lambda transacao, valor: confirmar_transferencia(web3, transacao, valor),
            )

        print(json.dumps(resultado, ensure_ascii=False, indent=2))

    except Exception as erro:
        print(
            json.dumps(
                {
                    "status": "execucao_interrompida",
                    "tipo_erro": type(erro).__name__,
                    "detalhe": str(erro),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        raise SystemExit(1) from None

    finally:
        print(
            json.dumps(
                {
                    "orcamento": orcamento.estado(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
