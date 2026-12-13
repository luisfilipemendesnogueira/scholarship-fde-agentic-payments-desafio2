"""Modelo local com respostas programadas para os testes."""

import json
from collections.abc import AsyncGenerator
from typing import Any

from pydantic import BaseModel
from strands.models.model import Model
from strands.types.content import Messages
from strands.types.streaming import StreamEvent
from strands.types.tools import ToolSpec


class ModeloSimulado(Model):
    def __init__(self, roteiro: list[dict[str, Any]]) -> None:
        self.roteiro = roteiro
        self.chamadas = 0
        self._config: dict[str, Any] = {
            "model_id": "modelo-simulado",
        }

    def update_config(self, **model_config: Any) -> None:
        self._config.update(model_config)

    def get_config(self) -> dict[str, Any]:
        return self._config.copy()

    def structured_output(
        self,
        output_model: type[BaseModel],
        prompt: Messages,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[dict[str, Any], None]:
        raise NotImplementedError("Este teste não usa saída estruturada.")

    async def stream(
        self,
        messages: Messages,
        tool_specs: list[ToolSpec] | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[StreamEvent, None]:
        resposta = self.roteiro[self.chamadas]
        self.chamadas += 1

        yield {"messageStart": {"role": "assistant"}}

        if "ferramenta" in resposta:
            yield {
                "contentBlockStart": {
                    "contentBlockIndex": 0,
                    "start": {
                        "toolUse": {
                            "toolUseId": f"chamada-{self.chamadas}",
                            "name": resposta["ferramenta"],
                        }
                    },
                }
            }

            yield {
                "contentBlockDelta": {
                    "contentBlockIndex": 0,
                    "delta": {"toolUse": {"input": json.dumps(resposta.get("argumentos", {}))}},
                }
            }

            yield {"contentBlockStop": {"contentBlockIndex": 0}}
            yield {"messageStop": {"stopReason": "tool_use"}}

        else:
            yield {
                "contentBlockStart": {
                    "contentBlockIndex": 0,
                    "start": {},
                }
            }

            yield {
                "contentBlockDelta": {
                    "contentBlockIndex": 0,
                    "delta": {"text": resposta["texto"]},
                }
            }

            yield {"contentBlockStop": {"contentBlockIndex": 0}}
            yield {"messageStop": {"stopReason": "end_turn"}}

        yield {
            "metadata": {
                "usage": {
                    "inputTokens": 10,
                    "outputTokens": 10,
                    "totalTokens": 20,
                }
            }
        }
