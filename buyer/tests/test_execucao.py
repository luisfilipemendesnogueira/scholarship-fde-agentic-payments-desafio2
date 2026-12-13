from typing import Any
from unittest.mock import Mock

import httpx
import pytest

from buyer import execucao
from buyer.assinatura import AssinadorKMS
from buyer.carteira import endereco_da_chave_publica
from buyer.orcamento import Orcamento
from buyer.tests.modelo_simulado import ModeloSimulado
from buyer.tests.test_compras_por_tarefa import transporte_simulado
from buyer.tests.test_pagamento import ChaveSimulada


@pytest.mark.parametrize(("teto", "gasto"), [(0, 0), (30_000, 30_000), (50_000, 50_000)])
def test_executor_real_com_modelo_e_transportes_simulados(
    monkeypatch: pytest.MonkeyPatch,
    teto: int,
    gasto: int,
) -> None:
    modelo = ModeloSimulado(
        [
            {"ferramenta": "comprar_bilheteria", "argumentos": {"data_visita": "2026-12-14"}},
            {
                "ferramenta": "comprar_mobilidade",
                "argumentos": {
                    "origem": "parque-das-cachoeiras",
                    "destino": "centro-cultural-usiminas",
                    "saida": "2026-12-14T14:00:00-03:00",
                    "meio": "bicicleta",
                },
            },
            {"texto": "Resposta simulada; orçamento controlado pelo backend."},
        ]
    )
    cliente_modelo = Mock()
    monkeypatch.setattr(modelo, "client", cliente_modelo, raising=False)
    monkeypatch.setattr(execucao, "criar_modelo", lambda **kwargs: modelo)
    chave = ChaveSimulada()
    monkeypatch.setattr(chave, "fechar", Mock(), raising=False)
    criar_chave = Mock(return_value=chave)
    monkeypatch.setattr(execucao, "ChaveKMS", criar_chave)
    assumir = Mock(return_value=object())
    monkeypatch.setattr(execucao, "sessao_pagamento", assumir)
    rpc = Mock()
    rpc.eth.chain_id = 84532
    rpc.eth.contract.return_value.functions.balanceOf.return_value.call.return_value = 1_000_000
    monkeypatch.setattr(execucao, "Web3", Mock(return_value=rpc))
    monkeypatch.setattr(execucao, "confirmar_transferencia", Mock())

    def assinador(chave: Any, orcamento: Any, *, servico: Any) -> AssinadorKMS:
        return AssinadorKMS(
            chave,
            orcamento,
            servico=servico,
            endereco_esperado=endereco_da_chave_publica(chave.chave_publica()),
        )

    monkeypatch.setattr(execucao, "AssinadorKMS", assinador)
    requisicoes: list[httpx.Request] = []
    transporte = transporte_simulado(requisicoes)
    cliente_http = httpx.Client
    monkeypatch.setattr(
        "buyer.execucao.httpx.Client", lambda **kwargs: cliente_http(transport=transporte)
    )
    monkeypatch.setenv("SELLER_URL", "https://seller.example")
    orcamento = Orcamento(teto)
    resultado = execucao.executar_pedido(
        "Pedido de demonstração",
        orcamento,
        role_pagamento_arn="arn:aws:iam::123456789012:role/pagamento",
    )
    assert resultado["status"] == "concluida"
    assert orcamento.estado()["gasto_confirmado_unidades"] == gasto
    assert orcamento.estado()["reservado_unidades"] == 0
    assert all(req.url.host == "seller.example" for req in requisicoes)
    assert len(resultado["compras_confirmadas"]) == (0 if teto == 0 else 1 if teto == 30_000 else 2)
    cliente_modelo.close.assert_called_once()
    if teto == 0:
        criar_chave.assert_not_called()
        assumir.assert_not_called()
        assert resultado["bloqueios_compra"]
    else:
        assumir.assert_called_once()


def test_configuracao_invalida_bloqueia_antes_do_modelo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELLER_URL", "http://seller.example")
    modelo = Mock()
    monkeypatch.setattr(execucao, "criar_modelo", modelo)
    with pytest.raises(ValueError, match="HTTPS"):
        execucao.executar_pedido("Pedido", Orcamento(0))
    modelo.assert_not_called()
