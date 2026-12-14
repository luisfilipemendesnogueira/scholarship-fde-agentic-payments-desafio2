"""Criação e execução do agente comprador."""

from datetime import date
from decimal import Decimal
from typing import Any

from strands import Agent
from strands.agent.conversation_manager import NullConversationManager
from strands.models.model import Model
from strands.tools.decorator import DecoratedFunctionTool

from buyer.agente.horarios import normalizar_instantes
from buyer.agente.prompt import PROMPT_SISTEMA
from buyer.orcamento.memoria import OrcamentoDaTarefa


def criar_agente(
    modelo: Model,
    ferramentas: dict[str, DecoratedFunctionTool[..., dict[str, Any]]],
    data_atual: date,
) -> Agent:
    return Agent(
        model=modelo,
        system_prompt=(
            PROMPT_SISTEMA
            + f"\nData atual da tarefa: {data_atual.isoformat()}."
            + "\nConsidere o fuso America/Sao_Paulo."
        ),
        tools=list(ferramentas.values()),
        conversation_manager=NullConversationManager(),
        context_manager=False,
        callback_handler=None,
        retry_strategy=None,
    )


def executar_agente(
    agente: Agent,
    pedido: str,
    orcamento: OrcamentoDaTarefa,
) -> dict[str, Any]:
    if not pedido.strip():
        raise ValueError("O pedido não pode estar vazio.")

    resultado = agente(
        normalizar_instantes(pedido),
        limits={
            "turns": 6,
            "total_tokens": 30_000,
            "output_tokens": 5_000,
        },
    )

    estado = orcamento.estado()

    return {
        "status": (
            "concluida"
            if resultado.stop_reason == "end_turn" and estado["reservado_unidades"] == 0
            else "interrompida"
        ),
        "resposta": str(resultado),
        "motivo_encerramento": resultado.stop_reason,
        "uso_modelo": dict(resultado.metrics.accumulated_usage),
        "gasto_usdc_teste": format(
            Decimal(estado["gasto_confirmado_unidades"]) / Decimal(1_000_000),
            ".6f",
        ),
        "reservado_usdc_teste": format(
            Decimal(estado["reservado_unidades"]) / Decimal(1_000_000),
            ".6f",
        ),
        "orcamento": estado,
    }
