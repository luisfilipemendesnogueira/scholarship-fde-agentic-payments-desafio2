"""Planeja e consolida uma rodada de KPI sem executar pagamentos por padrão."""

import argparse
import hashlib
import json
from collections.abc import Callable
from contextlib import closing
from decimal import Decimal
from getpass import getpass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from scripts.validar_bateria import (
    API,
    CLIENTE,
    Caso,
    conferir,
    custo_estimado,
    executar_caso,
    salvar,
)

RAIZ = Path(__file__).resolve().parents[1]
PLANO = RAIZ / "docs/analises/casos-kpi-2026-12-16.json"
PASTA = RAIZ / "docs/evidencias/kpi/2026-12-16-nova-bateria"
MILHAO = Decimal(1_000_000)


def carregar_plano(caminho: Path = PLANO) -> dict[str, Any]:
    plano: dict[str, Any] = json.loads(caminho.read_text())
    casos = plano["casos"]
    if not casos or len({c["nome"] for c in casos}) != len(casos):
        raise ValueError("O plano exige casos com nomes únicos.")
    tetos = [Decimal(c["teto"]) for c in casos]
    limite = Decimal(plano["limite_usdc_teste"])
    if not limite.is_finite() or limite <= 0:
        raise ValueError("Limite x402 inválido.")
    if any(not t.is_finite() or t < 0 or t * MILHAO != int(t * MILHAO) for t in tetos):
        raise ValueError("Teto inválido.")
    if sum(tetos) > limite:
        raise ValueError("A soma dos tetos excede a autorização x402.")
    return plano


def como_caso(caso: dict[str, Any]) -> Caso:
    return Caso(caso["nome"], caso["pedido"], caso["teto"], None, caso["criterio"])


def executar_rodada(
    plano: dict[str, Any], pasta: Path, chamar: Callable[..., dict[str, Any]]
) -> None:
    identidade = chamar("/buyer/sessao")
    if identidade.get("autenticado") is not True:
        raise ValueError("Sessão não confirmada.")
    metadados = pasta / "metadados"
    metadados.mkdir(parents=True, exist_ok=True)
    plano_path = metadados / "plano.json"
    sessao = metadados / "sessao.json"
    if plano_path.exists() and json.loads(plano_path.read_text()) != plano:
        raise ValueError("O plano difere do registrado; não iniciar outra rodada para contornar.")
    if sessao.exists() and json.loads(sessao.read_text())["usuario_id"] != identidade["usuario_id"]:
        raise ValueError("A rodada pertence a outro usuário.")
    salvar(plano_path, plano)
    salvar(sessao, {"usuario_id": identidade["usuario_id"]})
    for item in plano["casos"]:
        registro = executar_caso(
            como_caso(item), pasta, chamar, Decimal(plano["orcamento_planejamento_aws_usd"])
        )
        tarefa = registro.get("tarefa") or {}
        if tarefa.get("orcamento", {}).get("reservado_unidades", 0):
            print(
                f"{item['nome']}: reserva preservada; caso não será reenviado. "
                "Os próximos pedidos são casos independentes.",
                flush=True,
            )


def executar_com_login(plano: dict[str, Any], pasta: Path, email: str) -> None:
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config

    with closing(
        boto3.client(
            "cognito-idp",
            region_name="us-east-1",
            config=Config(signature_version=UNSIGNED, retries={"total_max_attempts": 1}),
        )
    ) as cognito:
        auth = cognito.initiate_auth(
            ClientId=CLIENTE,
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={
                "USERNAME": email,
                "PASSWORD": getpass("Senha Cognito (somente memória): "),
            },
        )
    token = auth["AuthenticationResult"]["AccessToken"]
    del auth

    def chamar(caminho: str, dados: dict[str, str] | None = None) -> dict[str, Any]:
        request = Request(
            API + caminho,
            data=json.dumps(dados).encode() if dados is not None else None,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=40) as response:
                documento: dict[str, Any] = json.load(response)
                return documento
        except HTTPError as erro:
            if erro.code == 503 and dados is not None:
                documento = json.loads(erro.read())
                if documento.get("tarefa_id"):
                    return documento
            raise RuntimeError(
                f"HTTP {erro.code}; preservar a rodada e não repetir POST."
            ) from None

    executar_rodada(plano, pasta, chamar)


def consolidar(plano: dict[str, Any], pasta: Path) -> dict[str, Any]:
    revisao_path = pasta / "avaliacao-manual.json"
    revisoes = json.loads(revisao_path.read_text()) if revisao_path.exists() else {}
    registros = []
    ids: set[str] = set()
    gasto = reserva = entrada = saida = acertos = 0
    estimativa = Decimal(0)
    for item in plano["casos"]:
        nome = item["nome"]
        caminho = pasta / f"{nome}.json"
        registro = json.loads(caminho.read_text()) if caminho.exists() else {}
        tarefa = registro.get("tarefa") or {}
        tarefa_id = registro.get("tarefa_id")
        if tarefa_id and tarefa_id in ids:
            raise ValueError("Uma tarefa não pode contar como dois casos.")
        if tarefa_id:
            ids.add(tarefa_id)
        estado = tarefa.get("orcamento", {})
        gasto += estado.get("gasto_confirmado_unidades", 0)
        reserva += estado.get("reservado_unidades", 0)
        uso = tarefa.get("resultado", {}).get("uso_modelo", {})
        entrada += uso.get("inputTokens", 0)
        saida += uso.get("outputTokens", 0)
        estimativa += (
            custo_estimado(tarefa) if tarefa else Decimal(registro.get("estimativa_usd", "0"))
        )
        erros = conferir(como_caso(item), tarefa) if tarefa else ["Sem resultado terminal."]
        revisao = revisoes.get(nome, {})
        hash_registro = (
            hashlib.sha256(caminho.read_bytes()).hexdigest() if caminho.exists() else None
        )
        if revisao and revisao.get("sha256_registro") != hash_registro:
            raise ValueError(f"A revisão manual não corresponde ao registro: {nome}.")
        correta = revisao.get("correta") is True and not erros
        if revisao and (
            not revisao.get("justificativa") or type(revisao.get("correta")) is not bool
        ):
            raise ValueError("Revisão exige decisão booleana e justificativa.")
        acertos += int(correta)
        registros.append(
            {
                "caso": nome,
                "tarefa_id": tarefa_id,
                "status": tarefa.get("status", "nao_concluido"),
                "sha256_registro": hash_registro,
                "baseline_correta": item["baseline_correta"],
                "revisao": revisao,
                "agente_correto": correta,
                "erros_financeiros_ou_execucao": erros,
                "gasto_unidades": estado.get("gasto_confirmado_unidades", 0),
                "reservado_unidades": estado.get("reservado_unidades", 0),
            }
        )
    total = len(registros)
    baseline = sum(int(c["baseline_correta"]) for c in registros)
    return {
        "tipo": "Rodada independente; avaliações manuais vinculadas ao hash de cada resposta.",
        "total_planejado": total,
        "tarefas_com_id": len(ids),
        "avaliacoes_manuais": sum(bool(c["revisao"]) for c in registros),
        "baseline_acertos": baseline,
        "agente_acertos": acertos,
        "baseline_percentual": Decimal(baseline) * 100 / total,
        "agente_percentual": Decimal(acertos) * 100 / total,
        "variacao_pontos_percentuais": Decimal(acertos - baseline) * 100 / total,
        "gasto_confirmado_usdc_teste": Decimal(gasto) / MILHAO,
        "reserva_pendente_usdc_teste": Decimal(reserva) / MILHAO,
        "estimativa_aws_com_margem_usd": estimativa,
        "tokens_entrada": entrada,
        "tokens_saida": saida,
        "casos": registros,
        "limites": [
            "Casos planejados sem conclusão ou revisão não contam como acerto.",
            "Baseline local sobre dados fictícios; não mede desempenho humano.",
            "Não representa taxa de acerto em produção nem experimento A/B.",
            "Estimativa por tokens com margem; não é leitura ou teto da fatura AWS.",
            "Comprovantes são os registros do backend, sem nova verificação on-chain.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plano", type=Path, default=PLANO)
    parser.add_argument("--pasta", type=Path, default=PASTA)
    parser.add_argument("--consolidar", action="store_true")
    parser.add_argument("--executar", action="store_true")
    parser.add_argument("--email")
    args = parser.parse_args()
    plano = carregar_plano(args.plano)
    if args.consolidar and args.executar:
        parser.error("Execute e consolide em comandos separados.")
    if args.executar:
        if not args.email:
            parser.error("Informe --email de uma conta convidada.")
        executar_com_login(plano, args.pasta, args.email)
    elif args.consolidar:
        relatorio = consolidar(plano, args.pasta)
        destino = args.pasta / "consolidado.json"
        salvar(destino, json.loads(json.dumps(relatorio, default=str)))
        print(json.dumps(relatorio, default=str, ensure_ascii=False, indent=2))
    else:
        print(
            f"Plano: {len(plano['casos'])} pedidos; até {plano['limite_usdc_teste']} USDC de teste."
        )
        for item in plano["casos"]:
            print(f"{item['nome']}: {item['criterio']}")
        print("Planejamento local; nenhuma chamada AWS, compra ou inferência.")


if __name__ == "__main__":
    main()
