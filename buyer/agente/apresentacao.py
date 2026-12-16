"""Formatação para o viajante, sem alterar dados ou decisões financeiras."""

from datetime import date, datetime
from typing import Any

from buyer.agente.horarios import FUSO


def nome_local(identificador: str) -> str:
    palavras = identificador.replace("-", " ").split()
    return " ".join(
        p if i and p in {"da", "das", "de", "do", "dos"} else p.capitalize()
        for i, p in enumerate(palavras)
    )


def nome_atividade(atividade: str) -> str:
    return atividade.removesuffix(" — demonstração fictícia")


def data_legivel(valor: str) -> str:
    return date.fromisoformat(valor).strftime("%d/%m/%Y")


def hora_legivel(valor: str) -> str:
    hora, minuto = valor[:5].split(":")
    return f"{int(hora)}h" + (minuto if minuto != "00" else "")


def duracao_legivel(minutos: int) -> str:
    if minutos < 60:
        return f"{minutos} minutos"
    horas, resto = divmod(minutos, 60)
    return f"{horas}h" + (f"{resto:02d}" if resto else "")


def texto_trajeto(dados: dict[str, Any]) -> str:
    meio = {"onibus": "De ônibus", "a_pe": "A pé"}.get(dados["meio"], f"De {dados['meio']}")
    saida = datetime.fromisoformat(dados["saida"]).astimezone(FUSO)
    chegada = datetime.fromisoformat(dados["chegada_estimada"]).astimezone(FUSO)
    return (
        f"{meio}, o trajeto de **{nome_local(dados['origem'])} "
        f"até {nome_local(dados['destino'])}** leva cerca de "
        f"**{duracao_legivel(dados['duracao_minutos'])}**.\n\n"
        f"Saindo às **{hora_legivel(saida.strftime('%H:%M'))}**, "
        f"a chegada estimada é às **{hora_legivel(chegada.strftime('%H:%M'))} "
        f"de {chegada:%d/%m/%Y}**."
    )
