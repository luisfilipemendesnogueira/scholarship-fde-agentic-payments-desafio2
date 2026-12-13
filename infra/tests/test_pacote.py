import hashlib
import json
from pathlib import Path

import pytest

from infra.pacote import caminho_pacote, hash_entradas


def preparar(raiz: Path) -> Path:
    (raiz / "scripts").mkdir()
    for nome in ("uv.lock", "pyproject.toml", "scripts/empacotar_lambda.py"):
        (raiz / nome).write_text("exemplo")
    (raiz / "buyer").mkdir()
    (raiz / "buyer/worker.py").write_text("exemplo")
    (raiz / "build/lambda").mkdir(parents=True)
    pacote = raiz / "build/lambda/aplicacao.zip"
    pacote.write_bytes(b"pacote de teste")
    (raiz / "build/lambda/manifesto.json").write_text(
        json.dumps(
            {
                "entradas_sha256": hash_entradas(raiz),
                "zip_sha256": hashlib.sha256(pacote.read_bytes()).hexdigest(),
            }
        )
    )
    return pacote


def test_pacote_ausente_tem_instrucao_de_build(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="empacotar_lambda"):
        caminho_pacote(tmp_path)


@pytest.mark.parametrize("alterar", ["codigo", "zip"])
def test_pacote_antigo_ou_alterado_bloqueia_synth(tmp_path: Path, alterar: str) -> None:
    pacote = preparar(tmp_path)
    assert caminho_pacote(tmp_path) == pacote
    if alterar == "codigo":
        (tmp_path / "buyer/worker.py").write_text("mudança")
    else:
        pacote.write_bytes(b"zip modificado")
    with pytest.raises(RuntimeError, match="desatualizado"):
        caminho_pacote(tmp_path)
