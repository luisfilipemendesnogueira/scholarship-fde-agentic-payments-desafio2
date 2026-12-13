"""Gera ZIP Linux x86_64/Python 3.13 usando somente dependências do lock."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def main() -> None:
    raiz = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(raiz))
    from infra.pacote import hash_entradas

    saida = raiz / "build" / "lambda"
    saida.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lambda-", dir=saida) as temporario:
        trabalho = Path(temporario)
        requisitos = trabalho / "requirements.txt"
        pacote = trabalho / "pacote"
        subprocess.run(
            [
                "uv",
                "export",
                "--locked",
                "--no-dev",
                "--no-emit-project",
                "--no-header",
                "--output-file",
                str(requisitos),
            ],
            cwd=raiz,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--require-hashes",
                "--no-deps",
                "--only-binary",
                ":all:",
                "--python-version",
                "3.13",
                "--python-platform",
                "x86_64-manylinux_2_34",
                "--target",
                str(pacote),
                "--requirements",
                str(requisitos),
            ],
            cwd=raiz,
            check=True,
        )
        for nome in ("buyer", "seller"):
            for arquivo in (raiz / nome).rglob("*.py"):
                relativo = arquivo.relative_to(raiz)
                if "tests" in relativo.parts or "__pycache__" in relativo.parts:
                    continue
                if arquivo.is_symlink():
                    raise SystemExit("O pacote não aceita fontes por links simbólicos.")
                destino_fonte = pacote / relativo
                destino_fonte.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(arquivo, destino_fonte)
        arquivos = sorted(arquivo for arquivo in pacote.rglob("*") if arquivo.is_file())
        tamanho = sum(arquivo.stat().st_size for arquivo in arquivos)
        if tamanho >= 250 * 1024 * 1024:
            raise SystemExit("Pacote excede o limite de 250 MiB da Lambda.")
        # -I -S impede que dependências ausentes sejam supridas pela .venv local.
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "import buyer.worker, buyer.lambda_tarefas, seller.lambda_handler; "
                "print('Entradas Lambda importadas sem dependências de desenvolvimento.')",
                str(pacote),
            ],
            cwd=trabalho,
            check=True,
        )
        destino = saida / "aplicacao.zip"
        provisoria = trabalho / "aplicacao.zip"
        with zipfile.ZipFile(provisoria, "w", zipfile.ZIP_DEFLATED) as zipado:
            for arquivo in arquivos:
                zipado.write(arquivo, arquivo.relative_to(pacote))
        shutil.copyfile(provisoria, destino)
        (saida / "manifesto.json").write_text(
            json.dumps(
                {
                    "entradas_sha256": hash_entradas(raiz),
                    "zip_sha256": hashlib.sha256(destino.read_bytes()).hexdigest(),
                }
            )
            + "\n"
        )
        print(f"Pacote: {destino}")
        print(f"Descompactado: {tamanho / 1024 / 1024:.1f} MiB")
        print(f"ZIP: {destino.stat().st_size / 1024 / 1024:.1f} MiB")


if __name__ == "__main__":
    main()
