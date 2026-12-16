"""Comparação de música por preço de referência, com dados de agendas confirmadas."""

import re
from decimal import Decimal
from typing import Any

from buyer.agente.horarios import mensagem_atual

PEDIDO_MUSICA = re.compile(r"\b(?:ouvir|escutar)\s+m[uú]sica\b", re.I)
ATIVIDADE_MUSICAL = re.compile(r"\bm[uú]sica\b|\bapresenta[cç][aã]o musical\b", re.I)
LIMITE_PESSOA = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[,.]\d{1,2})?)"
    r"\s+por\s+(?:pessoa|ingresso)\b",
    re.I,
)


def comparar_agendas(consultas: list[dict[str, Any]], pedido: str) -> str | None:
    """Filtra intenção explícita de ouvir música, sem inferir outras preferências.

    Só compara agendas confirmadas e um limite explícito por pessoa. Para outros
    interesses, limites ambíguos ou consultas de outro tipo, mantém o relatório
    geral. A conclusão trata apenas do preço de referência nas datas consultadas.
    """
    atual = mensagem_atual(pedido)
    if (
        not consultas
        or any(c["servico"] != "agenda" for c in consultas)
        or not PEDIDO_MUSICA.search(atual)
        or re.search(r"\b(?:n[aã]o|sem)\b.{0,40}\bm[uú]sica\b", atual, re.I)
    ):
        return None
    valores = LIMITE_PESSOA.findall(atual)
    if len(valores) != 1:
        return None
    valor = valores[0]
    limite = Decimal(
        valor.replace(".", "").replace(",", ".")
        if "," in valor or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", valor)
        else valor
    )

    # Não usa a resposta do modelo nem uma agenda de outra tarefa como prova.
    grupos: dict[tuple[str, str, str, Decimal], set[str]] = {}
    datas = sorted({c["dados_recebidos"]["data"] for c in consultas})
    for consulta in consultas:
        dados = consulta["dados_recebidos"]
        for sessao in dados.get("sessoes", []):
            if not ATIVIDADE_MUSICAL.search(sessao["atividade"]):
                continue
            preco = Decimal(str(sessao["preco_referencia_brl"]))
            if not preco.is_finite() or preco < 0:
                return None
            chave = (dados["data"], sessao["atividade"], sessao["atracao_id"], preco)
            grupos.setdefault(chave, set()).add(sessao["horario"][:5])

    def brl(quantia: Decimal) -> str:
        return "R$ " + format(quantia, ".2f").replace(".", ",")

    def descrever(chave: tuple[str, str, str, Decimal]) -> str:
        data, atividade, local, preco = chave
        nome = atividade.removesuffix(" — demonstração fictícia")
        return (
            f"{nome} em {data}, no {local.replace('-', ' ').title()}, "
            f"às {' ou '.join(sorted(grupos[chave]))}, por {brl(preco)} de referência por pessoa"
        )

    cabem = [chave for chave in sorted(grupos) if chave[3] <= limite]
    linhas = [
        "Pelo preço de referência, cabe no limite informado: "
        + "; ".join(descrever(chave) for chave in cabem)
        + "."
        if cabem
        else f"Nenhuma opção musical nas agendas consultadas cabe em {brl(limite)} por pessoa."
    ]
    linhas.append("Comparação restrita às datas consultadas: " + ", ".join(datas) + ".")
    for chave in sorted(grupos):
        margem = chave[3] - limite
        situacao = (
            f"fica {brl(margem)} acima do limite" if margem > 0 else "cabe no limite de referência"
        )
        linhas.append(f"- {descrever(chave)}: {situacao}.")
    datas_com_musica = {chave[0] for chave in grupos}
    for data in datas:
        if data not in datas_com_musica:
            linhas.append(f"- {data}: não há sessão musical identificada na agenda consultada.")
    linhas.append(
        "Preços de referência não confirmam preço final nem vagas. "
        "Esta comparação não verifica deslocamento."
    )
    return "\n\n".join(linhas)
