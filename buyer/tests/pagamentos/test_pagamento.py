import base64
import json
from datetime import date
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from eth_account import Account
from eth_account.messages import encode_typed_data
from x402 import x402ClientSync
from x402.mechanisms.evm.exact import register_exact_evm_client
from x402.schemas import PaymentRequired, PaymentRequirements

from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import (
    REDE,
    SELLER,
    USDC,
    AssinadorKMS,
    validar_oferta,
)
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.compra import comprar_agenda


class ChaveSimulada:
    def __init__(self) -> None:
        self._chave = ec.generate_private_key(ec.SECP256K1())
        self.assinaturas = 0

    def chave_publica(self) -> bytes:
        return self._chave.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def assinar_digest(self, digest: bytes) -> bytes:
        self.assinaturas += 1
        return self._chave.sign(
            digest,
            ec.ECDSA(utils.Prehashed(hashes.SHA256())),
        )


def oferta_agenda() -> PaymentRequirements:
    return PaymentRequirements(
        scheme="exact",
        network=REDE,
        asset=USDC,
        amount="10000",
        pay_to=SELLER,
        max_timeout_seconds=300,
        extra={"name": "USDC", "version": "2"},
    )


def preparar(
    teto: int = 50_000,
) -> tuple[ChaveSimulada, Orcamento, AssinadorKMS]:
    chave = ChaveSimulada()
    orcamento = Orcamento(teto)
    endereco = endereco_da_chave_publica(chave.chave_publica())
    assinador = AssinadorKMS(chave, orcamento, endereco_esperado=endereco)
    return chave, orcamento, assinador


def criar_pagamento(assinador: AssinadorKMS) -> dict[str, Any]:
    cliente = x402ClientSync()
    register_exact_evm_client(cliente, assinador, networks=REDE)
    exigencia = PaymentRequired(accepts=[oferta_agenda()])
    return cliente.create_payment_payload(exigencia).model_dump(by_alias=True)


def cabecalho(dados: dict[str, Any]) -> str:
    return base64.b64encode(json.dumps(dados).encode()).decode()


@pytest.mark.parametrize("teto", [0, 9_999])
def test_teto_insuficiente_bloqueia_antes_da_assinatura(teto: int) -> None:
    chave, orcamento, assinador = preparar(teto)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        criar_pagamento(assinador)

    assert chave.assinaturas == 0
    assert orcamento.estado()["reservado_unidades"] == 0


def test_reservas_pendentes_tambem_consumem_orcamento() -> None:
    orcamento = Orcamento(50_000)
    orcamento.reservar(30_000)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        orcamento.reservar(30_000)

    assert orcamento.estado()["disponivel_unidades"] == 20_000


def test_gasto_confirmado_impede_consulta_adicional() -> None:
    orcamento = Orcamento(30_000)
    reserva = orcamento.reservar(30_000)
    orcamento.confirmar(reserva)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        orcamento.reservar(20_000)

    assert orcamento.estado()["gasto_confirmado_unidades"] == 30_000


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("network", "eip155:8453"),
        ("asset", "0x1111111111111111111111111111111111111111"),
        ("pay_to", "0x1111111111111111111111111111111111111111"),
        ("amount", "30000"),
        ("scheme", "upto"),
    ],
)
def test_rejeita_oferta_fora_da_politica(campo: str, valor: str) -> None:
    dados = oferta_agenda().model_dump(by_alias=False)
    dados[campo] = valor

    with pytest.raises(ValueError):
        validar_oferta(PaymentRequirements.model_validate(dados))


def test_assinatura_pode_ser_verificada_por_outra_biblioteca() -> None:
    chave, orcamento, assinador = preparar()
    pagamento = criar_pagamento(assinador)
    payload = pagamento["payload"]
    autorizacao = payload["authorization"]

    mensagem = {
        "from": autorizacao["from"],
        "to": autorizacao["to"],
        "value": int(autorizacao["value"]),
        "validAfter": int(autorizacao["validAfter"]),
        "validBefore": int(autorizacao["validBefore"]),
        "nonce": bytes.fromhex(autorizacao["nonce"].removeprefix("0x")),
    }

    tipos = {
        "TransferWithAuthorization": [
            {"name": "from", "type": "address"},
            {"name": "to", "type": "address"},
            {"name": "value", "type": "uint256"},
            {"name": "validAfter", "type": "uint256"},
            {"name": "validBefore", "type": "uint256"},
            {"name": "nonce", "type": "bytes32"},
        ]
    }

    mensagem_codificada = encode_typed_data(
        domain_data={
            "name": "USDC",
            "version": "2",
            "chainId": 84532,
            "verifyingContract": USDC,
        },
        message_types=tipos,
        message_data=mensagem,
    )

    recuperado = Account.recover_message(
        mensagem_codificada,
        signature=payload["signature"],
    )

    assert recuperado == assinador.address
    assert chave.assinaturas == 1
    assert orcamento.estado()["reservado_unidades"] == 10_000


@pytest.mark.parametrize("confirmacao_valida", [True, False])
def test_fluxo_http_confirma_gasto_so_apos_verificacao(
    confirmacao_valida: bool,
) -> None:
    chave, orcamento, assinador = preparar()
    requisicoes: list[httpx.Request] = []
    verificacoes: list[tuple[str, int]] = []
    transacao = "0x" + "12" * 32

    def responder(request: httpx.Request) -> httpx.Response:
        requisicoes.append(request)

        if len(requisicoes) == 1:
            exigencia = PaymentRequired(accepts=[oferta_agenda()])
            return httpx.Response(
                402,
                headers={
                    "PAYMENT-REQUIRED": cabecalho(
                        exigencia.model_dump(by_alias=True, exclude_none=True)
                    )
                },
                json={"error": "Payment required"},
            )

        assert "PAYMENT-SIGNATURE" in request.headers

        return httpx.Response(
            200,
            headers={
                "PAYMENT-RESPONSE": cabecalho(
                    {
                        "success": True,
                        "network": REDE,
                        "transaction": transacao,
                        "payer": assinador.address,
                    }
                )
            },
            json={"sessoes": [{"horario": "16:30:00"}]},
        )

    def verificar(hash_transacao: str, valor: int) -> None:
        verificacoes.append((hash_transacao, valor))

        if not confirmacao_valida:
            raise ValueError("Transferência não comprovada.")

    with httpx.Client(transport=httpx.MockTransport(responder)) as http:
        if confirmacao_valida:
            resultado = comprar_agenda(http, assinador, orcamento, date(2026, 12, 14), verificar)
            assert resultado["dados_recebidos"]["sessoes"][0]["horario"] == "16:30:00"
            assert orcamento.estado()["gasto_confirmado_unidades"] == 10_000
            assert orcamento.estado()["reservado_unidades"] == 0
        else:
            with pytest.raises(ValueError, match="Transferência não comprovada"):
                comprar_agenda(http, assinador, orcamento, date(2026, 12, 14), verificar)

            assert orcamento.estado()["gasto_confirmado_unidades"] == 0
            assert orcamento.estado()["reservado_unidades"] == 10_000

    assert len(requisicoes) == 2
    assert chave.assinaturas == 1
    assert verificacoes == [(transacao, 10_000)]
