"""Executa uma tarefa com o agente real e ferramentas x402."""

import argparse
import json
from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from web3 import Web3

from buyer.agente.ferramentas import criar_ferramentas
from buyer.agente.loop import criar_agente, executar_agente
from buyer.agente.modelo import MODELO_ID, criar_modelo
from buyer.agente.planejamento import finalizar_relato
from buyer.agente.relato import aplicar_restricoes
from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import BUYER, USDC, AssinadorKMS, ChaveKMS
from buyer.pagamentos.servicos import ServicoPago
from buyer.primeira_compra import (
    ABI_SALDO,
    CHAVE_BUYER,
    confirmar_transferencia,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de viagens do Vale do Aço.")
    parser.add_argument("--pedido", required=True)
    parser.add_argument("--teto", default="0.05")
    argumentos = parser.parse_args()

    if not argumentos.pedido.strip():
        raise ValueError("O pedido não pode estar vazio.")

    teto_decimal = Decimal(argumentos.teto)

    if not teto_decimal.is_finite() or teto_decimal < 0:
        raise ValueError("Teto inválido.")

    teto_unidades = teto_decimal * Decimal(1_000_000)

    if teto_unidades != teto_unidades.to_integral_value():
        raise ValueError("Use no máximo seis casas decimais no teto.")

    orcamento = Orcamento(int(teto_unidades))
    compras_confirmadas: list[dict[str, Any]] = []
    bloqueios: list[dict[str, Any]] = []
    consultas: list[dict[str, Any]] = []
    comparacoes: list[str] = []
    recusas: list[str] = []

    web3 = Web3(
        Web3.HTTPProvider(
            "https://sepolia.base.org",
            request_kwargs={"timeout": 30},
        )
    )

    chave: ChaveKMS | None = None

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        nonlocal chave

        if web3.eth.chain_id != 84532:
            raise ValueError("RPC conectado à rede incorreta.")

        token = web3.eth.contract(
            address=Web3.to_checksum_address(USDC),
            abi=ABI_SALDO,
        )
        saldo = token.functions.balanceOf(BUYER).call()

        if saldo < servico.preco_unidades:
            raise ValueError("Saldo de USDC da carteira insuficiente.")

        if chave is None:
            chave = ChaveKMS("desafio2-pagamento", CHAVE_BUYER)

        return AssinadorKMS(
            chave,
            orcamento,
            servico=servico,
        )

    def verificar_pagamento(transacao: str, valor: int) -> None:
        confirmar_transferencia(web3, transacao, valor)

        compras_confirmadas.append(
            {
                "transacao": transacao,
                "valor_usdc_teste": format(
                    Decimal(valor) / Decimal(1_000_000),
                    ".6f",
                ),
                "explorador": ("https://base-sepolia.blockscout.com/tx/" + transacao),
            }
        )

    modelo = criar_modelo(perfil_aws="luisfilipe")

    try:
        with httpx.Client(timeout=120, follow_redirects=False) as http:
            ferramentas = criar_ferramentas(
                http,
                orcamento,
                criar_assinador,
                verificar_pagamento,
                bloqueios=bloqueios,
                consultas=consultas,
                pedido=argumentos.pedido,
                comparacoes=comparacoes,
                recusas=recusas,
            )

            agente = criar_agente(
                modelo,
                ferramentas,
                datetime.now(ZoneInfo("America/Sao_Paulo")).date(),
            )

            resultado = executar_agente(
                agente,
                argumentos.pedido,
                orcamento,
            )

        resultado["modelo"] = MODELO_ID
        resultado["compras_confirmadas"] = compras_confirmadas
        resultado["bloqueios_compra"] = bloqueios
        aplicar_restricoes(resultado, bloqueios, consultas)
        finalizar_relato(resultado, argumentos.pedido, comparacoes, recusas)

        print(json.dumps(resultado, ensure_ascii=False, indent=2))

    except Exception as erro:
        print(
            json.dumps(
                {
                    "status": "execucao_interrompida",
                    "tipo_erro": type(erro).__name__,
                    "detalhe": str(erro),
                    "orcamento": orcamento.estado(),
                    "compras_confirmadas": compras_confirmadas,
                    "bloqueios_compra": bloqueios,
                },
                ensure_ascii=False,
                indent=2,
            )
        )

        raise SystemExit(1) from None

    finally:
        modelo.client.close()


if __name__ == "__main__":
    main()
