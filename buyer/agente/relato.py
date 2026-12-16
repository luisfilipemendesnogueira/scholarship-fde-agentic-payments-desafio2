"""Explica ao viajante os limites das consultas concluídas."""

from decimal import Decimal, InvalidOperation
from typing import Any

from buyer.agente.apresentacao import data_legivel, hora_legivel


def aplicar_restricoes(
    resultado: dict[str, Any],
    bloqueios: list[dict[str, Any]],
    consultas: list[dict[str, Any]],
) -> None:
    resultado["consultas_confirmadas"] = consultas
    if not bloqueios:
        return
    estado = resultado["orcamento"]
    if estado["teto_unidades"] == 0:
        linhas = [
            "**Ainda não consigo concluir seu pedido**, porque as compras estão desativadas "
            "e não foi possível consultar os dados necessários.",
        ]
    else:
        linhas = [
            "**Ainda não consigo concluir seu pedido**, porque o limite de consultas foi atingido.",
        ]
    for consulta in consultas:
        if consulta["servico"] != "bilheteria":
            continue
        dados = consulta["dados_recebidos"]
        dia = data_legivel(dados["data"]) if dados.get("data") else "a data solicitada"
        linhas.append(f"O que consegui confirmar para {dia}:")
        for sessao in dados.get("sessoes", []):
            try:
                preco = Decimal(str(sessao["preco_final_brl"]))
                vagas = sessao["vagas_disponiveis"]
                horario = str(sessao["horario"])[:5]
                if not preco.is_finite() or preco < 0 or type(vagas) is not int or vagas < 0:
                    continue
            except (KeyError, ValueError, InvalidOperation):
                continue
            valor = format(preco, ".2f").replace(".", ",")
            linhas.append(
                f"- **{hora_legivel(horario)}:** {vagas} vagas informadas; R$ {valor} por pessoa."
            )
    servicos = {b["servico"] for b in bloqueios}
    if "bilheteria" in servicos:
        linhas.append("Não foi possível confirmar as vagas nem os preços finais dos ingressos.")
    if "mobilidade" in servicos:
        linhas.append(
            "Falta verificar o trajeto. Sem ele, não é possível confirmar a chegada "
            "e recomendar uma sessão."
        )
    linhas.append("*Informações simuladas. A consulta não reserva ingressos.*")
    resultado["resposta"] = "\n\n".join(linhas)
    resultado["limitacao_orcamento"] = True
