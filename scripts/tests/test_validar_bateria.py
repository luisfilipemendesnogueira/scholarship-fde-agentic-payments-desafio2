from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from scripts.validar_bateria import (
    RESERVA_PEDIDO,
    casos,
    conferir,
    custo_estimado,
    executar_caso,
    main,
    pode_enviar,
    salvar,
)

ID = "595ce85d-4195-4664-a01b-e93c37da8d5a"


def tarefa_gratuita() -> dict[str, Any]:
    return {
        "tarefa_id": ID,
        "status": "concluida",
        "orcamento": {
            "teto_unidades": 50_000,
            "gasto_confirmado_unidades": 0,
            "reservado_unidades": 0,
            "disponivel_unidades": 50_000,
        },
        "comprovantes_pagamento": [],
        "resultado": {
            "modelo": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
            "uso_modelo": {"inputTokens": 8000, "outputTokens": 500},
            "resposta": "Parque Ipanema",
            "consultas_confirmadas": [],
        },
    }


def test_plano_reduzido_tem_37_pedidos_unicos_e_tetos_limitados() -> None:
    lista = casos()
    assert len(lista) == len({c.nome for c in lista}) == 37
    assert sum(Decimal(c.teto) for c in lista) == Decimal("1.10")
    assert all(Decimal(0) <= Decimal(c.teto) <= Decimal("0.05") for c in lista)


@pytest.mark.parametrize("nome", ["21-sem-vagas", "22-ingressos-insuficientes"])
def test_cenarios_de_economia_detectam_mobilidade_desnecessaria(nome: str) -> None:
    caso = next(c for c in casos() if c.nome == nome)
    tarefa = tarefa_gratuita()
    tarefa["orcamento"].update(gasto_confirmado_unidades=50_000, disponivel_unidades=0)
    tarefa["comprovantes_pagamento"] = [
        {"transacao": "bilheteria", "valor_unidades": 30_000},
        {"transacao": "mobilidade", "valor_unidades": 20_000},
    ]
    tarefa["resultado"]["consultas_confirmadas"] = [
        {"servico": "bilheteria"},
        {"servico": "mobilidade"},
    ]
    assert "Gasto esperado 30000; observado 50000." in conferir(caso, tarefa)


def test_planejar_nao_requer_login_nem_chamadas_aws(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def proibido(*args: object, **kwargs: object) -> None:
        raise AssertionError("Planejar não pode criar um cliente AWS.")

    monkeypatch.setattr("sys.argv", ["validar_bateria.py"])
    monkeypatch.setattr("boto3.client", proibido)
    main()
    assert "37 pedidos" in capsys.readouterr().out


def test_estimativa_por_tokens_inclui_margem_e_incerteza_nao_e_gratis() -> None:
    assert custo_estimado(tarefa_gratuita()) == Decimal("0.02155")
    assert custo_estimado({}) == RESERVA_PEDIDO
    assert pode_enviar(Decimal("2.39"), Decimal("3"))
    assert not pode_enviar(Decimal("2.40"), Decimal("3"))


def test_selecionar_contexto_inclui_so_seu_predecessor_sem_chamar_aws(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def proibido(*args: object, **kwargs: object) -> None:
        raise AssertionError("Não pode acessar AWS no plano.")

    monkeypatch.setattr("sys.argv", ["validar_bateria.py", "--cenario", "30-contexto-explicacao"])
    monkeypatch.setattr("boto3.client", proibido)
    main()
    saida = capsys.readouterr().out
    assert "2 pedidos reais" in saida
    assert "29-contexto-compra" in saida and "30-contexto-explicacao" in saida
    assert "01-gratuito" not in saida


def test_pedido_concluido_nao_repete_post_nem_acumula_custo_de_novo(tmp_path: Path) -> None:
    chamadas: list[tuple[str, object]] = []

    def chamar(path: str, dados: object = None) -> dict[str, Any]:
        chamadas.append((path, dados))
        return {"tarefa_id": ID} if dados is not None else tarefa_gratuita()

    caso = casos()[0]
    primeira = executar_caso(caso, tmp_path, chamar, Decimal(3))
    segunda = executar_caso(caso, tmp_path, chamar, Decimal(3))
    assert primeira == segunda
    assert len(chamadas) == 2
    assert chamadas[0][0] == "/buyer/tarefas"
    assert chamadas[1] == (f"/buyer/tarefas/{ID}", None)
    assert primeira["erros_automaticos"] == []


def test_envio_incerto_sem_identificador_nao_e_repetido(tmp_path: Path) -> None:
    caso = casos()[0]
    salvar(tmp_path / f"{caso.nome}.json", {"envio_iniciado_em": "agora"})

    def chamar(*args: object) -> dict[str, Any]:
        raise AssertionError("Não pode reenviar um pedido incerto.")

    with pytest.raises(SystemExit, match="Envio incerto"):
        executar_caso(caso, tmp_path, chamar, Decimal(3))


def test_retomada_com_identificador_so_consulta_get(tmp_path: Path) -> None:
    caso = casos()[0]
    salvar(tmp_path / f"{caso.nome}.json", {"tarefa_id": ID})

    def chamar(path: str, dados: object = None) -> dict[str, Any]:
        assert dados is None
        assert path == f"/buyer/tarefas/{ID}"
        return tarefa_gratuita()

    assert executar_caso(caso, tmp_path, chamar, Decimal(3))["erros_automaticos"] == []


def test_orcamento_pausa_antes_de_criar_outro_pedido(tmp_path: Path) -> None:
    salvar(tmp_path / "anterior.json", {"estimativa_usd": "2.40"})

    def chamar(*args: object) -> dict[str, Any]:
        raise AssertionError("O limite local deve impedir um novo POST.")

    with pytest.raises(SystemExit, match="Pausa por orçamento"):
        executar_caso(casos()[0], tmp_path, chamar, Decimal(3))
    assert not (tmp_path / f"{casos()[0].nome}.json").exists()


def test_detecta_reserva_pendente_e_gasto_acima_do_teto() -> None:
    tarefa = tarefa_gratuita()
    tarefa["status"] = "interrompida"
    tarefa["orcamento"]["reservado_unidades"] = 60_000
    erros = conferir(casos()[0], tarefa)
    assert "Orçamento fora dos limites." in erros
    assert "Pedido incompleto ou com reserva pendente; não repetir compra." in erros
