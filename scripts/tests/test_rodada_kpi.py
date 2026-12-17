import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from scripts.rodada_kpi import carregar_plano, consolidar, executar_rodada


def plano_um_caso() -> dict[str, Any]:
    plano = deepcopy(carregar_plano())
    plano["casos"] = plano["casos"][:1]
    return plano


def test_sem_resultado_nao_vira_sucesso_mesmo_com_revisao(tmp_path: Path) -> None:
    plano = plano_um_caso()
    relatorio = consolidar(plano, tmp_path)
    assert relatorio["total_planejado"] == 1
    assert relatorio["agente_acertos"] == 0
    assert relatorio["tarefas_com_id"] == 0


def test_revisao_nao_pode_aprovar_registro_alterado(tmp_path: Path) -> None:
    plano = plano_um_caso()
    registro = tmp_path / "01-roteiro.json"
    registro.write_text('{"tarefa_id": "teste"}')
    revisao = {
        "01-roteiro": {
            "correta": True,
            "justificativa": "Resposta revisada.",
            "sha256_registro": hashlib.sha256(registro.read_bytes()).hexdigest(),
        }
    }
    (tmp_path / "avaliacao-manual.json").write_text(json.dumps(revisao))
    registro.write_text('{"tarefa_id": "modificado"}')
    with pytest.raises(ValueError, match="revisão manual"):
        consolidar(plano, tmp_path)


def test_tarefa_repetida_nao_infla_denominador(tmp_path: Path) -> None:
    plano = deepcopy(carregar_plano())
    plano["casos"] = plano["casos"][:2]
    for caso in plano["casos"]:
        (tmp_path / f"{caso['nome']}.json").write_text('{"tarefa_id": "mesma-tarefa"}')
    with pytest.raises(ValueError, match="dois casos"):
        consolidar(plano, tmp_path)


def test_retomada_rejeita_plano_alterado_antes_de_criar_tarefa(tmp_path: Path) -> None:
    meta = tmp_path / "metadados"
    meta.mkdir()
    (meta / "plano.json").write_text("{}")
    chamadas = []

    def chamar(path: str) -> dict[str, Any]:
        chamadas.append(path)
        return {"autenticado": True, "usuario_id": "dono"}

    with pytest.raises(ValueError, match="plano difere"):
        executar_rodada(plano_um_caso(), tmp_path, chamar)
    assert chamadas == ["/buyer/sessao"]


def test_soma_dos_tetos_nao_excede_autorizacao(tmp_path: Path) -> None:
    plano = deepcopy(carregar_plano())
    plano["limite_usdc_teste"] = "0.99"
    arquivo = tmp_path / "plano.json"
    arquivo.write_text(json.dumps(plano))
    with pytest.raises(ValueError, match="excede"):
        carregar_plano(arquivo)
