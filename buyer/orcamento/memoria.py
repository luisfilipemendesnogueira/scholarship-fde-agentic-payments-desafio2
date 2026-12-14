"""Controle de orçamento de uma tarefa dentro de um processo."""

from threading import Lock
from typing import Protocol
from uuid import uuid4


class OrcamentoDaTarefa(Protocol):
    """Operações de orçamento usadas pelo fluxo de pagamento."""

    def reservar(self, valor: int) -> str: ...

    def confirmar(self, identificador: str) -> None: ...

    def estado(self) -> dict[str, int]: ...


class Orcamento:
    def __init__(self, teto: int) -> None:
        if type(teto) is not int or teto < 0:
            raise ValueError("O teto precisa ser um inteiro não negativo.")

        self._teto = teto
        self._gasto = 0
        self._reservas: dict[str, int] = {}
        self._confirmadas: set[str] = set()
        self._lock = Lock()

    def reservar(self, valor: int) -> str:
        if type(valor) is not int or valor <= 0:
            raise ValueError("O valor precisa ser um inteiro positivo.")

        with self._lock:
            disponivel = self._teto - self._gasto - sum(self._reservas.values())

            if valor > disponivel:
                raise ValueError("Teto insuficiente: compra bloqueada antes da assinatura.")

            identificador = str(uuid4())
            self._reservas[identificador] = valor
            return identificador

    def confirmar(self, identificador: str) -> None:
        with self._lock:
            if identificador in self._confirmadas:
                return

            if identificador not in self._reservas:
                raise ValueError("Reserva não encontrada.")

            valor = self._reservas.pop(identificador)
            self._gasto += valor
            self._confirmadas.add(identificador)

    def estado(self) -> dict[str, int]:
        with self._lock:
            pendente = sum(self._reservas.values())

            return {
                "teto_unidades": self._teto,
                "gasto_confirmado_unidades": self._gasto,
                "reservado_unidades": pendente,
                "disponivel_unidades": self._teto - self._gasto - pendente,
            }
