"""Verificação local para impedir deploy de ZIP desatualizado."""

import hashlib
import json
from pathlib import Path


def hash_entradas(raiz: Path) -> str:
    arquivos = [raiz / "uv.lock", raiz / "pyproject.toml", raiz / "scripts/empacotar_lambda.py"]
    for nome in ("buyer", "seller"):
        arquivos.extend(p for p in (raiz / nome).rglob("*.py") if "tests" not in p.parts)
    digest = hashlib.sha256()
    for arquivo in sorted(arquivos):
        digest.update(str(arquivo.relative_to(raiz)).encode())
        digest.update(b"\0")
        digest.update(arquivo.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def caminho_pacote(raiz: Path) -> Path:
    diretorio = raiz / "build/lambda"
    pacote, manifesto = diretorio / "aplicacao.zip", diretorio / "manifesto.json"
    instrucao = "Execute: uv run --locked python scripts/empacotar_lambda.py"
    if not pacote.is_file() or not manifesto.is_file():
        raise RuntimeError(f"Pacote Lambda ausente. {instrucao}")
    dados = json.loads(manifesto.read_text())
    if (
        dados["entradas_sha256"] != hash_entradas(raiz)
        or dados["zip_sha256"] != hashlib.sha256(pacote.read_bytes()).hexdigest()
    ):
        raise RuntimeError(f"Pacote Lambda desatualizado ou alterado. {instrucao}")
    return pacote
