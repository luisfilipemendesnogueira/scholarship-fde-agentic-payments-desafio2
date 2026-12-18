from typing import Any, cast
from unittest.mock import Mock

import pytest
from eth_utils.crypto import keccak
from hexbytes import HexBytes
from web3 import Web3
from web3.exceptions import TransactionNotFound

import buyer.primeira_compra as primeira_compra
from buyer.pagamentos.assinatura import BUYER, SELLER, USDC

TRANSACAO = "0x" + "12" * 32


def recibo_valido() -> dict[str, Any]:
    return {
        "status": 1,
        "logs": [
            {
                "address": USDC,
                "topics": [
                    HexBytes(keccak(text="Transfer(address,address,uint256)")),
                    HexBytes(bytes.fromhex(BUYER[2:]).rjust(32, b"\x00")),
                    HexBytes(bytes.fromhex(SELLER[2:]).rjust(32, b"\x00")),
                ],
                "data": HexBytes((30_000).to_bytes(32, "big")),
            }
        ],
    }


def test_recibo_temporariamente_indisponivel_e_verificado(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = Mock()
    rpc.eth.get_transaction_receipt.side_effect = [
        TransactionNotFound("Recibo ainda não disponível"),
        recibo_valido(),
    ]
    pausas: list[float] = []
    monkeypatch.setattr(primeira_compra, "sleep", pausas.append)

    primeira_compra.confirmar_transferencia(cast(Web3, rpc), TRANSACAO, 30_000)

    assert rpc.eth.get_transaction_receipt.call_count == 2
    assert pausas == [1]
    for chamada in rpc.eth.get_transaction_receipt.call_args_list:
        assert chamada.args == (HexBytes(TRANSACAO),)


def test_recibo_indisponivel_para_apos_quatro_leituras(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = Mock()
    rpc.eth.get_transaction_receipt.side_effect = TransactionNotFound("Recibo ainda não disponível")
    pausas: list[float] = []
    monkeypatch.setattr(primeira_compra, "sleep", pausas.append)

    with pytest.raises(TransactionNotFound):
        primeira_compra.confirmar_transferencia(cast(Web3, rpc), TRANSACAO, 30_000)

    assert rpc.eth.get_transaction_receipt.call_count == 4
    assert pausas == [1, 1, 1]


@pytest.mark.parametrize("falha", ["transacao_revertida", "valor_diferente"])
def test_recibo_invalido_nao_e_repetido_nem_aceito(
    monkeypatch: pytest.MonkeyPatch,
    falha: str,
) -> None:
    rpc = Mock()
    recibo = recibo_valido()
    if falha == "transacao_revertida":
        recibo["status"] = 0
    else:
        recibo["logs"][0]["data"] = HexBytes((20_000).to_bytes(32, "big"))
    rpc.eth.get_transaction_receipt.return_value = recibo
    pausas: list[float] = []
    monkeypatch.setattr(primeira_compra, "sleep", pausas.append)

    with pytest.raises(ValueError):
        primeira_compra.confirmar_transferencia(cast(Web3, rpc), TRANSACAO, 30_000)

    assert rpc.eth.get_transaction_receipt.call_count == 1
    assert pausas == []


def test_outros_erros_nao_sao_repetidos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rpc = Mock()
    rpc.eth.get_transaction_receipt.side_effect = RuntimeError("RPC indisponível")
    pausas: list[float] = []
    monkeypatch.setattr(primeira_compra, "sleep", pausas.append)

    with pytest.raises(RuntimeError):
        primeira_compra.confirmar_transferencia(cast(Web3, rpc), TRANSACAO, 30_000)

    assert rpc.eth.get_transaction_receipt.call_count == 1
    assert pausas == []
