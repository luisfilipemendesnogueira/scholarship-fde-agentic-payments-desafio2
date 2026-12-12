"""Controle de orçamento de uma execução local do buyer."""

from threading import Lock
from uuid import uuid4


class Orcamento:
    def __init__(self, teto: int) -> None:
        if teto < 0:
            raise ValueError("O teto não pode ser negativo.")

        self._teto = teto
        self._gasto = 0
        self._reservas: dict[str, int] = {}
        self._lock = Lock()

    def reservar(self, valor: int) -> str:
        if valor <= 0:
            raise ValueError("O valor precisa ser positivo.")

        with self._lock:
            disponivel = self._teto - self._gasto - sum(self._reservas.values())

            if valor > disponivel:
                raise ValueError("Teto insuficiente: compra bloqueada antes da assinatura.")

            identificador = str(uuid4())
            self._reservas[identificador] = valor
            return identificador

    def confirmar(self, identificador: str) -> None:
        with self._lock:
            valor = self._reservas.pop(identificador)
            self._gasto += valor

    def estado(self) -> dict[str, int]:
        with self._lock:
            pendente = sum(self._reservas.values())

            return {
                "teto_unidades": self._teto,
                "gasto_confirmado_unidades": self._gasto,
                "reservado_unidades": pendente,
                "disponivel_unidades": self._teto - self._gasto - pendente,
            }
