"""Respostas de consultas e viabilidade calculadas com dados confirmados."""

import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from buyer.agente.comparacao_agenda import comparar_agendas
from buyer.agente.escopo import filtrar_consultas, precisa_chegada
from buyer.agente.horarios import FUSO, descrever_margem, diferenca_minutos, mensagem_atual

NUMEROS = {
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "três": 3,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
    "dez": 10,
}
GRUPO = re.compile(
    r"\b(\d+|" + "|".join(NUMEROS) + r")\s+(?:pessoas|integrantes|adultos|ingressos)\b", re.I
)
SOMOS = re.compile(r"\bsomos\s+(\d+|" + "|".join(NUMEROS) + r")\b", re.I)
REAIS = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[,.]\d{1,2})?)\b(?![.,]\d)", re.I
)


def restricoes(pedido: str) -> tuple[int | None, Decimal | None]:
    """Extrai somente limites explícitos, sem adivinhar linguagem não reconhecida.

    Textos do agente no histórico não fornecem tamanho de grupo nem orçamento.
    Valores conflitantes na mesma mensagem exigem esclarecimento.
    """
    historico, separador, atual = pedido.rpartition("Pedido atual do viajante:\n")
    mensagens = re.findall(r"Viajante: (.*?)\nAgente:", historico, re.S) if separador else []
    mensagens.append(atual if separador else pedido)
    pessoas = None
    limite = None
    for mensagem in mensagens:
        grupos = {
            int(v) if v.isdigit() else NUMEROS[v.casefold()]
            for v in GRUPO.findall(mensagem) + SOMOS.findall(mensagem)
        }
        valores = {
            Decimal(v.replace(".", "").replace(",", "."))
            if "," in v or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", v)
            else Decimal(v)
            for v in REAIS.findall(mensagem)
        }
        if grupos:
            pessoas = next(iter(grupos)) if len(grupos) == 1 else None
        if valores:
            limite = next(iter(valores)) if len(valores) == 1 else None
    return pessoas, limite


def brl(valor: Decimal) -> str:
    return "R$ " + format(valor, ".2f").replace(".", ",")


def explicar_contexto(pedido: str) -> str | None:
    """Recalcula uma comparação explícita do histórico, sem revalidar vagas.

    Só trata a pergunta sobre uma sessão com horário e uma única chegada na
    última resposta. Não usa a conclusão anterior de antecedência/atraso.
    """
    historico, separador, atual = pedido.rpartition("Pedido atual do viajante:\n")
    if not separador or not re.search(r"por que|porquê|explique|descart", atual, re.I):
        return None
    sessao = re.search(r"(?:sessão|sessao)(?:\s+das?)?\s+(\d{1,2})[h:](\d{2})", atual, re.I)
    turnos = re.findall(r"Viajante: (.*?)\nAgente: (.*?)(?=\n\nViajante:|$)", historico, re.S)
    if not sessao or not turnos:
        return None
    pergunta, resposta = turnos[-1]
    resposta = resposta.replace("*", "")
    iso = re.findall(r"Chegada estimada:\s*(\d{4}-\d{2}-\d{2}T[^\s]+)", resposta, re.I)
    datas = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", pergunta))
    horas = set(
        re.findall(r"chegada(?: estimada)?\s*(?:às?\s*)?:?\s*(\d{1,2})[h:](\d{2})", resposta, re.I)
    )
    try:
        if len(iso) == 1:
            chegada = datetime.fromisoformat(iso[0].rstrip(".,")).astimezone(FUSO)
        elif len(datas) == len(horas) == 1:
            hora, minuto = next(iter(horas))
            chegada = datetime.combine(
                date.fromisoformat(next(iter(datas))), time(int(hora), int(minuto)), FUSO
            )
        else:
            return None
        dia_sessao = date.fromisoformat(next(iter(datas))) if len(datas) == 1 else chegada.date()
        inicio = datetime.combine(dia_sessao, time(int(sessao[1]), int(sessao[2])), FUSO)
    except ValueError:
        return None
    margem = diferenca_minutos(chegada, inicio)
    return (
        f"Com base nos horários registrados na conversa, chegada em {chegada:%Y-%m-%d às %H:%M} "
        f"e sessão em {inicio:%Y-%m-%d às %H:%M}: {descrever_margem(margem)}. "
        + (
            "A chegada seria após o início, por isso essa sessão não atende ao deslocamento."
            if margem < 0
            else "A chegada não seria após o início; esse motivo não justifica descartar a sessão."
        )
        + " Esta explicação não confirma vagas atuais nem compra outra consulta."
    )


def avaliar_sessoes(
    dados: dict[str, Any],
    chegada: datetime | None,
    pessoas: int,
    limite: Decimal | None,
) -> list[dict[str, Any]]:
    if type(pessoas) is not int or pessoas <= 0:
        raise ValueError("Informe um número positivo de pessoas.")
    if limite is not None and (not limite.is_finite() or limite < 0):
        raise ValueError("Limite em reais inválido.")
    avaliacoes = []
    for sessao in dados["sessoes"]:
        inicio = datetime.combine(
            date.fromisoformat(dados["data"]), time.fromisoformat(sessao["horario"]), FUSO
        )
        preco = Decimal(str(sessao["preco_final_brl"]))
        vagas = sessao["vagas_disponiveis"]
        if not preco.is_finite() or preco < 0 or type(vagas) is not int or vagas < 0:
            raise ValueError("Dados de bilheteria inválidos.")
        total = preco * pessoas
        margem = None if chegada is None else diferenca_minutos(chegada, inicio)
        motivos = []
        if vagas < pessoas:
            motivos.append(f"{vagas} vagas não comportam {pessoas} pessoas")
        if limite is not None and total > limite:
            motivos.append(f"{brl(total)} ultrapassam o limite de {brl(limite)}")
        if margem is not None and margem < 0:
            motivos.append(descrever_margem(margem))
        avaliacoes.append(
            {
                "horario": inicio.strftime("%H:%M"),
                "vagas": vagas,
                "preco": preco,
                "total": total,
                "margem": margem,
                "motivos": motivos,
                "viavel": not motivos and margem is not None and limite is not None,
            }
        )
    return avaliacoes


def bilheteria_descarta_todas(
    dados: dict[str, Any],
    destino: str,
    pessoas: int | None,
    limite: Decimal | None,
) -> bool:
    """Verifica se vagas ou preço já eliminam todas as sessões."""
    if pessoas is None or pessoas <= 0:
        return False

    sessoes = [s for s in dados.get("sessoes", []) if s.get("atracao_id") == destino]
    if not sessoes:
        return False

    avaliacoes = avaliar_sessoes({**dados, "sessoes": sessoes}, None, pessoas, limite)
    return bool(avaliacoes) and all(avaliacao["motivos"] for avaliacao in avaliacoes)


def resposta_consultas(consultas: list[dict[str, Any]], pedido: str) -> str:
    pessoas, limite = restricoes(pedido)
    consultas = filtrar_consultas(consultas, pedido)
    linhas = []
    mobilidades = [c["dados_recebidos"] for c in consultas if c["servico"] == "mobilidade"]
    exigir_chegada = precisa_chegada(pedido) or bool(mobilidades)
    for consulta in consultas:
        dados = consulta["dados_recebidos"]
        servico = consulta["servico"]
        if servico == "mobilidade":
            meio = {"onibus": "ônibus", "a_pe": "a pé"}.get(dados["meio"], dados["meio"])
            linhas.append(
                f"Trajeto de {meio}: {dados['origem']} → {dados['destino']}. "
                f"Duração: {dados['duracao_minutos']} minutos. "
                f"Chegada estimada: {dados['chegada_estimada']}."
            )
            continue
        linhas.append(
            f"{'Bilheteria' if servico == 'bilheteria' else 'Agenda'} para {dados['data']}:"
        )
        if not dados.get("sessoes"):
            linhas.append(
                "Não há programação cadastrada para essa data. "
                "Isso não significa que os locais estejam fechados."
            )
            continue
        if servico == "bilheteria" and pessoas:
            avaliacoes = []
            for sessao in dados["sessoes"]:
                trajetos = [
                    m
                    for m in mobilidades
                    if m["destino"] == sessao["atracao_id"]
                    and datetime.fromisoformat(m["saida"]).astimezone(FUSO).date().isoformat()
                    == dados["data"]
                ]
                chegada = (
                    datetime.fromisoformat(trajetos[0]["chegada_estimada"])
                    if len(trajetos) == 1
                    else None
                )
                avaliacao = avaliar_sessoes(
                    {**dados, "sessoes": [sessao]}, chegada, pessoas, limite
                )[0]
                if not exigir_chegada:
                    avaliacao["viavel"] = not avaliacao["motivos"]
                avaliacao["atividade"] = sessao["atividade"]
                avaliacao["atracao_id"] = sessao["atracao_id"]
                avaliacoes.append(avaliacao)
            for a in avaliacoes:
                detalhe = "; ".join(a["motivos"]) or (
                    "vagas e preço atendem aos limites informados"
                    if limite is not None
                    else "vagas suficientes; limite em reais não informado"
                )
                margem = (
                    ""
                    if a["margem"] is None or a["margem"] < 0
                    else f"; {descrever_margem(a['margem'])}"
                )
                linhas.append(
                    f"- {a['horario']} — {a['atividade']} ({a['atracao_id']}): {a['vagas']} vagas informadas; {brl(a['preco'])} por pessoa; "
                    f"total para {pessoas}: {brl(a['total'])}. {detalhe}{margem}."
                )
            viaveis = [
                f"{a['horario']} — {a['atividade'].removesuffix(' — demonstração fictícia')} "
                f"({a['atracao_id'].replace('-', ' ').title()}), "
                f"{brl(a['preco'])} por pessoa e {brl(a['total'])} para {pessoas}"
                for a in avaliacoes
                if a["viavel"]
            ]
            if viaveis:
                criterio = (
                    "vagas, orçamento e chegada"
                    if exigir_chegada
                    else ("vagas e orçamento" if limite is not None else "vagas para o grupo")
                )
                linhas.insert(0, f"Sessões que atendem a {criterio}: " + "; ".join(viaveis) + ".")
                if not exigir_chegada:
                    linhas.append(
                        "A conclusão considera vagas e os preços informados; deslocamento não foi avaliado."
                    )
            elif all(a["motivos"] for a in avaliacoes):
                linhas.append(
                    "Nenhuma sessão atende a todas as restrições informadas. Não recomendo uma sessão para o grupo nessas condições."
                )
            else:
                linhas.append(
                    "Não é possível confirmar a chegada às sessões sem o trajeto necessário. "
                    "Vagas e preços acima não comprovam a viabilidade do deslocamento."
                )
            continue
        for sessao in dados.get("sessoes", []):
            atividade = (
                f"{sessao['atividade']} ({sessao['atracao_id']}); "
                f"{sessao['duracao_minutos']} minutos; "
            )
            if servico == "agenda":
                linhas.append(
                    f"- {sessao['horario'][:5]}: {atividade}{brl(Decimal(str(sessao['preco_referencia_brl'])))} de referência; não confirma vagas nem preço final."
                )
            else:
                linhas.append(
                    f"- {sessao['horario'][:5]}: {atividade}{sessao['vagas_disponiveis']} vagas informadas; {brl(Decimal(str(sessao['preco_final_brl'])))} por pessoa."
                )
    return "\n\n".join(linhas)


def finalizar_relato(
    resultado: dict[str, Any], pedido: str, comparacoes: list[str], recusas: list[str] | None = None
) -> None:
    """Não deixa o modelo substituir dados pagos ou cálculos financeiros.

    O modelo continua escolhendo consultas e respondendo sobre o catálogo gratuito.
    Não usa respostas de histórico como comprovação de novas compras.
    """
    estado = resultado["orcamento"]
    consultas = resultado.get("consultas_confirmadas", [])
    if resultado.get("limitacao_orcamento") and not (recusas and estado["reservado_unidades"]):
        return
    linhas = []
    if consultas:
        linhas.append(comparar_agendas(consultas, pedido) or resposta_consultas(consultas, pedido))
        if recusas:
            linhas.extend(dict.fromkeys(recusas))
    elif explicacao := explicar_contexto(pedido):
        linhas.append(explicacao)
    elif comparacoes:
        linhas.extend(comparacoes)
    elif recusas:
        linhas.extend(dict.fromkeys(recusas))
    elif any(p in mensagem_atual(pedido).casefold() for p in ("orçamento", "orcamento", "teto")):
        linhas.append("Orçamento deste pedido (USDC de teste):")
        for campo, nome in (("teto_unidades", "Teto"), ("disponivel_unidades", "Disponível")):
            linhas.append(f"{nome}: {Decimal(estado[campo]) / 1_000_000:.6f}.")
        linhas.append("O teto é fixo durante a execução; autorizações pelo chat não o aumentam.")
    if estado["reservado_unidades"]:
        linhas.append(
            "Há pagamento sem confirmação e reserva pendente. Não repita a compra automaticamente; é necessário verificar a liquidação."
        )
    if not linhas:
        return
    linhas.append(
        f"Gasto confirmado: {Decimal(estado['gasto_confirmado_unidades']) / 1_000_000:.6f} USDC de teste. "
        f"Reserva pendente: {Decimal(estado['reservado_unidades']) / 1_000_000:.6f} USDC de teste."
    )
    linhas.append(
        "Programação, preços, vagas e trajetos são simulados. Consultas não reservam ingressos. Reutilizar uma consulta nesta tarefa não gera outra cobrança."
    )
    resultado["resposta"] = "\n\n".join(linhas)
