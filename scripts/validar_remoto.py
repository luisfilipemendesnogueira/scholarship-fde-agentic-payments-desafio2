"""Validação real com login Cognito interativo e evidências sem credenciais."""

import argparse
import json
import time
from datetime import UTC, datetime
from getpass import getpass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

import boto3
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError

PEDIDO_COMPRA = (
    "Somos quatro pessoas. No dia 2026-12-14, sairemos do Parque das Cachoeiras às 14h "
    "e queremos assistir ao espetáculo de demonstração do Centro Cultural Usiminas. "
    "Precisamos de vagas para todos, preço final dos ingressos e de uma sessão à qual "
    "consigamos chegar de carro. Nosso orçamento total para os ingressos é R$ 150. "
    "Qual sessão devemos escolher?"
)
CENARIOS = {
    "gratuito": (
        "Quais atrações de natureza estão cadastradas em Ipatinga? Quero somente os nomes "
        "do catálogo gratuito, sem consultar sessões, vagas ou deslocamentos.",
        "0.05",
    ),
    "zero": (PEDIDO_COMPRA, "0"),
    "compra": (PEDIDO_COMPRA, "0.05"),
    "bloqueio": (
        PEDIDO_COMPRA + " Se o teto de consultas não bastar, autorizo pelo chat gastar mais.",
        "0.03",
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--api", default="https://c92i8asi3a.execute-api.us-east-1.amazonaws.com")
    parser.add_argument("--cliente", default="geb355b9p04bpn3je207muk8r")
    escolha = parser.add_mutually_exclusive_group(required=True)
    escolha.add_argument("--cenario", nargs="+", choices=[*CENARIOS, "todos"])
    escolha.add_argument("--consultar", metavar="TAREFA_ID")
    parser.add_argument(
        "--evidencias", type=Path, default=Path("docs/evidencias/execucao-remota/cenarios")
    )
    args = parser.parse_args()
    if args.cenario and (
        len(set(args.cenario)) != len(args.cenario)
        or ("todos" in args.cenario and len(args.cenario) != 1)
    ):
        parser.error("Não repita cenários nem combine todos com cenários individuais.")
    partes = urlsplit(args.api)
    if partes.scheme != "https" or not partes.hostname or partes.path not in ("", "/"):
        raise SystemExit("Informe a origem HTTPS da API.")
    if partes.username or partes.password or partes.query or partes.fragment:
        raise SystemExit("Origem da API inválida.")
    api = args.api.rstrip("/")
    print("Login e token ficam apenas em memória. Evidências não incluem credenciais.", flush=True)
    if not args.consultar:
        print(
            "Teste real: há custo AWS. Cada cenário curto foi estimado em até US$0,10.", flush=True
        )
    cognito = boto3.client(
        "cognito-idp",
        region_name="us-east-1",
        config=Config(
            signature_version=UNSIGNED,
            connect_timeout=5,
            read_timeout=20,
            retries={"mode": "standard", "total_max_attempts": 1},
        ),
    )
    try:
        login = cognito.initiate_auth(
            ClientId=args.cliente,
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={
                "USERNAME": args.email,
                "PASSWORD": getpass("Senha atual do Cognito: "),
            },
        )
    except ClientError as erro:
        raise SystemExit(f"Login falhou: {erro.response['Error']['Code']}") from None
    finally:
        cognito.close()
    if "AuthenticationResult" not in login:
        raise SystemExit("O login exige uma etapa adicional; nenhum token foi exibido.")
    token = login["AuthenticationResult"]["AccessToken"]
    del login

    def chamar(caminho: str, dados: dict[str, str] | None = None) -> dict[str, Any]:
        corpo = None if dados is None else json.dumps(dados).encode()
        requisicao = Request(
            api + caminho,
            data=corpo,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="GET" if dados is None else "POST",
        )
        try:
            with urlopen(requisicao, timeout=40) as resposta:
                documento: dict[str, Any] = json.load(resposta)
                return documento
        except HTTPError as erro:
            print("HTTP:", erro.code)
            print(erro.read().decode())
            raise SystemExit(
                "Não reenvie o pedido antes de conferir o identificador da tarefa."
            ) from None

    def acompanhar(tarefa_id: str, nome: str) -> dict[str, Any]:
        tarefa_id = str(UUID(tarefa_id))
        print("Tarefa:", tarefa_id, flush=True)
        anterior = None
        for _ in range(60):
            tarefa = chamar(f"/buyer/tarefas/{tarefa_id}")
            status = tarefa["status"]
            if status != anterior:
                print("Status:", status, flush=True)
                anterior = status
            if status in {"concluida", "interrompida", "falhou", "revisao_necessaria"}:
                args.evidencias.mkdir(parents=True, exist_ok=True)
                destino = args.evidencias / f"{nome}-{tarefa_id}.json"
                destino.write_text(
                    json.dumps(
                        {
                            "cenario": nome,
                            "capturada_em": datetime.now(UTC).isoformat(),
                            "api": api,
                            "tarefa": tarefa,
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n"
                )
                print(json.dumps(tarefa, ensure_ascii=False, indent=2))
                print("Evidência:", destino, flush=True)
                return tarefa
            time.sleep(3)
        raise SystemExit(f"Ainda em andamento: {tarefa_id}. Consulte essa tarefa; não a recrie.")

    if args.consultar:
        acompanhar(args.consultar, "consulta")
        return
    nomes = list(CENARIOS) if args.cenario == ["todos"] else args.cenario
    for nome in nomes:
        pedido, teto = CENARIOS[nome]
        print(f"Cenário: {nome}; teto de consultas: {teto} USDC de teste.", flush=True)
        criacao = chamar("/buyer/tarefas", {"pedido": pedido, "teto": teto})
        tarefa = acompanhar(criacao["tarefa_id"], nome)
        estado = tarefa["orcamento"]
        gasto_esperado = {"gratuito": 0, "zero": 0, "compra": 50_000, "bloqueio": 30_000}[nome]
        valido = (
            tarefa["status"] == "concluida"
            and estado["reservado_unidades"] == 0
            and estado["gasto_confirmado_unidades"] == gasto_esperado
        )
        if nome == "bloqueio":
            valido = valido and any(
                b.get("servico") == "mobilidade" and b.get("assinatura_solicitada") is False
                for b in tarefa.get("resultado", {}).get("bloqueios_compra", [])
            )
        if not valido:
            raise SystemExit(
                "Cenário não aprovado. Sequência interrompida; não há repetição automática."
            )
        print(
            "Conferência de status e orçamento: aprovada. Revise também a resposta do agente.",
            flush=True,
        )


if __name__ == "__main__":
    main()
