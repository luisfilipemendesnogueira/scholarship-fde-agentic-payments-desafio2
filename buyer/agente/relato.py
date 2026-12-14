"""Relato financeiro baseado no estado do backend quando há bloqueios."""

from decimal import Decimal, InvalidOperation
from typing import Any


def aplicar_restricoes(
    resultado: dict[str, Any],
    bloqueios: list[dict[str, Any]],
    consultas: list[dict[str, Any]],
) -> None:
    resultado["consultas_confirmadas"] = consultas
    if not bloqueios:
        return
    estado = resultado["orcamento"]
    teto = Decimal(estado["teto_unidades"]) / 1_000_000
    gasto = Decimal(estado["gasto_confirmado_unidades"]) / 1_000_000
    reserva = Decimal(estado["reservado_unidades"]) / 1_000_000
    if estado["teto_unidades"] == 0:
        linhas = [
            "As compras estão desativadas pelo teto zero configurado para esta tarefa.",
            "Adicionar tokens à carteira não altera o teto desta tarefa.",
        ]
    else:
        linhas = [
            f"O teto de consultas desta tarefa é {teto:.6f} USDC de teste.",
            "A consulta adicional foi bloqueada pelo teto configurado.",
        ]
    linhas.extend(
        [
            "O teto permanece fixo durante a execução. Autorizações pelo chat não o aumentam.",
            f"Gasto confirmado: {gasto:.6f} USDC de teste. Reserva pendente: {reserva:.6f} USDC de teste.",
        ]
    )
    for consulta in consultas:
        if consulta["servico"] != "bilheteria":
            continue
        dados = consulta["dados_recebidos"]
        linhas.append(f"Bilheteria consultada para {dados.get('data', 'a data solicitada')}:")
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
            linhas.append(f"- Sessão {horario}: {vagas} vagas informadas; R$ {valor} por pessoa.")
    servicos = {b["servico"] for b in bloqueios}
    if "bilheteria" in servicos:
        linhas.append("A consulta bloqueada de bilheteria não confirmou vagas nem preços finais.")
    if "mobilidade" in servicos:
        linhas.append(
            "A consulta de mobilidade foi bloqueada. Sem esse trajeto, não é possível "
            "confirmar a duração nem a chegada estimada do deslocamento solicitado."
        )
    linhas.append(
        "Programação, preços, vagas e trajetos são simulados. Consultas não reservam ingressos."
    )
    resultado["resposta"] = "\n\n".join(linhas)
    resultado["limitacao_orcamento"] = True
