"""Simulação econômica local; usa JSON públicos, sem acessar redes ou contas."""

import argparse
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
PARAMETROS = RAIZ / "docs/analises/parametros-viabilidade.json"
SAIDA = RAIZ / "docs/evidencias/economia"
MILHAO = Decimal(1_000_000)
GB_BYTES = Decimal(1024**3)


def decimal(valor: Any) -> Decimal:
    numero = Decimal(str(valor))
    if not numero.is_finite() or numero < 0:
        raise ValueError("Os parâmetros monetários e de uso devem ser finitos e não negativos.")
    return numero


def inteiro(valor: Any, *, positivo: bool = False) -> int:
    if type(valor) is not int or valor < (1 if positivo else 0):
        raise ValueError("Volume e quantidades precisam ser inteiros válidos.")
    return valor


def carregar(caminho: Path = PARAMETROS) -> dict[str, Any]:
    documento: dict[str, Any] = json.loads(caminho.read_text())
    return documento


def custo_liquidacao(volume: int, franquia: int, tarifa: Decimal) -> Decimal:
    inteiro(volume)
    inteiro(franquia)
    return Decimal(max(0, volume - franquia)) * decimal(tarifa)


def calcular_seller(volume: int, parametros: dict[str, Any]) -> dict[str, Decimal]:
    n = Decimal(inteiro(volume, positivo=True))
    h = parametros["hipoteses_seller"]
    t = parametros["tarifas"]
    preco = decimal(parametros["preco_consulta_usdc"]) * decimal(parametros["usd_por_usdc_mainnet"])
    chamadas = Decimal(inteiro(h["requisicoes_por_venda"], positivo=True))

    lambda_unitario = chamadas * (
        decimal(t["lambda_requisicao_usd"])
        + decimal(h["lambda_gb"])
        * decimal(h["segundos_por_requisicao"])
        * decimal(t["lambda_gb_segundo_usd"])
    )
    api_unitario = chamadas * decimal(t["http_api_requisicao_usd"])
    saida_unitario = (
        Decimal(inteiro(h["bytes_saida_por_venda"])) / GB_BYTES * decimal(t["transferencia_gb_usd"])
    )
    kms_fixo = Decimal(inteiro(h["chaves_kms"])) * decimal(t["kms_chave_mes_usd"])
    aws_fixo = decimal(h["aws_complementar_fixo_usd"])
    dados_fixo = decimal(h["dados_fixos_mes_usd"])
    dados_variavel = n * decimal(h["dados_variaveis_consulta_usd"])
    liquidacao = custo_liquidacao(
        volume, inteiro(h["franquia_cdp_disponivel"]), decimal(t["cdp_liquidacao_excedente_usd"])
    )
    aws_variavel = n * (lambda_unitario + api_unitario + saida_unitario)
    total = kms_fixo + aws_fixo + dados_fixo + dados_variavel + liquidacao + aws_variavel
    receita = n * preco
    return {
        "receita_usd": receita,
        "kms_fixo_usd": kms_fixo,
        "aws_complementar_fixo_usd": aws_fixo,
        "dados_fixos_usd": dados_fixo,
        "lambda_usd": n * lambda_unitario,
        "http_api_usd": n * api_unitario,
        "transferencia_usd": n * saida_unitario,
        "aws_variavel_usd": aws_variavel,
        "dados_variaveis_usd": dados_variavel,
        "liquidacao_cdp_usd": liquidacao,
        "custo_total_usd": total,
        "resultado_usd": receita - total,
        "preco_equilibrio_usd": total / n,
        "custo_aws_unitario_usd": aws_variavel / n,
    }


def ler_medicao(parametros: dict[str, Any]) -> dict[str, Any]:
    caminho = RAIZ / parametros["fonte_medicao_buyer"]
    conteudo = caminho.read_bytes()
    registro = json.loads(conteudo)
    tarefa = registro.get("tarefa", registro)
    resultado = tarefa["resultado"]
    if resultado["modelo"] != parametros["modelo_buyer"]:
        raise ValueError("O modelo da referência difere do modelo precificado.")
    estado = tarefa["orcamento"]
    servicos = [c["servico"] for c in resultado["consultas_confirmadas"]]
    if (
        tarefa["status"] != "concluida"
        or estado["reservado_unidades"] != 0
        or servicos != ["bilheteria"]
    ):
        raise ValueError(
            "A referência do buyer deve ser uma tarefa concluída com só uma bilheteria."
        )
    uso = resultado["uso_modelo"]
    entrada = inteiro(uso["inputTokens"])
    saida = inteiro(uso["outputTokens"])
    if uso["totalTokens"] != entrada + saida or any(
        uso.get(campo, 0) for campo in ("cacheReadInputTokens", "cacheWriteInputTokens")
    ):
        raise ValueError("A referência exige precificação separada de cache ou revisão dos tokens.")
    preco = decimal(parametros["preco_consulta_usdc"])
    if Decimal(estado["gasto_confirmado_unidades"]) / MILHAO != preco:
        raise ValueError("O gasto registrado não corresponde ao preço nominal da referência.")
    duracao = datetime.fromisoformat(tarefa["atualizada_em"]) - datetime.fromisoformat(
        tarefa["criada_em"]
    )
    segundos = (
        Decimal(duracao.days * 86400 + duracao.seconds) + Decimal(duracao.microseconds) / MILHAO
    )
    return {
        "arquivo": parametros["fonte_medicao_buyer"],
        "sha256": hashlib.sha256(conteudo).hexdigest(),
        "tarefa_id": tarefa["tarefa_id"],
        "modelo": resultado["modelo"],
        "input_tokens": entrada,
        "output_tokens": saida,
        "total_tokens": entrada + saida,
        "duracao_tarefa_segundos": segundos,
        "gasto_confirmado_usdc_teste": preco,
        "observacao": "Uma tarefa observada; duração fim a fim não é duração faturada da Lambda.",
    }


def calcular_buyer(
    volume: int, parametros: dict[str, Any], medicao: dict[str, Any]
) -> dict[str, Decimal]:
    n = Decimal(inteiro(volume, positivo=True))
    h = parametros["hipoteses_buyer"]
    t = parametros["tarifas"]
    if inteiro(h["consultas_por_pedido"], positivo=True) != 1:
        raise ValueError("Este perfil usa uma consulta de bilheteria por pedido, como na medição.")
    preco = decimal(parametros["preco_consulta_usdc"]) * decimal(parametros["usd_por_usdc_mainnet"])
    inferencia = (
        Decimal(inteiro(medicao["input_tokens"])) * decimal(t["bedrock_milhao_tokens_entrada_usd"])
        + Decimal(inteiro(medicao["output_tokens"])) * decimal(t["bedrock_milhao_tokens_saida_usd"])
    ) / MILHAO
    kms_unitario = Decimal(inteiro(h["operacoes_kms_por_consulta"])) * decimal(
        t["kms_operacao_assimetrica_usd"]
    )
    worker_unitario = decimal(h["lambda_gb"]) * decimal(h["segundos_worker_por_pedido"]) * decimal(
        t["lambda_gb_segundo_usd"]
    ) + decimal(t["lambda_requisicao_usd"])
    plataforma_unitario = decimal(h["plataforma_variavel_pedido_usd"])
    kms_fixo = Decimal(inteiro(h["chaves_kms"])) * decimal(t["kms_chave_mes_usd"])
    aws_fixo = decimal(h["aws_complementar_fixo_usd"])
    hospedagem = parametros.get("hipoteses_amplify", {})
    armazenamento = decimal(hospedagem.get("gb_armazenados_mes", "0")) * decimal(
        hospedagem.get("usd_gb_armazenado_mes", "0")
    )
    transferencia = (
        n
        * decimal(hospedagem.get("bytes_servidos_por_pedido", "0"))
        / GB_BYTES
        * decimal(hospedagem.get("usd_gb_servido", "0"))
    )
    builds = decimal(hospedagem.get("minutos_build_remoto_mes", "0")) * decimal(
        hospedagem.get("usd_minuto_build", "0")
    )
    amplify = armazenamento + transferencia + builds
    total = (
        n * (preco + inferencia + kms_unitario + worker_unitario + plataforma_unitario)
        + kms_fixo
        + aws_fixo
        + amplify
    )
    return {
        "consultas_usd": n * preco,
        "inferencia_usd": n * inferencia,
        "inferencia_unitaria_usd": inferencia,
        "kms_operacoes_usd": n * kms_unitario,
        "kms_fixo_usd": kms_fixo,
        "worker_usd": n * worker_unitario,
        "plataforma_variavel_usd": n * plataforma_unitario,
        "aws_complementar_fixo_usd": aws_fixo,
        "amplify_armazenamento_usd": armazenamento,
        "amplify_transferencia_usd": transferencia,
        "amplify_build_usd": builds,
        "amplify_total_usd": amplify,
        "custo_total_usd": total,
        "custo_por_pedido_usd": total / n,
    }


def gerar_relatorio(parametros: dict[str, Any]) -> dict[str, Any]:
    medicao = ler_medicao(parametros)
    cenarios = []
    for volume in parametros["volumes_mensais"]:
        cenarios.append(
            {
                "volume": volume,
                "seller": calcular_seller(volume, parametros),
                "buyer": calcular_buyer(volume, parametros, medicao),
            }
        )
    sensibilidades = []
    for valor in parametros["sensibilidade_dados_variaveis_usd"]:
        alterado = {
            **parametros,
            "hipoteses_seller": {
                **parametros["hipoteses_seller"],
                "dados_variaveis_consulta_usd": valor,
            },
        }
        sensibilidades.append(
            {
                "dados_variaveis_consulta_usd": decimal(valor),
                "seller_10000": calcular_seller(10000, alterado),
            }
        )
    sem_franquia = {
        **parametros,
        "hipoteses_seller": {**parametros["hipoteses_seller"], "franquia_cdp_disponivel": 0},
    }
    return {
        "tipo": "Simulação Base Mainnet; nenhuma transação, consulta ao modelo ou leitura de fatura.",
        "parametros": parametros,
        "medicao_buyer": medicao,
        "cenarios": cenarios,
        "sensibilidade_dados": sensibilidades,
        "sensibilidade_sem_franquia": [
            {"volume": n, "seller": calcular_seller(n, sem_franquia)}
            for n in parametros["volumes_mensais"]
        ],
        "receita_buyer": None,
        "observacao_buyer": "Sem preço ou benefício monetário definido, não é calculado lucro do buyer.",
    }


def formatar_resumo(relatorio: dict[str, Any]) -> str:
    parametros = relatorio["parametros"]
    linhas = [
        "Simulação econômica — bilheteria na Base Mainnet",
        f"Região AWS: {parametros['regiao_aws']}; valores em USD; parâmetros de {parametros['data_referencia']}.",
        "Sem transações reais ou novas inferências.",
        "",
        "Medição de referência do buyer:",
    ]
    m = relatorio["medicao_buyer"]
    linhas.append(
        f"{m['tarefa_id']}: {m['input_tokens']} tokens de entrada, {m['output_tokens']} de saída; {m['duracao_tarefa_segundos']} s fim a fim."
    )
    for c in relatorio["cenarios"]:
        s, b = c["seller"], c["buyer"]
        linhas.extend(
            [
                "",
                f"Volume: {c['volume']} consultas/vendas e pedidos por mês",
                f"Seller: receita={s['receita_usd']:.2f}; custo={s['custo_total_usd']:.6f}; resultado={s['resultado_usd']:.6f}; preço de equilíbrio={s['preco_equilibrio_usd']:.9f}.",
                f"Buyer: consultas={b['consultas_usd']:.2f}; inferência={b['inferencia_usd']:.6f}; custo total={b['custo_total_usd']:.6f}; custo por pedido={b['custo_por_pedido_usd']:.9f}.",
            ]
        )
    linhas.extend(["", "Sensibilidade do seller em 10.000 vendas/mês:"])
    for c in relatorio["sensibilidade_dados"]:
        linhas.append(
            f"Dados por consulta={c['dados_variaveis_consulta_usd']}: resultado={c['seller_10000']['resultado_usd']:.6f}."
        )
    return "\n".join(linhas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parametros", type=Path, default=PARAMETROS)
    parser.add_argument("--salvar", action="store_true")
    parser.add_argument("--saida", type=Path, default=SAIDA)
    args = parser.parse_args()
    relatorio = gerar_relatorio(carregar(args.parametros))
    resumo = formatar_resumo(relatorio)
    print(resumo, end="")
    if args.salvar:
        args.saida.mkdir(parents=True, exist_ok=True)
        (args.saida / "calculos.json").write_text(
            json.dumps(relatorio, default=str, ensure_ascii=False, indent=2) + "\n"
        )
        (args.saida / "resumo.txt").write_text(resumo)
        print(f"Evidências: {args.saida}")


if __name__ == "__main__":
    main()
