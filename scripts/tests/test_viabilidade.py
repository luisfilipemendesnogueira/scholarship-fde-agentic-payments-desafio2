import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from scripts.calcular_viabilidade import (
    calcular_buyer,
    calcular_seller,
    carregar,
    custo_liquidacao,
    decimal,
    ler_medicao,
)


@pytest.mark.parametrize(
    ("volume", "esperado"), [(0, "0"), (1000, "0"), (1001, "0.001"), (10000, "9")]
)
def test_franquia_cdp_e_mensal_e_cobra_somente_excedentes(volume: int, esperado: str) -> None:
    assert custo_liquidacao(volume, 1000, Decimal("0.001")) == Decimal(esperado)


@pytest.mark.parametrize("volume", [100, 10000])
def test_preco_equilibrio_realmente_zera_o_resultado(volume: int) -> None:
    p = carregar()
    equilibrio = calcular_seller(volume, p)["preco_equilibrio_usd"]
    p["preco_consulta_usdc"] = str(equilibrio)
    assert calcular_seller(volume, p)["resultado_usd"] == 0
    p["preco_consulta_usdc"] = str(equilibrio - Decimal("0.000001"))
    assert calcular_seller(volume, p)["resultado_usd"] < 0
    p["preco_consulta_usdc"] = str(equilibrio + Decimal("0.000001"))
    assert calcular_seller(volume, p)["resultado_usd"] > 0


def test_seller_considera_402_e_200_sem_cobrar_duas_liquidacoes() -> None:
    resultado = calcular_seller(10000, carregar())
    assert resultado["receita_usd"] == Decimal("300")
    assert resultado["http_api_usd"] == Decimal("0.02")
    assert resultado["lambda_usd"] == Decimal("0.170667")
    assert resultado["liquidacao_cdp_usd"] == Decimal("9")
    assert resultado["custo_total_usd"] == Decimal("34.19925006884765625")


def test_viabilidade_muda_com_volume_e_custo_dos_dados() -> None:
    p = carregar()
    assert calcular_seller(100, p)["resultado_usd"] < 0
    assert calcular_seller(10000, p)["resultado_usd"] > 0
    p["hipoteses_seller"]["dados_variaveis_consulta_usd"] = "0.03"
    assert calcular_seller(10000, p)["resultado_usd"] < 0


def test_nao_reutiliza_franquia_compartilhada_com_outros_endpoints() -> None:
    p = carregar()
    com_franquia = calcular_seller(10000, p)
    p["hipoteses_seller"]["franquia_cdp_disponivel"] = 0
    sem_franquia = calcular_seller(10000, p)
    assert sem_franquia["custo_total_usd"] - com_franquia["custo_total_usd"] == Decimal("1")


def test_tokens_observados_precificam_inferencia_sem_margem_do_executor() -> None:
    p = carregar()
    medicao = ler_medicao(p)
    assert medicao["input_tokens"] == 13450
    assert medicao["output_tokens"] == 751
    assert medicao["duracao_tarefa_segundos"] == Decimal("7.764286")
    resultado = calcular_buyer(100, p, medicao)
    assert resultado["inferencia_unitaria_usd"] == Decimal("0.0189255")
    assert resultado["consultas_usd"] == Decimal("3")
    assert resultado["kms_operacoes_usd"] == Decimal("0.003")
    assert resultado["custo_total_usd"] == Decimal("7.008070025")


def test_nao_precifica_modelo_diferente_com_as_mesmas_tarifas() -> None:
    p = deepcopy(carregar())
    p["modelo_buyer"] = "outro-modelo"
    with pytest.raises(ValueError, match="modelo"):
        ler_medicao(p)


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-0.01"])
def test_rejeita_parametros_monetarios_invalidos(valor: str) -> None:
    with pytest.raises(ValueError):
        decimal(valor)


def test_volume_zero_nao_cria_preco_equilibrio_invalido() -> None:
    with pytest.raises(ValueError):
        calcular_seller(0, carregar())


def test_hospedagem_soma_armazenamento_e_trafego_sem_build_remoto() -> None:
    p = carregar()
    medicao = ler_medicao(p)
    antes = calcular_buyer(100, p, medicao)
    p["hipoteses_amplify"] = {
        "gb_armazenados_mes": "0.1",
        "usd_gb_armazenado_mes": "0.023",
        "bytes_servidos_por_pedido": 2 * 1024**2,
        "usd_gb_servido": "0.15",
        "minutos_build_remoto_mes": "0",
        "usd_minuto_build": "0.01",
    }
    depois = calcular_buyer(100, p, medicao)
    assert depois["amplify_armazenamento_usd"] == Decimal("0.0023")
    assert depois["amplify_transferencia_usd"] == Decimal("0.029296875")
    assert depois["amplify_build_usd"] == 0
    assert depois["custo_total_usd"] - antes["custo_total_usd"] == Decimal("0.031596875")
    assert depois["custo_por_pedido_usd"] == depois["custo_total_usd"] / 100


def test_medicao_aceita_exportacao_sem_envelope_tarefa(tmp_path: Path) -> None:
    p = carregar()
    fonte = Path(__file__).resolve().parents[2] / p["fonte_medicao_buyer"]
    arquivo = tmp_path / "tarefa.json"
    arquivo.write_text(json.dumps(json.loads(fonte.read_text())["tarefa"]))
    p["fonte_medicao_buyer"] = str(arquivo)
    medicao = ler_medicao(p)
    assert medicao["input_tokens"] == 13450
    assert medicao["gasto_confirmado_usdc_teste"] == Decimal("0.03")
