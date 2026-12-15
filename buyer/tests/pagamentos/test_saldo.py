import json

import httpx
import pytest

from buyer.pagamentos import saldo
from buyer.pagamentos.assinatura import BUYER, REDE, USDC


def preparar_rpc(
    monkeypatch: pytest.MonkeyPatch,
    *,
    rede: str = "0x14a34",
    valor: object = "0x" + format(123_456_789, "064x"),
    erro: bool = False,
) -> list[httpx.Request]:
    requisicoes: list[httpx.Request] = []

    def responder(request: httpx.Request) -> httpx.Response:
        requisicoes.append(request)
        dados = json.loads(request.content)
        if dados["method"] == "eth_chainId":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": rede})
        if erro:
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 2, "error": {"code": -32000}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 2, "result": valor})

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: cliente)
    return requisicoes


def test_le_somente_usdc_da_carteira_na_rede_validada(monkeypatch: pytest.MonkeyPatch) -> None:
    requisicoes = preparar_rpc(monkeypatch)
    resultado = saldo.consultar_saldo()

    assert resultado["endereco"] == BUYER
    assert resultado["rede"] == REDE
    assert resultado["ativo"] == USDC
    assert resultado["saldo_unidades"] == "123456789"
    assert resultado["decimais"] == 6
    assert resultado["compartilhada"] is True
    assert resultado["consultado_em"].endswith("+00:00")
    assert [json.loads(r.content)["method"] for r in requisicoes] == ["eth_chainId", "eth_call"]
    assert json.loads(requisicoes[1].content)["params"] == [
        {"to": USDC, "data": "0x70a08231" + BUYER[2:].lower().rjust(64, "0")},
        "latest",
    ]
    assert all("authorization" not in r.headers and str(r.url) == saldo.RPC for r in requisicoes)


@pytest.mark.parametrize("unidades", [0, 1, 2**256 - 1])
def test_preserva_saldo_zero_e_precisao_do_uint256(
    monkeypatch: pytest.MonkeyPatch, unidades: int
) -> None:
    preparar_rpc(monkeypatch, valor="0x" + format(unidades, "064x"))
    assert saldo.consultar_saldo()["saldo_unidades"] == str(unidades)


def test_rede_incorreta_impede_consultar_ativo(monkeypatch: pytest.MonkeyPatch) -> None:
    requisicoes = preparar_rpc(monkeypatch, rede="0x2105")
    with pytest.raises(ValueError, match="Rede"):
        saldo.consultar_saldo()
    assert len(requisicoes) == 1


@pytest.mark.parametrize("valor", [None, 123, "0x", "0x1", "0x" + "g" * 64, "0x" + "0" * 65])
def test_resposta_invalida_nao_vira_saldo_zero(
    monkeypatch: pytest.MonkeyPatch, valor: object
) -> None:
    preparar_rpc(monkeypatch, valor=valor)
    with pytest.raises(ValueError, match="saldo"):
        saldo.consultar_saldo()


def test_erro_rpc_nao_vira_saldo_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    preparar_rpc(monkeypatch, erro=True)
    with pytest.raises(ValueError, match="saldo"):
        saldo.consultar_saldo()
