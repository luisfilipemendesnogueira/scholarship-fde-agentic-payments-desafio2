"""Assinatura de pagamentos x402 com chave protegida pelo AWS KMS."""

import time
from typing import Any, Protocol

import boto3
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from eth_keys.constants import SECPK1_N
from eth_keys.datatypes import Signature
from eth_utils.address import to_checksum_address
from x402.mechanisms.evm.eip712 import hash_typed_data
from x402.mechanisms.evm.types import (
    AUTHORIZATION_TYPES,
    TypedDataDomain,
    TypedDataField,
)
from x402.schemas import PaymentRequirements

from buyer.orcamento.memoria import OrcamentoDaTarefa
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.pagamentos.servicos import ServicoPago

REDE = "eip155:84532"
USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
BUYER = "0x56f068ba9Fed604E60d9fE50fa73B83F5dA7aB9f"
SELLER = "0x26509a79B8470B05848DaAf506f695b04F39B0dd"
PRECO_AGENDA = 10_000


class ChaveDeAssinatura(Protocol):
    def chave_publica(self) -> bytes: ...

    def assinar_digest(self, digest: bytes) -> bytes: ...


class ChaveKMS:
    def __init__(
        self,
        perfil: str | None,
        chave_arn: str,
        *,
        sessao: boto3.Session | None = None,
    ) -> None:
        if sessao is not None and perfil is not None:
            raise ValueError("Informe uma sessão ou um perfil, não ambos.")
        sessao_kms = sessao or boto3.Session(profile_name=perfil, region_name="us-east-1")
        self._cliente = sessao_kms.client("kms")
        self._chave_arn = chave_arn

    def fechar(self) -> None:
        self._cliente.close()

    def chave_publica(self) -> bytes:
        resposta = self._cliente.get_public_key(KeyId=self._chave_arn)
        return resposta["PublicKey"]

    def assinar_digest(self, digest: bytes) -> bytes:
        resposta = self._cliente.sign(
            KeyId=self._chave_arn,
            Message=digest,
            MessageType="DIGEST",
            SigningAlgorithm="ECDSA_SHA_256",
        )
        return resposta["Signature"]


def validar_oferta(
    oferta: PaymentRequirements,
    servico: ServicoPago = ServicoPago.AGENDA,
) -> None:
    if oferta.scheme != "exact" or oferta.network != REDE:
        raise ValueError("Esquema ou rede não autorizados.")

    if to_checksum_address(oferta.asset) != USDC:
        raise ValueError("Ativo não autorizado.")

    if to_checksum_address(oferta.pay_to) != SELLER:
        raise ValueError("Destinatário não autorizado.")

    if oferta.amount != str(servico.preco_unidades):
        raise ValueError("Preço diferente do preço fixo do serviço.")

    if not 0 < oferta.max_timeout_seconds <= 3600:
        raise ValueError("Prazo de autorização não permitido.")

    if oferta.extra.get("name") != "USDC" or oferta.extra.get("version") != "2":
        raise ValueError("Domínio do USDC não autorizado.")

    if oferta.extra.get("assetTransferMethod", "eip3009") != "eip3009":
        raise ValueError("Método de transferência não autorizado.")


class AssinadorKMS:
    def __init__(
        self,
        chave: ChaveDeAssinatura,
        orcamento: OrcamentoDaTarefa,
        endereco_esperado: str = BUYER,
        *,
        servico: ServicoPago = ServicoPago.AGENDA,
    ) -> None:
        self._chave = chave
        self._orcamento = orcamento
        self._servico = servico
        self._endereco = endereco_da_chave_publica(chave.chave_publica())
        self.reserva: str | None = None

        if self._endereco != to_checksum_address(endereco_esperado):
            raise ValueError("A chave consultada não corresponde ao buyer esperado.")

    @property
    def address(self) -> str:
        return self._endereco

    @property
    def servico(self) -> ServicoPago:
        return self._servico

    @property
    def orcamento(self) -> OrcamentoDaTarefa:
        return self._orcamento

    def sign_typed_data(
        self,
        domain: TypedDataDomain,
        types: dict[str, list[TypedDataField]],
        primary_type: str,
        message: dict[str, Any],
    ) -> bytes:
        if self.reserva is not None:
            raise ValueError("Este assinador já foi utilizado nesta compra.")

        if (
            domain.chain_id != 84532
            or to_checksum_address(domain.verifying_contract) != USDC
            or domain.name != "USDC"
            or domain.version != "2"
        ):
            raise ValueError("Domínio de assinatura não autorizado.")

        tipos = {
            nome: [{"name": campo.name, "type": campo.type} for campo in campos]
            for nome, campos in types.items()
        }

        if primary_type != "TransferWithAuthorization" or tipos != AUTHORIZATION_TYPES:
            raise ValueError("Estrutura de assinatura não autorizada.")

        if set(message) != {"from", "to", "value", "validAfter", "validBefore", "nonce"}:
            raise ValueError("Campos da autorização inválidos.")

        if (
            to_checksum_address(message["from"]) != self.address
            or to_checksum_address(message["to"]) != SELLER
            or type(message["value"]) is not int
            or message["value"] != self._servico.preco_unidades
        ):
            raise ValueError("Origem, destinatário ou valor não autorizado.")

        agora = int(time.time())

        if (
            message["validAfter"] != 0
            or type(message["validBefore"]) is not int
            or not agora < message["validBefore"] <= agora + 3605
            or not isinstance(message["nonce"], bytes)
            or len(message["nonce"]) != 32
        ):
            raise ValueError("Validade ou nonce inválido.")

        digest = hash_typed_data(domain, tipos, primary_type, message)

        self.reserva = self._orcamento.reservar(self._servico.preco_unidades)
        assinatura_der = self._chave.assinar_digest(digest)

        r, s = decode_dss_signature(assinatura_der)

        if not 0 < r < SECPK1_N or not 0 < s < SECPK1_N:
            raise ValueError("Assinatura devolvida pelo KMS é inválida.")

        s = min(s, SECPK1_N - s)

        for recuperacao in (0, 1):
            assinatura = Signature(vrs=(recuperacao, r, s))

            try:
                publico = assinatura.recover_public_key_from_msg_hash(digest)
            except ValueError:
                continue

            if publico.to_checksum_address() == self.address:
                return r.to_bytes(32, "big") + s.to_bytes(32, "big") + bytes([27 + recuperacao])

        raise ValueError("A assinatura não corresponde ao buyer.")
