"""Execução do agente no worker, com orçamento injetado."""

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import boto3
import httpx
from web3 import Web3

from buyer.agente.ferramentas import criar_ferramentas
from buyer.agente.loop import criar_agente, executar_agente
from buyer.agente.modelo import MODELO_ID, criar_modelo
from buyer.agente.planejamento import finalizar_relato
from buyer.agente.relato import aplicar_restricoes
from buyer.configuracao import url_do_seller
from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.pagamentos.assinatura import BUYER, USDC, AssinadorKMS, ChaveKMS
from buyer.pagamentos.servicos import ServicoPago
from buyer.primeira_compra import ABI_SALDO, CHAVE_BUYER, confirmar_transferencia


def sessao_pagamento(role_arn: str) -> boto3.Session:
    """Credenciais temporárias da role que a key policy autoriza a assinar."""
    origem = boto3.Session(region_name="us-east-1")
    sts = origem.client("sts")
    try:
        credenciais = sts.assume_role(
            RoleArn=role_arn,
            RoleSessionName="desafio2-worker",
            DurationSeconds=900,
        )["Credentials"]
    finally:
        sts.close()
    return boto3.Session(
        region_name="us-east-1",
        aws_access_key_id=credenciais["AccessKeyId"],
        aws_secret_access_key=credenciais["SecretAccessKey"],
        aws_session_token=credenciais["SessionToken"],
    )


def executar_pedido(
    pedido: str,
    orcamento: OrcamentoDaTarefa,
    *,
    perfil_modelo: str | None = None,
    perfil_pagamento: str | None = None,
    role_pagamento_arn: str | None = None,
    chave_buyer_arn: str = CHAVE_BUYER,
    ao_confirmar: Callable[[str, int], None] | None = None,
) -> dict[str, Any]:
    if not pedido.strip():
        raise ValueError("O pedido não pode estar vazio.")
    if perfil_pagamento is not None and role_pagamento_arn is not None:
        raise ValueError("Configure somente um modo de autenticação do pagamento.")
    url_do_seller("/health")  # Valida a configuração antes de qualquer inferência.
    compras: list[dict[str, Any]] = []
    bloqueios: list[dict[str, Any]] = []
    consultas: list[dict[str, Any]] = []
    comparacoes: list[str] = []
    recusas: list[str] = []
    web3 = Web3(Web3.HTTPProvider("https://sepolia.base.org", request_kwargs={"timeout": 30}))
    chave: ChaveKMS | None = None

    def criar_assinador(servico: ServicoPago) -> AssinadorKMS:
        nonlocal chave
        if orcamento.estado()["disponivel_unidades"] < servico.preco_unidades:
            raise ValueError("Teto insuficiente: compra bloqueada antes da assinatura.")
        if web3.eth.chain_id != 84532:
            raise ValueError("RPC conectado à rede incorreta.")
        token = web3.eth.contract(address=Web3.to_checksum_address(USDC), abi=ABI_SALDO)
        if token.functions.balanceOf(BUYER).call() < servico.preco_unidades:
            raise ValueError("Saldo de USDC da carteira insuficiente.")
        if chave is None:
            sessao = sessao_pagamento(role_pagamento_arn) if role_pagamento_arn else None
            chave = ChaveKMS(perfil_pagamento, chave_buyer_arn, sessao=sessao)
        return AssinadorKMS(chave, orcamento, servico=servico)

    def verificar(transacao: str, valor: int) -> None:
        confirmar_transferencia(web3, transacao, valor)
        if ao_confirmar is not None:
            ao_confirmar(transacao, valor)
        compras.append(
            {
                "transacao": transacao,
                "valor_usdc_teste": format(Decimal(valor) / Decimal(1_000_000), ".6f"),
                "explorador": "https://base-sepolia.blockscout.com/tx/" + transacao,
            }
        )

    modelo = criar_modelo(perfil_aws=perfil_modelo)
    try:
        with httpx.Client(timeout=120, follow_redirects=False) as http:
            ferramentas = criar_ferramentas(
                http,
                orcamento,
                criar_assinador,
                verificar,
                bloqueios=bloqueios,
                consultas=consultas,
                pedido=pedido,
                comparacoes=comparacoes,
                recusas=recusas,
            )
            agente = criar_agente(
                modelo,
                ferramentas,
                datetime.now(ZoneInfo("America/Sao_Paulo")).date(),
            )
            resultado = executar_agente(agente, pedido, orcamento)
        resultado.update(modelo=MODELO_ID, compras_confirmadas=compras, bloqueios_compra=bloqueios)
        aplicar_restricoes(resultado, bloqueios, consultas)
        finalizar_relato(resultado, pedido, comparacoes, recusas)
        return resultado
    finally:
        modelo.client.close()
        if chave is not None:
            chave.fechar()
