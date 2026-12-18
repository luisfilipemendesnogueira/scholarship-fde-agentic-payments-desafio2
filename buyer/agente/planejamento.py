"""Respostas de consultas e viabilidade calculadas com dados confirmados."""

import re
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from buyer.agente.apresentacao import (
    data_legivel,
    duracao_legivel,
    hora_legivel,
    nome_atividade,
    nome_local,
    texto_trajeto,
)
from buyer.agente.comparacao_agenda import comparar_agendas
from buyer.agente.escopo import filtrar_consultas, precisa_chegada
from buyer.agente.horarios import FUSO, descrever_margem, diferenca_minutos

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
    legiveis = re.findall(
        r"Chegada estimada:\s*(\d{2}:\d{2}) em (\d{2}/\d{2}/\d{4})", resposta, re.I
    )
    novas_chegadas = re.findall(
        r"(?:chegada estimada é às|vocês chegam por volta das)\s+"
        r"(\d{1,2})h(\d{2})? de (\d{2}/\d{2}/\d{4})",
        resposta,
        re.I,
    )
    datas = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", pergunta))
    horas = set(
        re.findall(r"chegada(?: estimada)?\s*(?:às?\s*)?:?\s*(\d{1,2})[h:](\d{2})", resposta, re.I)
    )
    try:
        if len(iso) == 1:
            chegada = datetime.fromisoformat(iso[0].rstrip(".,")).astimezone(FUSO)
        elif len(legiveis) == 1:
            hora, dia = legiveis[0]
            chegada = datetime.strptime(f"{dia} {hora}", "%d/%m/%Y %H:%M").replace(tzinfo=FUSO)
        elif len(novas_chegadas) == 1:
            hora, minuto, dia = novas_chegadas[0]
            chegada = datetime.strptime(f"{dia} {hora}:{minuto or '00'}", "%d/%m/%Y %H:%M").replace(
                tzinfo=FUSO
            )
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
        f"Com base nos horários registrados na conversa, chegada em {chegada:%d/%m/%Y às %H:%M} "
        f"e sessão em {inicio:%d/%m/%Y às %H:%M}: {descrever_margem(margem)}. "
        + (
            "A chegada seria após o início, por isso essa sessão não atende ao deslocamento."
            if margem < 0
            else "A chegada não seria após o início; esse motivo não justifica descartar a sessão."
        )
        + " As vagas não foram consultadas novamente."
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
    """Verifica se não há sessões ou se vagas/preço eliminam todas."""
    if dados.get("sessoes") == []:
        return True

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
    linhas: list[str] = []
    trajetos_utilizados: list[dict[str, Any]] = []
    mobilidades = [c["dados_recebidos"] for c in consultas if c["servico"] == "mobilidade"]
    exigir_chegada = precisa_chegada(pedido) or bool(mobilidades)
    for consulta in consultas:
        dados = consulta["dados_recebidos"]
        servico = consulta["servico"]
        if servico == "mobilidade":
            continue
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
                avaliacao["trajeto"] = trajetos[0] if len(trajetos) == 1 else None
                avaliacoes.append(avaliacao)
            for a in avaliacoes:
                a["descricao"] = (
                    f"{hora_legivel(a['horario'])} — {nome_atividade(a['atividade'])} "
                    f"({nome_local(a['atracao_id'])}), {brl(a['preco'])} por pessoa "
                    f"e {brl(a['total'])} para {pessoas} pessoas"
                )
            viaveis = sorted((a for a in avaliacoes if a["viavel"]), key=lambda a: a["horario"])
            if viaveis:
                escolhida = viaveis[0]
                justificativa = (
                    f"Há vagas para as **{pessoas} pessoas**, e os ingressos custam "
                    f"**{brl(escolhida['preco'])} por pessoa — "
                    f"{brl(escolhida['total'])} no total**"
                )
                if limite is not None:
                    justificativa += f", dentro do orçamento de **{brl(limite)}**"
                justificativa += "."
                linhas.append(
                    f"Recomendo a sessão das **{hora_legivel(escolhida['horario'])} "
                    f"de {nome_atividade(escolhida['atividade'])}**, no "
                    f"**{nome_local(escolhida['atracao_id'])}**, "
                    f"em **{data_legivel(dados['data'])}**.\n\n{justificativa}"
                )
                if trajeto := escolhida["trajeto"]:
                    trajetos_utilizados.append(trajeto)
                    saida = datetime.fromisoformat(trajeto["saida"]).astimezone(FUSO)
                    chegada = datetime.fromisoformat(trajeto["chegada_estimada"]).astimezone(FUSO)
                    meio = {"onibus": "de ônibus", "a_pe": "a pé"}.get(
                        trajeto["meio"], f"de {trajeto['meio']}"
                    )
                    linhas.append(
                        f"Saindo às **{hora_legivel(saida.strftime('%H:%M'))} {meio}**, "
                        f"vocês chegam por volta das **{hora_legivel(chegada.strftime('%H:%M'))} "
                        f"de {chegada:%d/%m/%Y}**, "
                        f"com **{duracao_legivel(escolhida['margem'])} de antecedência**."
                    )
                if len(viaveis) > 1:
                    linhas.append(
                        "Também atendem ao pedido: "
                        + "; ".join(a["descricao"] for a in viaveis[1:])
                        + "."
                    )
            elif all(a["motivos"] for a in avaliacoes):
                linhas.append("**Nenhuma das sessões consultadas atende ao pedido.**")
            else:
                linhas.append(
                    "**Ainda não consigo recomendar uma sessão**, porque não foi possível "
                    "confirmar a chegada. Falta verificar o trajeto para concluir."
                )
            for a in avaliacoes:
                if a["motivos"]:
                    motivos = []
                    if a["vagas"] < pessoas:
                        motivos.append("não há vagas para todo o grupo")
                    if limite is not None and a["total"] > limite:
                        motivos.append(
                            f"o total ultrapassa o orçamento em **{brl(a['total'] - limite)}**"
                        )
                    if a["margem"] is not None and a["margem"] < 0:
                        motivos.append(
                            f"vocês chegariam **{duracao_legivel(-a['margem'])} após o início**"
                        )
                    linhas.append(
                        f"A sessão das **{hora_legivel(a['horario'])}** "
                        f"({nome_local(a['atracao_id'])}) foi descartada porque "
                        + "; ".join(motivos)
                        + "."
                    )
                elif not viaveis:
                    linhas.append(f"- {a['descricao']}; {a['vagas']} vagas informadas.")
            if all(a["motivos"] for a in avaliacoes):
                linhas.append(
                    "Por isso, não recomendo nenhuma dessas opções nas condições informadas."
                )
            continue
        linhas.append(f"Para **{data_legivel(dados['data'])}**, encontrei estas opções:")
        for sessao in dados.get("sessoes", []):
            atividade = (
                f"{nome_atividade(sessao['atividade'])} ({nome_local(sessao['atracao_id'])}); "
            )
            if servico == "agenda":
                linhas.append(
                    f"- **{hora_legivel(sessao['horario'])} — {atividade.rstrip('; ')}:** "
                    f"{brl(Decimal(str(sessao['preco_referencia_brl'])))} por pessoa."
                )
            else:
                linhas.append(
                    f"- **{hora_legivel(sessao['horario'])}:** {atividade}"
                    f"{sessao['vagas_disponiveis']} vagas informadas; "
                    f"{brl(Decimal(str(sessao['preco_final_brl'])))} por pessoa."
                )
        if servico == "agenda":
            linhas.append(
                "Esses preços são de referência; as vagas e o preço final ainda precisam ser confirmados."
            )
    linhas.extend(texto_trajeto(m) for m in mobilidades if m not in trajetos_utilizados)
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
    comparacao = None
    if consultas:
        comparacao = comparar_agendas(consultas, pedido)
        linhas.append(comparacao or resposta_consultas(consultas, pedido))
        if recusas and not estado["reservado_unidades"]:
            linhas.extend(dict.fromkeys(recusas))
    elif explicacao := explicar_contexto(pedido):
        linhas.append(explicacao)
    elif comparacoes:
        linhas.extend(comparacoes)
    elif recusas and not estado["reservado_unidades"]:
        linhas.extend(dict.fromkeys(recusas))
    if estado["reservado_unidades"]:
        linhas.append(
            "A consulta está em revisão. Confira o painel antes de tentar novamente. "
            "Não repita a compra antes dessa revisão."
        )
    if not linhas:
        return
    servicos = {c["servico"] for c in consultas}
    if not comparacao:
        if servicos == {"mobilidade"}:
            linhas.append("*Estimativa simulada.*")
        elif servicos == {"agenda"}:
            linhas.append("*Programação simulada.*")
        elif consultas:
            linhas.append("*Informações simuladas. A consulta não reserva ingressos.*")
    resultado["resposta"] = "\n\n".join(linhas)
