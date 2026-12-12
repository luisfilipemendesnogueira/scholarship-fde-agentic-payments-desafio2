"""Conversão de chaves públicas do KMS em endereços de carteira."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eth_utils.address import to_checksum_address
from eth_utils.crypto import keccak


def endereco_da_chave_publica(chave_der: bytes) -> str:
    """Calcula o endereço Ethereum de uma chave pública secp256k1."""
    chave = serialization.load_der_public_key(chave_der)

    if not isinstance(chave, ec.EllipticCurvePublicKey):
        raise ValueError("A chave pública precisa ser de curva elíptica.")

    if not isinstance(chave.curve, ec.SECP256K1):
        raise ValueError("A curva da chave pública precisa ser secp256k1.")

    chave_sem_compactacao = chave.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )

    hash_publico = keccak(chave_sem_compactacao[1:])
    return to_checksum_address(hash_publico[-20:])
