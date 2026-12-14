from concurrent.futures import ThreadPoolExecutor

import pytest

from buyer.orcamento.memoria import Orcamento


@pytest.mark.parametrize("teto", [30_000, 50_000])
def test_bilheteria_e_mobilidade_compartilham_o_mesmo_teto(
    teto: int,
) -> None:
    orcamento = Orcamento(teto)

    bilheteria = orcamento.reservar(30_000)
    orcamento.confirmar(bilheteria)

    if teto == 30_000:
        with pytest.raises(ValueError, match="Teto insuficiente"):
            orcamento.reservar(20_000)

        assert orcamento.estado()["gasto_confirmado_unidades"] == 30_000
    else:
        mobilidade = orcamento.reservar(20_000)
        orcamento.confirmar(mobilidade)

        assert orcamento.estado()["gasto_confirmado_unidades"] == 50_000

    assert orcamento.estado()["disponivel_unidades"] == 0
    assert orcamento.estado()["reservado_unidades"] == 0


def test_pagamento_sem_confirmacao_mantem_valor_reservado() -> None:
    orcamento = Orcamento(30_000)

    orcamento.reservar(30_000)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        orcamento.reservar(20_000)

    estado = orcamento.estado()

    assert estado["gasto_confirmado_unidades"] == 0
    assert estado["reservado_unidades"] == 30_000
    assert estado["disponivel_unidades"] == 0


def test_confirmacao_repetida_nao_duplica_gasto() -> None:
    orcamento = Orcamento(50_000)
    reserva = orcamento.reservar(30_000)

    orcamento.confirmar(reserva)
    orcamento.confirmar(reserva)

    assert orcamento.estado()["gasto_confirmado_unidades"] == 30_000
    assert orcamento.estado()["disponivel_unidades"] == 20_000


def test_reserva_inexistente_nao_altera_orcamento() -> None:
    orcamento = Orcamento(50_000)

    with pytest.raises(ValueError, match="Reserva não encontrada"):
        orcamento.confirmar("reserva-inexistente")

    assert orcamento.estado()["gasto_confirmado_unidades"] == 0
    assert orcamento.estado()["disponivel_unidades"] == 50_000


def test_teto_zero_impede_reservas() -> None:
    orcamento = Orcamento(0)

    with pytest.raises(ValueError, match="Teto insuficiente"):
        orcamento.reservar(10_000)

    assert orcamento.estado()["reservado_unidades"] == 0


@pytest.mark.parametrize("teto", [-1, -50_000])
def test_rejeita_teto_negativo(teto: int) -> None:
    with pytest.raises(ValueError):
        Orcamento(teto)


@pytest.mark.parametrize("valor", [0, -1])
def test_rejeita_reserva_sem_valor_positivo(valor: int) -> None:
    orcamento = Orcamento(50_000)

    with pytest.raises(ValueError):
        orcamento.reservar(valor)

    assert orcamento.estado()["disponivel_unidades"] == 50_000


def test_reservas_simultaneas_nao_ultrapassam_o_teto() -> None:
    orcamento = Orcamento(50_000)

    def tentar_reservar(_: int) -> bool:
        try:
            orcamento.reservar(10_000)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=10) as executor:
        resultados = list(executor.map(tentar_reservar, range(20)))

    assert sum(resultados) == 5
    assert orcamento.estado()["reservado_unidades"] == 50_000
    assert orcamento.estado()["disponivel_unidades"] == 0
