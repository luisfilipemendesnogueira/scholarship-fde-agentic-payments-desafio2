from typing import Any
from unittest.mock import Mock

import httpx
import pytest

from buyer.agente import execucao
from buyer.orcamento.memoria import Orcamento
from buyer.pagamentos.assinatura import AssinadorKMS
from buyer.pagamentos.carteira import endereco_da_chave_publica
from buyer.tests.pagamentos.test_compras_por_tarefa import transporte_simulado
from buyer.tests.pagamentos.test_pagamento import ChaveSimulada
from buyer.tests.suporte.modelo_simulado import ModeloSimulado


@pytest.mark.parametrize(
    ("teto", "gasto", "pedido", "inviavel"),
    [
        (0, 0, "Pedido de demonstração", False),
        (30_000, 30_000, "Pedido de demonstração", False),
        (50_000, 50_000, "Pedido de demonstração", False),
        (50_000, 50_000, "Somos nove pessoas, limite R$ 300.", True),
        (50_000, 50_000, "Somos quatro pessoas, limite R$ 127.", True),
    ],
)
def test_executor_real_com_modelo_e_transportes_simulados(
    monkeypatch: pytest.MonkeyPatch,
    teto: int,
    gasto: int,
    pedido: str,
    inviavel: bool,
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
            {"texto": "Recomendo 16h30. São 8 vagas para 9 pessoas e cabem no limite de R$127."},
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
        "buyer.agente.execucao.httpx.Client", lambda **kwargs: cliente_http(transport=transporte)
    )
    monkeypatch.setenv("SELLER_URL", "https://seller.example")
    orcamento = Orcamento(teto)
    resultado = execucao.executar_pedido(
        pedido,
        orcamento,
        role_pagamento_arn="arn:aws:iam::123456789012:role/pagamento",
    )
    assert resultado["status"] == "concluida"
    if inviavel:
        assert "Nenhuma das sessões consultadas atende" in resultado["resposta"]
        assert "Recomendo 16h30" not in resultado["resposta"]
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
